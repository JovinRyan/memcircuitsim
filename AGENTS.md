# AGENTS.md

Project instructions and implementation reference for coding agents working on `memcircuitsim`.

Read this file before making changes. Also inspect the source files and tests directly related to the task. **The code is the source of truth:** if this document disagrees with the implementation, verify the behavior in the code and update this document in the same change.

Keep changes focused. Prefer the smallest clear implementation that fits the existing architecture. Do not introduce abstractions, dependencies, or broad refactors without a concrete need.

## Project purpose

`memcircuitsim` is a small Python circuit simulator for transient analysis of two-terminal circuits, with a focus on memristor-oriented models.

| Feature | Current status |
|---|---|
| Resistors, capacitors, inductors | Supported by transient solver |
| Independent voltage and current sources | Supported; constant values or callables of time |
| Voltage gate | Supported; dead-zone resistor |
| Memristor component and models | Component-level API exists; **not supported by transient solver** |
| Transient analysis | Implemented using MNA and backward Euler |
| Parameter fitting | Implemented using SciPy least squares |
| Circuit schematics | Implemented using Schemdraw |
| Voltage/current time-series plots | Implemented using Matplotlib |
| DC operating point, AC analysis, netlist parser | Not implemented |
| Adaptive local-error control | Not implemented |

Priorities:

1. Correct circuit physics and numerical behavior.
2. A simple, understandable API.
3. Small, focused changes that fit the current architecture.
4. Tests for correctness, edge cases, and regressions.
5. Minimal dependencies and maintainable code.

## Repository layout

```text
.
├── AGENTS.md
├── README.md
├── pyproject.toml
├── .gitignore
├── memcircuitsim/                   # namespace package; no root __init__.py
│   ├── circuit.py                   # Circuit
│   ├── simulation.py                # Simulation
│   ├── solver.py                    # TransientSolver
│   ├── test.py                      # parameter-fitting demonstration script
│   ├── components/
│   │   ├── __init__.py              # component/model re-exports
│   │   ├── base.py                  # Component
│   │   ├── resistors.py             # Resistor
│   │   ├── capacitors.py            # Capacitor
│   │   ├── inductors.py             # Inductor
│   │   ├── sources.py               # VoltageSource, CurrentSource
│   │   ├── voltage_gates.py         # VoltageGate
│   │   └── memristors.py            # MemristorModel and memristor classes
│   ├── io/
│   │   └── read_dataset.py          # CSV data reader
│   ├── parameter_fitting/
│   │   ├── __init__.py              # fitting re-exports (imports SciPy)
│   │   ├── fitting.py               # fit_circuit, Dataset, FitParameter, FitResult
│   │   ├── residual.py              # calculate_residual
│   │   └── optimize_parameters.py   # optimize_parameters
│   └── visualization/
│       ├── __init__.py              # draw_circuit, plot_voltage, plot_current
│       ├── layout.py                # node positions and parallel offsets
│       ├── plots.py                 # Matplotlib plotting helpers
│       ├── schematic.py             # Schemdraw circuit drawing
│       └── symbols.py               # component-to-symbol mapping
└── tests/
    ├── test_resistor.py
    ├── test_capacitors.py
    ├── test_inductors.py
    ├── test_combinations.py
    └── test_fitting.py
```

There is currently no `tests/test_solver.py`. `memcircuitsim/test.py` is a demonstration (multi-frequency `fit_circuit`), not a pytest module.

## Imports and dependencies

The project uses a namespace package at `memcircuitsim`; there is no `memcircuitsim/__init__.py` and no top-level re-export of `Circuit` or `Simulation`.

Use explicit imports:

```python
from memcircuitsim.circuit import Circuit
from memcircuitsim.simulation import Simulation
from memcircuitsim.solver import TransientSolver

from memcircuitsim.components import (
    Component,
    Resistor,
    Capacitor,
    Inductor,
    VoltageGate,
    VoltageSource,
    CurrentSource,
    Memristor,
    MemristorModel,
    LinearDriftModel,
    ThresholdModel,
)

from memcircuitsim.parameter_fitting import (
    Dataset, FitParameter, FitResult, fit_circuit,
    calculate_residual, optimize_parameters,
)

from memcircuitsim.visualization import (
    draw_circuit,
    plot_voltage,
    plot_current,
)
```

