# memcircuitsim

`memcircuitsim` is a lightweight Python circuit simulator for transient analysis of two-terminal, memristor-oriented circuits. Circuits are assembled from Python component objects, solved using modified nodal analysis (MNA), and can be inspected numerically, plotted, or drawn as schematics.

The current transient solver supports resistors, capacitors, inductors, independent voltage and current sources, and voltage gates. Memristor components and models are defined, but stateful memristors are not yet supported by the transient solver.

## Features

- Build circuits programmatically from named, two-terminal components.
- Simulate transient circuit behavior using MNA and backward Euler integration.
- Use constant or time-dependent independent voltage and current sources.
- Simulate resistor, capacitor, inductor, and voltage-gate behavior.
- Retrieve node voltages and component currents as NumPy arrays.
- Plot node-to-node voltage and component current against time.
- Draw circuit schematics with configurable node positions and labels.
- Fit model parameters to measured data with SciPy's nonlinear least-squares optimizer.
- Use recursive time-step subdivision when a transient step fails to converge.

## Installation

The package requires Python 3.10 or newer.

Clone the repository and install the core package:

```bash
git clone https://github.com/JovinRyan/memcircuitsim.git
cd memcircuitsim
python -m pip install -e .
```

The current `pyproject.toml` declares NumPy as the package dependency. Additional features require additional packages:

```bash
# Parameter fitting
python -m pip install scipy

# Plotting and circuit schematics
python -m pip install matplotlib schemdraw
```

For all currently implemented optional features:

```bash
python -m pip install scipy matplotlib schemdraw
```

To run the test suite:

```bash
python -m pip install pytest
python -m pytest
```

The optional dependencies are not currently declared as installation extras in `pyproject.toml`.

## Quick start

The following example simulates a 5 V step applied to a series resistor-capacitor circuit.

```python
from memcircuitsim.circuit import Circuit
from memcircuitsim.components import (
    Capacitor,
    Resistor,
    VoltageSource,
)
from memcircuitsim.simulation import Simulation


# Components

V1 = VoltageSource(
    name="V1",
    nodes=("in", "0"),
    voltage=5.0,
)

R1 = Resistor(
    name="R1",
    nodes=("in", "out"),
    resistance=1e3,
)

C1 = Capacitor(
    name="C1",
    nodes=("out", "0"),
    capacitance=1e-6,
)


# Circuit

circuit = Circuit()

circuit.add(V1)
circuit.add(R1)
circuit.add(C1)


# Simulation

simulation = Simulation(circuit)

results = simulation.run(
    t_start=0.0,
    t_stop=5e-3,
    dt=1e-5,
    initial_voltages={
        "in": 5.0,
        "out": 0.0,
    },
)


# Results

time = simulation.time
capacitor_voltage = simulation.voltage("out", "0")
resistor_current = simulation.current("R1")
capacitor_current = simulation.current("C1")
```

`Simulation.run()` stores the results on the `Simulation` object and also returns the result dictionary.

## Building circuits

### Circuit and nodes

Create a circuit and add components to it:

```python
from memcircuitsim.circuit import Circuit
from memcircuitsim.components import Resistor

circuit = Circuit(ground="0")

R1 = Resistor(
    name="R1",
    nodes=("n1", "0"),
    resistance=1e3,
)

circuit.add(R1)
```

- `Circuit(ground="0")` sets the reference node. The default ground node is `"0"`.
- Each component connects exactly two nodes through its `nodes=(node1, node2)` argument.
- Node names are strings. Components connected to the same node name are electrically connected.
- Component names must be unique within a circuit.
- `circuit.nodes` returns the sorted non-ground node names.
- `circuit.get_component(name)` retrieves a component by name.
- `circuit.remove(name)` removes a component by name.

Component voltage is defined as

\[
V = V(\text{node1}) - V(\text{node2}).
\]

Positive component current flows from the first terminal to the second terminal. A source delivering power to the rest of the circuit will therefore commonly report negative current.

### Available components

Import components from `memcircuitsim.components`:

```python
from memcircuitsim.components import (
    Resistor,
    Capacitor,
    Inductor,
    VoltageGate,
    VoltageSource,
    CurrentSource,
    Memristor,
    LinearDriftModel,
    ThresholdModel,
)
```

| Component | Constructor | Behavior |
|---|---|---|
| Resistor | `Resistor(name, nodes, resistance)` | \(I=V/R\) |
| Capacitor | `Capacitor(name, nodes, capacitance)` | \(I=C\,dV/dt\) |
| Inductor | `Inductor(name, nodes, inductance)` | \(V=L\,dI/dt\) |
| Voltage gate | `VoltageGate(name, nodes, V_threshold, resistance)` | Dead-zone resistor; no current flows until the voltage magnitude exceeds the threshold |
| Voltage source | `VoltageSource(name, nodes, voltage)` | Ideal voltage source; accepts a constant or callable `f(t)` |
| Current source | `CurrentSource(name, nodes, current)` | Ideal current source; accepts a constant or callable `f(t)` |

Resistances, capacitances, and inductances must be strictly positive. A voltage-gate threshold may be zero.

### Time-dependent sources

Pass a callable of time to a voltage or current source:

```python
import numpy as np

frequency = 50e6
amplitude = 12.0

V1 = VoltageSource(
    name="V1",
    nodes=("n1", "0"),
    voltage=lambda t: amplitude * np.sin(2 * np.pi * frequency * t),
)
```

The callable is evaluated at the simulation time. The initial node voltages must satisfy the ideal voltage-source values at the first simulation time.

For a current source, the same pattern applies:

```python
I1 = CurrentSource(
    name="I1",
    nodes=("n1", "0"),
    current=lambda t: 1e-3 * np.sin(2 * np.pi * frequency * t),
)
```

With the component orientation shown above, a positive current source value is defined from `n1` to ground. To inject current into a node from ground, reverse the terminal order:

```python
I1 = CurrentSource(
    name="I1",
    nodes=("0", "n1"),
    current=1e-3,
)
```

## Transient simulation

### Simulation interface

```python
from memcircuitsim.simulation import Simulation

simulation = Simulation(circuit)

results = simulation.run(
    t_start=0.0,
    t_stop=1e-3,
    dt=1e-6,
    initial_voltages=None,
)
```

Arguments:

- `t_start`: starting time in seconds.
- `t_stop`: final time in seconds.
- `dt`: nominal time step in seconds; must be positive.
- `initial_voltages`: optional mapping from node names to initial voltages. Nodes omitted from this mapping start at 0 V.

The generated time array includes `t_stop`. If the interval is not an integer multiple of `dt`, the final step is shorter than the nominal time step.

The initial voltages must be consistent with every ideal voltage source at `t_start`. Initial inductor currents are zero; they cannot currently be specified through the public simulation interface.

### Accessing results

The result dictionary contains:

| Key | Contents |
|---|---|
| `"time"` | Time array, shape `(n_times,)` |
| `"nodes"` | Sorted list of non-ground node names |
| `"voltages"` | Node voltages, shape `(n_times, n_nodes)`; columns follow `"nodes"` |
| `"currents"` | Mapping from component names to current arrays, each of shape `(n_times,)` |

The `Simulation` object provides convenient accessors:

```python
time = simulation.time

# Voltage from node1 to node2 (node2 defaults to ground).
voltage = simulation.voltage("n1", "0")
voltage_between_nodes = simulation.voltage("n1", "n2")

# Current through a component, selected by its name.
resistor_current = simulation.current("R1")
```

These accessors are available after `run()` has completed.

### Solver method

The transient solver is implemented in `memcircuitsim/solver.py` and uses:

- Modified nodal analysis (MNA).
- Backward Euler time integration for capacitors and inductors.
- A damped Newton iteration for the nonlinear algebraic system.
- Dense NumPy linear algebra for each Newton update.
- Recursive time-step subdivision when a step fails to converge, up to the configured subdivision limit.

The solver can also be used directly when custom tolerances or iteration limits are needed:

```python
from memcircuitsim.solver import TransientSolver

solver = TransientSolver(
    circuit,
    current_tolerance=1e-12,
    voltage_tolerance=1e-10,
    relative_tolerance=1e-6,
    max_iterations=100,
    max_subdivisions=8,
)

results = solver.solve_transient(
    time,
    initial_voltages={"n1": 0.0},
)
```

The solver caches the circuit's node and branch indexing when it is constructed. Build the circuit completely before creating `Simulation` or `TransientSolver`; do not change its topology afterward.

## Visualization

Visualization helpers are available from `memcircuitsim.visualization`. They use Schemdraw for schematics and Matplotlib for plots.

### Circuit schematics

```python
from memcircuitsim.visualization import draw_circuit

drawing = draw_circuit(
    circuit,
    layout={
        "0": (0, 0),
        "in": (0, 3),
        "out": (4, 3),
    },
    show_node_labels=False,
    show_component_labels=True,
    show_values=True,
    show_ground=True,
)

drawing.draw()
```

`draw_circuit()` returns a Schemdraw `Drawing`; it does not run a simulation or change the circuit.

Arguments:

| Argument | Default | Description |
|---|---:|---|
| `circuit` | required | Circuit to draw |
| `layout` | `None` | Optional mapping from every circuit node, including ground, to `(x, y)` coordinates |
| `show_node_labels` | `False` | Display node names |
| `show_component_labels` | `True` | Display component names |
| `show_values` | `True` | Include component values in labels |
| `show_ground` | `True` | Draw the ground symbol |

When `layout` is omitted, node positions are generated automatically. For a custom layout, provide coordinates for every node, including the ground node.

The current schematic symbol mapping includes resistors, capacitors, inductors, voltage sources, current sources, voltage gates, and memristors. A voltage gate is represented using a resistor symbol with its threshold and resistance in the label; a memristor is represented using a resistor symbol labelled “Memristor”.

### Voltage and current plots

Plot voltage between two nodes:

```python
import matplotlib.pyplot as plt
from memcircuitsim.visualization import plot_voltage

fig, ax = plot_voltage(
    simulation,
    node1="out",
    node2="0",
    time_scale=1e3,
    time_unit="ms",
)

plt.show()
```

Plot the current through a named component:

```python
from memcircuitsim.visualization import plot_current

fig, ax = plot_current(
    simulation,
    component_name="R1",
    time_scale=1e3,
    time_unit="ms",
)

plt.show()
```

Both functions accept an optional Matplotlib `ax`, and return `(fig, ax)`. `time_scale` multiplies the simulation time for display; it does not change the underlying simulation data.

Keep visualization separate from numerical simulation and parameter fitting. In particular, do not draw schematics or create plots inside a simulation function that an optimizer calls repeatedly. Draw the final fitted circuit after optimization has completed.

## Parameter fitting

The `memcircuitsim.parameter_fitting` modules provide residual calculation and parameter optimization using `scipy.optimize.least_squares`.

The fitting function supplied by the user must accept a one-dimensional parameter array and return a dictionary of simulated measurement arrays. It should construct a fresh circuit and run a fresh simulation for each parameter evaluation.

```python
def simulate_model(parameters, time):
    # Unpack the parameters.
    resistance, capacitance = parameters

    # Construct a fresh circuit using these values,
    # run the simulation, and return model channels.
    ...
    return {
        "voltage": voltage_model,
        "current": current_model,
    }
```

Fit parameters against measured channels:

```python
from memcircuitsim.parameter_fitting.optimize_parameters import (
    optimize_parameters,
)

fit = optimize_parameters(
    simulation_function=simulate_model,
    parameters=[1.2e3, 0.8e-6],
    data={
        "voltage": voltage_data,
        "current": current_data,
    },
    model_args=(time,),
    scales={
        "voltage": voltage_uncertainty,
        "current": current_uncertainty,
    },
    bounds=(
        [1e2, 1e-9],
        [1e5, 1e-3],
    ),
    method="trf",
    loss="linear",
)

fitted_parameters = fit.x
print(fit.success, fit.message)
```

The example's `simulate_model` is application-specific: the library does not automatically build a circuit from parameter names. The fitting function is responsible for mapping the parameter vector to component values and returning the requested output channels.

