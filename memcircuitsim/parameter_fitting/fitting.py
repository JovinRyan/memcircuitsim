import copy
from collections.abc import Callable
from dataclasses import dataclass, field
 
import numpy as np
from scipy.optimize import least_squares
 
from memcircuitsim.circuit import Circuit
from memcircuitsim.components import CurrentSource, VoltageSource
from memcircuitsim.solver import TransientSolver
 
from .residual import calculate_residual
 
 
# Inputs and outputs
 
@dataclass
class FitParameter:
    """One value to fit.
 
    Parameters
    ----------
    initial : float
        Initial guess, in the SI unit of the fitted value.
    lower : float
        Lower bound, in the same unit.
    upper : float
        Upper bound, in the same unit.
    log : bool, optional
        Optimize log10 of the value. Defaults to True when lower > 0.
 
    Raises
    ------
    ValueError
        If the bounds are not ordered, initial is outside them, or log is
        True with lower <= 0.
    """
 
    initial: float
    lower: float
    upper: float
    log: bool = None
 
    def __post_init__(self):
 
        if not self.lower < self.upper:
            raise ValueError("lower must be smaller than upper.")
 
        if not self.lower <= self.initial <= self.upper:
            raise ValueError("initial must be within the bounds.")
 
        if self.log is None:
            self.log = self.lower > 0
 
        if self.log and self.lower <= 0:
            raise ValueError("Log-scaled parameters need lower > 0.")
 
 
@dataclass
class Dataset:
    """One measurement, for example at one drive frequency.
 
    Parameters
    ----------
    time : array_like
        Sample times in seconds, strictly increasing. Need not be uniform.
    voltage : array_like, optional
        V(node1) - V(node2) in volts, for the voltage_nodes given to
        fit_circuit. NaN marks a missing sample.
    current : array_like, optional
        Current in amperes, positive from the first to the second terminal
        of current_component. NaN marks a missing sample. At least one of
        voltage and current is required.
    sources : dict, optional
        {source name: number or f(t)} applied for this dataset only.
    initial_voltages : dict, optional
        Node voltages at time[0]. Nodes tied to ground through voltage
        sources are filled in automatically; other nodes default to 0 V.
    max_dt : float, optional
        Largest simulation time step in seconds.
    weight : float, optional
        Relative weight of this dataset.
    name : str, optional
        Label for the caller, for example the drive frequency.
 
    Raises
    ------
    ValueError
        If time is invalid, no measurement is given, a measurement differs
        in shape from time, or max_dt is not positive.
    """
 
    time: np.ndarray
    voltage: np.ndarray = None
    current: np.ndarray = None
    sources: dict = field(default_factory=dict)
    initial_voltages: dict = None
    max_dt: float = None
    weight: float = 1.0
    name: str = ""
 
    def __post_init__(self):
 
        self.time = np.asarray(self.time, dtype=float)
 
        if (
            self.time.ndim != 1
            or len(self.time) < 2
            or not np.all(np.isfinite(self.time))
            or np.any(np.diff(self.time) <= 0)
        ):
            raise ValueError(
                "time must be 1-D, finite and strictly increasing."
            )
 
        if self.voltage is None and self.current is None:
            raise ValueError("A dataset needs voltage or current data.")
 
        for channel in ("voltage", "current"):
            values = getattr(self, channel)
 
            if values is None:
                continue
 
            values = np.asarray(values, dtype=float)
 
            if values.shape != self.time.shape:
                raise ValueError(f"{channel} and time differ in shape.")
 
            setattr(self, channel, values)
 
        if self.max_dt is not None and not self.max_dt > 0:
            raise ValueError("max_dt must be positive.")
 
 
@dataclass
class FitResult:
    """Result of fit_circuit.
 
    Parameters
    ----------
    values : dict
        {key: fitted value} in SI units, keyed as the fitted parameters.
    circuits : list of Circuit
        One fitted circuit per dataset, with that dataset's sources.
    predictions : list of dict
        One {"time", "voltage", "current"} dict of arrays per dataset, on
        the simulation time grid. Only measured channels are included.
    optimization : scipy.optimize.OptimizeResult
        Raw result. Its x is log10-scaled for log parameters.
    """
 
    values: dict
    circuits: list
    predictions: list
    optimization: object
 
 