`pyproject.toml` declares Python `>=3.10`, NumPy as the only runtime dependency, and the extras `fitting` (SciPy), `visualization` (Matplotlib, Schemdraw) and `dev` (pytest).

`memcircuitsim.visualization` imports Schemdraw at import time, even if only a plotting helper is wanted.

## Global conventions

- Use SI units: volts, amperes, ohms, farads, henries, seconds, and hertz.
- Components are two-terminal and use `nodes=(node1, node2)`.
- Node names are strings. Reusing a node name electrically connects terminals.
- Ground is `circuit.ground`, defaulting to `"0"`, and is fixed at 0 V.
- Component voltage is `V(node1) - V(node2)`.
- Positive component current flows from terminal 1 to terminal 2.
- A source delivering power to the rest of the circuit will commonly report negative current.
- Component names must be unique within a circuit. Current results are keyed by component name.
- Preserve the existing style and formatting. Avoid unrelated whitespace churn.

## Docstring conventions

Use NumPy-style docstrings for all public classes, methods, and functions.

- Start with a concise, imperative description of what the function or class does.
- Include `Parameters`, `Returns`, and `Raises` sections where applicable.
- Include `Attributes` for public classes when useful.
- Document units for physical quantities (SI units).
- Document defaults, accepted input types, and relevant behavior.
- Include equations when they clarify a component's physical behavior.
- Keep private helper docstrings concise; do not document obvious implementation details.
- Preserve existing docstring formatting when making unrelated changes.
- Do not add redundant docstrings that simply repeat a function or parameter name.

## Circuit and simulation API

### `Circuit` — `memcircuitsim/circuit.py`

```python
Circuit(ground="0")
```

- `ground`: reference node name.
- `components`: list of components in insertion order.
- `add(component)`: requires an object with exactly two `nodes`; rejects duplicate component names.
- `remove(name)`: removes a component by name; raises `ValueError` if absent.
- `get_component(name)`: returns the named component; raises `ValueError` if absent.
- `nodes`: sorted list of unique non-ground node names.

`Circuit.add()` performs only a basic terminal-count and duplicate-name check. Do not assume it validates component classes or circuit connectivity.

### `Simulation` — `memcircuitsim/simulation.py`

```python
Simulation(circuit)
```

The constructor immediately creates a `TransientSolver` with default tolerances. Complete the circuit before constructing `Simulation`; the solver caches node and branch indexing.

```python
results = simulation.run(
    t_start,
    t_stop,
    dt,
    initial_voltages=None,
)
```

- `dt` must be positive and `t_stop` must exceed `t_start`.
- The time array is generated from `t_start` to `t_stop`, appending `t_stop` when needed. The final step can be shorter than `dt`.
- `initial_voltages` is a mapping from node names to voltages.
- `run()` stores and returns the result dictionary.

After a run:

```python
time = simulation.time
v = simulation.voltage("n1", "n2")  # node2 defaults to "0"
i = simulation.current("R1")         # component NAME, not object
```

`voltage(node1, node2)` returns `V(node1)-V(node2)`. `current(component)` accepts a component-name string. These accessors raise `RuntimeError` before a successful run. Unknown nodes/components raise `ValueError`.

Result dictionary:

```python
{
    "time": ...,       # ndarray, shape (n_times,)
    "nodes": ...,      # sorted non-ground node names
    "voltages": ...,   # ndarray, shape (n_times, n_nodes)
    "currents": ...,   # {component_name: ndarray, shape (n_times,)}
}
```

Voltage columns follow the order in `results["nodes"]`.

### `TransientSolver` — `memcircuitsim/solver.py`

```python
TransientSolver(
    circuit,
    current_tolerance=1e-12,
    voltage_tolerance=1e-10,
    relative_tolerance=1e-6,
    max_iterations=100,
    max_subdivisions=8,
)
```

- Absolute and relative tolerances must be positive.
- `max_iterations` must be at least 1.
- `max_subdivisions` must be non-negative.
- A circuit containing a `Memristor` raises `NotImplementedError`.
- The solver caches node, voltage-source, inductor, and branch indexing at construction. Do not change circuit topology after constructing the solver or `Simulation`.

Public method:

```python
results = solver.solve_transient(time, initial_voltages=None)
```