### Residual calculation

`calculate_residual()` can also be used independently:

```python
from memcircuitsim.parameter_fitting.residual import calculate_residual

data = {
    "voltage": voltage_data,
    "current": current_data,
}

scales = {
    "voltage": voltage_uncertainty,
    "current": current_uncertainty,
}

residual = calculate_residual(
    parameters,
    simulation_function=simulate_model,
    data=data,
    model_args=(time,),
    scales=scales,
)
```

For each channel, the residual is

\[
r = \frac{y_{\mathrm{sim}}-y_{\mathrm{data}}}{s}\sqrt{w},
\]

where `s` is the optional normalization scale and `w` is the optional channel weight. Residuals from all channels are flattened and concatenated.

- `scales`: per-channel positive values or arrays broadcastable to the data shape; defaults to 1.
- `weights`: per-channel positive scalar weights; defaults to 1.
- `masks`: per-channel Boolean masks broadcastable to the data shape; `True` includes a point.
- Non-finite experimental data points are excluded automatically.
- Simulated and experimental arrays must have matching shapes.

`optimize_parameters()` returns SciPy's `OptimizeResult`; the fitted parameter vector is `fit.x`.

## Memristor models

The package defines a `Memristor` component and two state-dependent resistance models:

- `LinearDriftModel(Ron, Roff, mu_v, D)`
- `ThresholdModel(Ron, Roff, k, V_threshold)`

Both use the resistance relation

\[
R(x)=R_{\mathrm{on}}x+R_{\mathrm{off}}(1-x),
\qquad 0\le x\le 1.
\]

The state derivative is defined by the selected model. The component exposes `current()`, `state_derivative()`, `get_parameters()`, and `set_parameter()`.

**Important:** the current transient solver explicitly raises `NotImplementedError` when a circuit contains a `Memristor`. The models are component-level definitions only; the solver does not yet integrate the internal memristor state.

## Tests and examples

The repository contains pytest tests for:

- Resistor behavior and parallel-resistor equivalence.
- Capacitor behavior and series/parallel equivalence.
- Inductor behavior and series/parallel equivalence.
- Combined RC, RL, and RLC circuits, including a forced time-step subdivision case.

Run the tests from the repository root:

```bash
python -m pytest
```

`test.ipynb` contains interactive simulation and plotting examples. `memcircuitsim/test.py` is a parameter-fitting demonstration that generates synthetic data, fits a voltage-gated inductor model, plots the comparison, and draws the fitted circuit. It is a demonstration script, not a pytest test module; running it executes the fitting workflow and opens plots.

## Current limitations

- Only transient analysis is implemented. There is no DC operating-point or AC/frequency-domain solver.
- The transient solver supports resistors, capacitors, inductors, independent sources, and voltage gates. Stateful memristors are not yet supported by the solver.
- Initial inductor currents cannot be specified; they start at zero.
- The solver uses backward Euler and dense linear algebra. Time-step subdivision is a convergence fallback, not an adaptive local-error controller.
- Circuit topology is cached when the solver is constructed. Do not add, remove, or reconnect components afterward.
- The package does not currently provide a SPICE/netlist parser.
- Optional dependencies for fitting and visualization are not declared as extras in `pyproject.toml`.

## Project structure

```text
memcircuitsim/
├── circuit.py
├── simulation.py
├── solver.py
├── components/
│   ├── __init__.py
│   ├── base.py
│   ├── resistors.py
│   ├── capacitors.py
│   ├── inductors.py
│   ├── sources.py
│   ├── voltage_gates.py
│   └── memristors.py
├── parameter_fitting/
│   ├── residual.py
│   └── optimize_parameters.py
└── visualization/
    ├── __init__.py
    ├── layout.py
    ├── plots.py
    ├── schematic.py
    └── symbols.py

tests/
├── test_resistor.py
├── test_capacitors.py
├── test_inductors.py
└── test_combinations.py

test.ipynb
```

The project currently uses a namespace package at the `memcircuitsim` root; import public classes from their modules rather than assuming top-level re-exports such as `from memcircuitsim import Circuit`.