# Simulation helpers
 
def _build_circuit(circuit, values, dataset, setup):
 
    # A copy keeps the caller's circuit unchanged.
    built = copy.deepcopy(circuit)
 
    for name, waveform in dataset.sources.items():
        source = built.get_component(name)
 
        if isinstance(source, VoltageSource):
            source.set_parameter("voltage_source", waveform)
 
        elif isinstance(source, CurrentSource):
            source.set_parameter("current_source", waveform)
 
        else:
            raise TypeError(f"{name} is not a source.")
 
    for key, value in values.items():
 
        if "." in key:
            name, parameter = key.split(".", 1)
            built.get_component(name).set_parameter(parameter, value)
 
    if setup is not None:
        setup(built, values, dataset)
 
    return built
 
 
def _initial_voltages(circuit, t_start, supplied):
 
    voltages = {circuit.ground: 0.0, **(supplied or {})}
    sources = [
        component for component in circuit.components
        if isinstance(component, VoltageSource)
    ]
 
    # Walk outwards from known nodes so that stacked sources also work.
    changed = True
 
    while changed:
        changed = False
 
        for source in sources:
            node1, node2 = source.nodes
            value = source.voltage(t=t_start)
 
            if node2 in voltages and node1 not in voltages:
                voltages[node1] = voltages[node2] + value
                changed = True
 
            elif node1 in voltages and node2 not in voltages:
                voltages[node2] = voltages[node1] - value
                changed = True
 
    return voltages
 
 
def _time_grid(dataset):
 
    start, stop = dataset.time[0], dataset.time[-1]
    max_dt = dataset.max_dt
 
    if max_dt is None:
        max_dt = min(np.median(np.diff(dataset.time)), (stop - start) / 1000)
 
    # The small offset stops round-off from adding an extra step.
    n_steps = int(np.ceil((stop - start) / max_dt - 1e-9))
 
    return np.linspace(start, stop, max(n_steps, 1) + 1)
 
 
def _simulate(circuit, dataset, voltage_nodes, current_component):
 
    time = _time_grid(dataset)
    results = TransientSolver(circuit).solve_transient(
        time,
        initial_voltages=_initial_voltages(
            circuit, time[0], dataset.initial_voltages
        ),
    )
    output = {"time": time}
 
    if dataset.voltage is not None:
        traces = []
 
        for node in voltage_nodes:
 
            if node == circuit.ground:
                traces.append(np.zeros_like(time))
 
            else:
                index = results["nodes"].index(node)
                traces.append(results["voltages"][:, index])
 
        output["voltage"] = traces[0] - traces[1]
 
    if dataset.current is not None:
        output["current"] = results["currents"][current_component]
 
    return output
 
 
# Fitting
 