- `time` must be a finite, one-dimensional array with at least two strictly increasing points.
- Omitted initial node voltages default to 0 V.
- Unknown nodes and non-finite initial values raise `ValueError`.
- Ground may only be assigned 0 V.
- Initial node voltages must be consistent with ideal voltage sources at the first time point.
- Initial capacitor voltages are derived from initial node voltages.
- Initial inductor currents are zero and cannot currently be specified through the public API.
- The first result sample is the initial condition. Capacitor current is reported as zero at that sample.

Numerical implementation:

- Modified nodal analysis (MNA).
- Backward Euler integration for capacitors and inductors.
- Damped Newton iteration for the nonlinear algebraic system.
- Dense `numpy.linalg.solve`.
- Failed Newton steps are recursively subdivided up to `max_subdivisions`.
- A singular linear system raises a `RuntimeError` describing potentially floating/disconnected nodes or conflicting ideal voltage sources.

There is no explicit `_check_topology()` validation pass in the current solver. Connectivity or ideal-source problems may instead appear as singular equations during a solve. Do not document a dedicated topology checker unless one is actually added.

When changing solver behavior, pay particular attention to:

- KCL sign convention: component currents are positive from first terminal to second.
- Voltage-source and inductor branch-current unknowns.
- Capacitor and inductor history updates across subdivided steps.
- The actual accepted substep duration when reporting capacitor current.
- Consistency between solver residuals, Jacobian entries, and component-current outputs.
- Initial-condition behavior at `time[0]`.

## Component API

All components inherit from `Component` in `components/base.py` and have a name and two distinct terminals.

### Supported transient components

| Class | Constructor | Constitutive behavior |
|---|---|---|
| `Resistor` | `Resistor(name, nodes, resistance)` | \(I=V/R\) |
| `Capacitor` | `Capacitor(name, nodes, capacitance)` | \(I=C\,dV/dt\) |
| `Inductor` | `Inductor(name, nodes, inductance)` | \(V=L\,dI/dt\) |
| `VoltageGate` | `VoltageGate(name, nodes, V_threshold, resistance)` | Dead-zone resistor |

Resistor resistance, capacitance, inductance, and voltage-gate resistance must be positive. Voltage-gate threshold must be non-negative.

Voltage gate current:

\[
I(V)=
\begin{cases}
0, & |V|\le V_{\mathrm{threshold}},\\
\left(V-\operatorname{sign}(V)V_{\mathrm{threshold}}\right)/R,
& |V|>V_{\mathrm{threshold}}.
\end{cases}
\]

The voltage gate has zero differential conductance inside and at the threshold, and `1/resistance` outside the threshold. The solver uses a numerical generalized derivative near the hard threshold.

### Independent sources — `components/sources.py`

```python
VoltageSource(name, nodes, voltage)
CurrentSource(name, nodes, current)
```

The source value may be a real scalar or a callable evaluated as a function of time.

- `VoltageSource` stores its input in `voltage_source`; its `voltage(t=...)` method evaluates it.
- `CurrentSource` stores its input in `current_source`; its `current(..., t=...)` method evaluates it.
- `set_parameter()` uses the names `voltage_source` and `current_source`.
- Positive source current follows the component terminal order.
- A callable source must return a finite scalar during simulation.

### Memristors — `components/memristors.py`

The package defines:

```python
LinearDriftModel(Ron, Roff, mu_v, D)
ThresholdModel(Ron, Roff, k, V_threshold)
Memristor(name, nodes, model, state=0.5)
```

Both models use:

\[
R(x)=R_{\mathrm{on}}x+R_{\mathrm{off}}(1-x),
\qquad 0\le x\le 1.
\]

The component exposes current and state-derivative calculations, but those methods do not advance the state. The transient solver explicitly rejects `Memristor` instances with `NotImplementedError`; do not imply that stateful memristor dynamics are simulated.

## Parameter fitting

Modules:

- `parameter_fitting/residual.py`: `calculate_residual`
- `parameter_fitting/optimize_parameters.py`: `optimize_parameters`

Parameter fitting requires SciPy (`scipy.optimize.least_squares`).

The user supplies a simulation function:

```python
def simulation_function(parameters, *model_args, **model_kwargs):
    # Build a fresh circuit, run a simulation, and return channels.
    return {
        "voltage": voltage_array,
        "current": current_array,
    }
```