def fit_circuit(
    circuit: Circuit,
    parameters: dict,
    datasets: Dataset | list[Dataset],
    voltage_nodes: tuple[str, str] | None = None,
    current_component: str | None = None,
    setup: Callable | None = None,
    scales: dict | None = None,
    max_nfev: int = 1000,
    **least_squares_options,
) -> FitResult:
    """Fit shared circuit parameters to one or more datasets.

    Parameters
    ----------
    circuit : Circuit
        Template circuit. It is not modified.
    parameters : dict
        {key: FitParameter}. A key "component.parameter" sets that component
        parameter. A key without a dot is a free value for use in setup.
    datasets : Dataset or sequence of Dataset
        Measurements that share the fitted parameters.
    voltage_nodes : tuple, optional
        (node1, node2) of the measured voltage. Required with voltage data.
    current_component : str, optional
        Component whose current was measured. Required with current data.
    setup : callable, optional
        setup(circuit, values, dataset), called on each new circuit copy.
    scales : dict, optional
        {"voltage": V, "current": A} residual scales, such as noise levels.
        Defaults to the RMS of each dataset channel.
    max_nfev : int, optional
        Maximum number of function evaluations. Defaults to 1000.
    **least_squares_options
        Passed to scipy.optimize.least_squares (bounds, x0 and max_nfev
        excluded).

    Returns
    -------
    FitResult

    Raises
    ------
    ValueError
        If the parameters, datasets or measurement locations are invalid.
    RuntimeError
        If a simulation does not converge.
    """
    # Input checks

    if isinstance(datasets, Dataset):
        datasets = [datasets]

    datasets = list(datasets)

    if not parameters or not datasets:
        raise ValueError("Provide at least one parameter and one dataset.")

    for key in parameters:

        if "." in key:
            name, parameter = key.split(".", 1)

            if parameter not in circuit.get_component(name).get_parameters():
                raise ValueError(f"Unknown parameter: {key}")

        elif setup is None:
            raise ValueError(f"Free parameter {key} needs a setup function.")

    for dataset in datasets:

        if dataset.voltage is not None and voltage_nodes is None:
            raise ValueError("voltage_nodes is required for voltage data.")

        if dataset.current is not None and current_component is None:
            raise ValueError("current_component is required for current data.")

        if not np.isfinite(dataset.weight) or dataset.weight <= 0:
            raise ValueError("Dataset weights must be positive and finite.")

    if voltage_nodes is not None:
        known_nodes = {circuit.ground, *circuit.nodes}

        if len(voltage_nodes) != 2 or not known_nodes.issuperset(voltage_nodes):
            raise ValueError("voltage_nodes must be two circuit nodes.")

    if current_component is not None:
        circuit.get_component(current_component)

    # Parameter encoding and residuals

    keys = list(parameters)
    specs = [parameters[key] for key in keys]

    def encode(spec, value):
        return np.log10(value) if spec.log else value

    def decode(vector):
        return {
            key: float(10**x if spec.log else x)
            for key, spec, x in zip(keys, specs, vector)
        }

    def channel_scales(dataset):
        chosen = {}

        for channel in ("voltage", "current"):
            values = getattr(dataset, channel)

            if values is None:
                continue

            if scales is not None and channel in scales:
                chosen[channel] = scales[channel]
                continue

            finite = values[np.isfinite(values)]
            rms = np.sqrt(np.mean(finite**2)) if finite.size else 0.0
            chosen[channel] = rms if rms > 0 else 1.0

        return chosen

    def dataset_residual(vector, dataset, dataset_scales):
        values = decode(vector)
        built = _build_circuit(circuit, values, dataset, setup)
        data = {"time": dataset.time}
        weights = {}

        for channel in dataset_scales:
            data[channel] = getattr(dataset, channel)
            weights[channel] = dataset.weight

        masks = {}

        if dataset.current is not None:
            # The solver reports 0 A at the first point for some components.
            grid = _time_grid(dataset)
            masks["current"] = dataset.time >= grid[1]

        return calculate_residual(
            vector,
            lambda _: _simulate(
                built, dataset, voltage_nodes, current_component
            ),
            data,
            scales=dataset_scales,
            weights=weights,
            masks=masks,
        )

    # Optimization

    all_scales = [channel_scales(dataset) for dataset in datasets]

    def objective(vector):
        return np.concatenate([
            dataset_residual(vector, dataset, dataset_scales)
            for dataset, dataset_scales in zip(datasets, all_scales)
        ])

    # Larger than the default so that solver tolerance does not swamp the
    # finite-difference Jacobian.
    options = {
        "diff_step": 1e-6,
        "x_scale": "jac",
        "max_nfev": max_nfev,
    }
    options.update(least_squares_options)

    optimization = least_squares(
        objective,
        [encode(spec, spec.initial) for spec in specs],
        bounds=(
            [encode(spec, spec.lower) for spec in specs],
            [encode(spec, spec.upper) for spec in specs],
        ),
        **options,
    )

    # Results

    values = decode(optimization.x)
    circuits = [
        _build_circuit(circuit, values, dataset, setup)
        for dataset in datasets
    ]
    predictions = [
        _simulate(built, dataset, voltage_nodes, current_component)
        for built, dataset in zip(circuits, datasets)
    ]

    return FitResult(values, circuits, predictions, optimization)