The fitting API does not automatically map parameter names such as `"R1.resistance"` to component attributes. The user-defined simulation function is responsible for unpacking the parameter vector, constructing a fresh circuit, simulating it, and returning a dictionary of measurement channels.

`calculate_residual()` accepts `parameters`, `simulation_function`, `data`, `model_args`, `model_kwargs`, `scales`, `weights`, and `masks`.

For each channel in `data`, the normalized residual is:

\[
r=\frac{y_{\mathrm{sim}}-y_{\mathrm{data}}}{s}\sqrt{w}.
\]

- Channel residual arrays are flattened and concatenated in the insertion order of `data`.
- `scales` are positive, finite, and broadcastable to the channel data shape; default is 1.
- `weights` are positive, finite scalar channel weights; default is 1.
- `masks` are broadcastable Boolean arrays; `True` includes a data point.
- Non-finite experimental data points are excluded.
- Signature ends with `x_key="time"`. If `data` has `x_key`, the simulation must return it too (1-D, increasing); channels are linearly interpolated onto the data x values. No extrapolation (`ValueError`). The x entry itself is not a residual.
- Without `x_key` in `data`, simulated and experimental channel shapes must match.
- Missing simulated channels raise `KeyError`.

`optimize_parameters()` wraps this residual in SciPy's `least_squares` and returns an `OptimizeResult`; fitted parameters are in `result.x`.

Do not create plots or schematics inside a simulation function used by the optimizer. Such a function can be called many times. Generate final plots and draw the final fitted circuit after optimization.

### `Dataset`

`Dataset` represents one measurement dataset, for example, measurements
collected at one drive frequency.

- `time`: finite, one-dimensional array with at least two strictly increasing
  samples, in seconds. Uniform sampling is not required.
- `voltage`: optional voltage measurements in volts.
- `current`: optional current measurements in amperes.
- At least one of `voltage` or `current` must be provided.
- Measurement arrays must have the same shape as `time`.
- `NaN` values in measurement arrays represent missing samples.
- `sources`: dictionary mapping source names to scalar values or callables
  of time. Defaults to an independent empty dictionary.
- `initial_voltages`: optional mapping of node names to initial voltages.
- `max_dt`: optional maximum simulation time step in seconds; must be
  positive when provided.
- `weight`: relative dataset weight, defaulting to 1.0.
- `name`: optional dataset label, defaulting to an empty string.

Invalid time arrays, missing measurements, mismatched measurement shapes,
or non-positive `max_dt` values raise `ValueError`.

## Data I/O

### `read_IVT_csv` — `memcircuitsim/io/read_dataset.py`

The I/O package contains helpers for importing measurement data into the
parameter-fitting API.

The CSV reader has the following interface:

```python
read_IVT_csv(
    filepath: Path,
    I_header: str = "current",
    V_header: str = "voltage",
    T_header: str = "time",
    dataset_name: str = "External Dataset",
) -> Dataset

### `fit_circuit` (`parameter_fitting/fitting.py`)

```python
FitParameter(initial, lower, upper, log=None)   # log=None means lower > 0
Dataset(time, voltage=None, current=None, sources={}, initial_voltages=None,
        max_dt=None, weight=1.0, name="")
FitResult(values, circuits, predictions, optimization)
fit_circuit(circuit, parameters, datasets, voltage_nodes=None,
            current_component=None, setup=None, scales=None,
            max_nfev=1000, **least_squares_options) -> FitResult
```

- `parameters` keys: `"component.parameter"` (split at the first dot) or a free name without a dot, usable only through `setup(circuit, values, dataset)`.
- `datasets`: one `Dataset` or a sequence; all share the fitted values.
- Each evaluation deep-copies `circuit`, applies `dataset.sources`, then the values, then `setup`. The caller's circuit is not modified.
- Simulation grid: uniform from `time[0]` to `time[-1]`, step `<= max_dt`; default `max_dt` is the smaller of the median sample spacing and span/1000.
- Initial node voltages are derived from voltage sources connected to ground (directly or stacked) at `time[0]`; `initial_voltages` supplies others. Inductor currents start at 0, so data must start from rest or a matching state.
- Current samples before the second grid point are masked out.
- Residual scale per channel and dataset: `scales[channel]`, else the RMS of that dataset's data. `Dataset.weight` multiplies the squared residual. Datasets with more samples weigh more.
- Optimization uses SciPy's `least_squares` with default options
  `diff_step=1e-6`, `x_scale="jac"`, and `max_nfev=1000`.
  `max_nfev` sets the maximum number of objective function evaluations
  and can be overridden when calling `fit_circuit`.
  Additional keyword arguments are passed directly to `least_squares`.
  Simulation errors propagate and abort the fit.
- Helpers: `_build_circuit`, `_initial_voltages`, `_time_grid`, `_simulate`.

## Visualization

Public functions are exported from `memcircuitsim.visualization`:

```python
from memcircuitsim.visualization import (
    draw_circuit,
    plot_voltage,
    plot_current,
)
```

Visualization dependencies are Schemdraw and Matplotlib. See the dependency note above: the current package imports Schemdraw when `memcircuitsim.visualization` is imported.

### `draw_circuit`

```python
draw_circuit(
    circuit,
    layout=None,
    show_node_labels=False,
    show_component_labels=True,
    show_values=True,
    show_ground=True,
)
```

Returns a Schemdraw `Drawing`. It does not run a simulation or mutate the circuit.

- `layout` maps every circuit node, including ground, to `(x, y)` drawing coordinates.
- If no layout is provided, `get_node_positions()` generates positions automatically.
- `show_node_labels` defaults to `False`.
- `show_component_labels`, `show_values`, and `show_ground` are independently configurable.
- `get_parallel_offsets()` separates components connected between the same unordered pair of nodes.
- `get_symbol()` maps supported component classes to Schemdraw elements.
- The schematic symbol direction must preserve the component's terminal order: first schematic terminal corresponds to `nodes[0]`, second to `nodes[1]`.
- Current special-case routing exists for a three-component series loop with a shared ground; other circuits use the general node-position/parallel-offset path. Do not assume every topology receives the same routing treatment.
- Supported schematic symbols include resistor, capacitor, inductor, voltage source, current source, voltage gate, and memristor. The voltage gate and memristor are represented with resistor symbols and descriptive labels.

When modifying schematic routing, test simple series circuits, parallel components, reversed terminal order, ground connections, and custom layouts. Avoid disconnected wire segments, overlapping symbols, and accidental changes to terminal orientation.

### `plot_voltage` and `plot_current`

```python
plot_voltage(
    simulation,
    node1,
    node2="0",
    ax=None,
    time_scale=1.0,
    time_unit="s",
)

plot_current(
    simulation,
    component_name,
    ax=None,
    time_scale=1.0,
    time_unit="s",
)
```

Both return `(fig, ax)`.

- If `ax` is omitted, a new Matplotlib figure and axes are created.
- If `ax` is supplied, its figure is reused.
- `time_scale` multiplies the time values for display only.
- `time_unit` is used in the horizontal-axis label.
- Voltage is `V(node1)-V(node2)`.
- Current is selected by component name and uses the component's positive terminal orientation.
- Existing plot formatting enables minor ticks and inward ticks on all four sides.

Keep plotting separate from the numerical solver and parameter-fitting objective.

## Tests and examples

Run the suite from the repository root:

```bash
python -m pytest
```

The current test files cover:

- `test_resistor.py`: resistor behavior and resistor combinations.
- `test_capacitors.py`: capacitor constitutive behavior and series/parallel equivalence.
- `test_inductors.py`: inductor behavior.
- `test_combinations.py`: RC, RL, and RLC circuit behavior, KCL/KVL checks, and a forced time-step subdivision case.

`test_fitting.py` covers residual interpolation and `fit_circuit`. There are no dedicated pytest modules for visualization, `optimize_parameters`, or memristor models. Add tests when extending those areas.

`memcircuitsim/test.py` fits a voltage-gated inductor to synthetic data at 25, 50 and 100 MHz, then plots and draws it. Do not import it from tests.

## Development guidance

- Open and inspect the files you intend to modify and their related tests before editing.
- Add or update tests for behavior changes and edge cases.
- Run the narrow relevant test module first, then the full test suite when practical.
- Do not silently change public argument names, result shapes, current signs, or defaults.
- When changing dependencies, update `pyproject.toml`, installation instructions in `README.md`, and this file together.
- When changing public APIs, solver behavior, project structure, or known limitations, update `README.md` and this file in the same change.
- Keep demonstration code out of package import paths and unit tests.
- Do not claim tests were run unless they were actually executed.
