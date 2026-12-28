# AGENTS.md

Project instructions and code reference for coding agents working on `memcircuitsim`.

Read this whole file before adding functionality. It is meant to be enough to understand the project without reading every source file. Still open any file you are about to edit, plus its tests. If the code and this file disagree, the code is the truth: say so and fix this file.

**Keep this file current.** Any change to a signature, behavior, file, dependency or known issue must update this file in the same change.

## Project purpose

`memcircuitsim` is a small Python circuit simulator for transient analysis of memristor-based circuits.

| Feature | Status |
| --- | --- |
| Resistor, capacitor, inductor | Simulated |
| Independent voltage and current sources (constant or `f(t)`) | Simulated |
| Voltage gate (dead-zone resistor) | Simulated |
| Memristor component and two models | Defined, **not simulated** (the solver raises `NotImplementedError`) |
| Parameter fitting against measured data (SciPy) | Implemented, no tests |
| DC operating point, AC analysis, netlists, adaptive error control, plotting API | Do not exist |

Priorities, in order:

1. Correct circuit physics and numerical behavior.
2. A simple, understandable API.
3. Small, focused changes that fit the existing architecture.
4. Tests that demonstrate correctness, including edge cases.
5. Minimal dependencies and maintainable code.

Do not add complexity or abstractions without a concrete need.

## Repository layout

```text
.
├── AGENTS.md
├── pyproject.toml              # setuptools; Python >=3.10; depends on numpy, scipy; [dev] extra
├── .gitignore
├── test.ipynb                  # demo notebook (gate and RC plots); not a test
├── memcircuitsim/              # no __init__.py (namespace package)
│   ├── circuit.py              # Circuit
│   ├── simulation.py           # Simulation
│   ├── solver.py               # TransientSolver
│   ├── test.py                 # demo fitting script; not a pytest module
│   ├── components/
│   │   ├── __init__.py         # re-exports all component and model classes
│   │   ├── base.py             # Component
│   │   ├── resistors.py        # Resistor
│   │   ├── capacitors.py       # Capacitor
│   │   ├── inductors.py        # Inductor
│   │   ├── sources.py          # VoltageSource, CurrentSource
│   │   ├── voltage_gates.py    # VoltageGate
│   │   └── memristors.py       # MemristorModel, LinearDriftModel, ThresholdModel, Memristor
│   └── parameter_fitting/      # no __init__.py
│       ├── residual.py         # calculate_residual
│       └── optimize_parameters.py  # optimize_parameters
└── tests/
    ├── test_resistor.py        # singular name
    ├── test_capacitors.py
    ├── test_inductors.py
    ├── test_solver.py          # subdivision and topology checks
    └── test_combinations.py
```

Imports:

```python
from memcircuitsim.circuit import Circuit
from memcircuitsim.simulation import Simulation
from memcircuitsim.solver import TransientSolver
from memcircuitsim.components import (
    Component, Resistor, Capacitor, Inductor, VoltageGate,
    VoltageSource, CurrentSource,
    Memristor, MemristorModel, LinearDriftModel, ThresholdModel,
)
from memcircuitsim.parameter_fitting.residual import calculate_residual
from memcircuitsim.parameter_fitting.optimize_parameters import optimize_parameters
```

There are no top-level re-exports: `from memcircuitsim import Circuit` does not work.

## Global conventions

- SI units everywhere: volts, amperes, ohms, farads, henries, seconds, hertz.
- `nodes=(node1, node2)`. Node names are strings. Reusing a name connects terminals.
- Ground is `circuit.ground` (default `"0"`) and is always 0 V.
- Component voltage is `V(node1) - V(node2)`.
- Positive current flows from `node1` to `node2` **through the component**. So a source delivering power normally reports negative current, and `CurrentSource(nodes=("0", "a"), current=2)` pushes 2 A into node `a`.
- Component names must be unique in a circuit. Results and solver history are keyed by name.

## Minimal usage

```python
circuit = Circuit()
circuit.add(VoltageSource("V1", ("in", "0"), 1.0))
circuit.add(Resistor("R1", ("in", "out"), 1e3))
circuit.add(Capacitor("C1", ("out", "0"), 1e-6))

sim = Simulation(circuit)  # create only after the circuit is complete
sim.run(t_start=0.0, t_stop=5e-3, dt=1e-5,
        initial_voltages={"in": 1.0, "out": 0.0})

t = sim.time
v_c = sim.voltage("out", "0")
i_r = sim.current("R1")    # takes the component NAME
```

## API reference

### `Circuit` (`circuit.py`)

```python
Circuit(ground="0")
```

Attributes: `ground`, `components` (list, insertion order).

| Member | Behavior |
| --- | --- |
| `add(component) -> None` | `TypeError` if it has no `nodes` of length 2. `ValueError` on duplicate name. Does not otherwise check the type. |
| `remove(name) -> None` | `ValueError` if not found. |
| `get_component(name) -> Component` | `ValueError` if not found. |
| `nodes` (property) | Sorted list of unique node names, **excluding ground**. Rebuilt on each access. |
| `__repr__` | Component count, node count, ground. |

### `Simulation` (`simulation.py`)

```python
Simulation(circuit)
```

Attributes: `circuit`, `solver` (a `TransientSolver` with default settings, built immediately), `results` (`None` until `run`). There is no way to pass tolerances through `Simulation`; use `TransientSolver` directly, or modify `sim.solver` attributes.

| Member | Behavior |
| --- | --- |
| `run(t_start, t_stop, dt, initial_voltages=None) -> dict` | `ValueError` if `dt <= 0` or `t_stop <= t_start`. Builds `np.arange(t_start, t_stop, dt)` and appends `t_stop` if the last point is below it, so the last step may be shorter than `dt`. Stores and returns the solver result. |
| `voltage(node1, node2) -> ndarray` | `V(node1) - V(node2)` over time. Either node may be ground. Unknown node raises `ValueError` from `list.index`. |
| `current(component) -> ndarray` | `component` is the **name string**. `ValueError` if unknown. Returns the stored array, not a copy. |
| `time` (property) | Time array. |

`voltage`, `current` and `time` raise `RuntimeError` before `run`.

Result dictionary:

```python
{
    "time": ndarray,      # shape (n_times,)
    "nodes": list[str],   # non-ground nodes, sorted
    "voltages": ndarray,  # shape (n_times, n_nodes), columns follow "nodes"
    "currents": dict,     # {component_name: ndarray of shape (n_times,)}
}
```

### `Component` (`components/base.py`, abstract)

```python
Component(name, nodes)
```

Sets `name` and `nodes` (as a tuple). `ValueError` unless there are exactly two distinct terminals.

| Member | Behavior |
| --- | --- |
| `validate_parameter(name, value, minimum=None, strict=True)` (static) | Returns `value`. `TypeError` if not a real scalar, `ValueError` if not finite or below `minimum` (`strict=True` also rejects equality). Booleans are accepted. |
| `current(voltage, **kwargs)` (abstract) | Every subclass must implement it, even if only to raise. |
| `voltage(current, **kwargs)` | Base raises `NotImplementedError`. |
| `differential_conductance(voltage, **kwargs)` | Central difference of `current` with step `max(abs(voltage) * 1e-6, 1e-8)`. |
| `state_derivative(voltage, **kwargs)` | Base returns `None`. The solver never calls it. |
| `get_parameters() -> dict` | Instance attributes that are numbers, excluding `name` and `nodes`. |
| `set_parameter(parameter, value)` | `ValueError` if the name is not in `get_parameters()`. Checks only real and finite (no minimum), then assigns. Subclasses add bounds. |
| `__repr__` | Class name, name, nodes. |

### Two-terminal components

| Class and constructor | Parameters (bounds) | Methods | `set_parameter` names |
| --- | --- | --- | --- |
| `Resistor(name, nodes, resistance)` | `resistance > 0` | `current(voltage)` = `V/R`; `voltage(current)` = `I*R`; `conductance()` = `1/R` | `resistance` |
| `Capacitor(name, nodes, capacitance)` | `capacitance > 0` | `current(voltage, dv_dt=0.0)` = `C*dv_dt` (`voltage` unused) | `capacitance` |
| `Inductor(name, nodes, inductance)` | `inductance > 0` | `voltage(current, di_dt=0.0)` = `L*di_dt`; `current(voltage)` raises `NotImplementedError` | `inductance` |
| `VoltageGate(name, nodes, V_threshold, resistance)` | `V_threshold >= 0`, `resistance > 0` | see below | `V_threshold`, `resistance` |

All `current` and `voltage` methods above also accept and ignore `**kwargs`.

`VoltageGate`:

- `current(voltage)`: `0.0` if `abs(voltage) <= V_threshold`, else `(voltage - sign(voltage) * V_threshold) / resistance`.
- `differential_conductance(voltage)`: `0.0` inside or at the threshold, else `1/resistance`.

### Sources (`components/sources.py`)

```python
VoltageSource(name, nodes, voltage)  # number or callable f(t)
CurrentSource(name, nodes, current)  # number or callable f(t)
```

- The constructor argument is stored as `voltage_source` / `current_source`. `voltage` and `current` are methods.
- `VoltageSource.voltage(current=None, t=0.0)` returns the validated source value. `VoltageSource.current(voltage)` raises `NotImplementedError` (the solver finds it).
- `CurrentSource.current(voltage=None, t=0.0)` returns the validated source value.
- `set_parameter` accepts only `"voltage_source"` / `"current_source"`, with a number or callable.
- `get_parameters()` includes a constant source value and is empty for a callable one.
- A callable returning NaN or inf raises `ValueError` during the run (no time-step retry).

### Memristors (`components/memristors.py`)

State `x` is in `[0, 1]`. Both models use `R(x) = Ron * x + Roff * (1 - x)`, so `x=1` is low resistance.

`MemristorModel(**parameters)` (abstract), stored in `self.parameters`:

| Member | Behavior |
| --- | --- |
| `resistance(state)` (abstract) | Ohms. |
| `state_derivative(voltage, state)` (abstract) | `dx/dt` in 1/s. |
| `current(voltage, state)` | `voltage / resistance(state)`; resistance must be positive. |
| `set_parameter(parameter, value)` | `ValueError` if unknown. Checks only real and finite. Does not rerun `validate_parameters`. |

`LinearDriftModel(Ron, Roff, mu_v, D)`: all `> 0`, `Roff > Ron`. `mu_v` is mobility in m²/(V·s), `D` is device thickness in m. `state_derivative = (mu_v * Ron / D**2) * current(voltage, state)`. No window function or state clamping.

`ThresholdModel(Ron, Roff, k, V_threshold)`: `Ron, Roff, k > 0`, `V_threshold >= 0`, `Roff > Ron`. `k` is in 1/(V·s). `state_derivative` is `0.0` if `abs(voltage) <= V_threshold`, else `k * (abs(voltage) - V_threshold) * sign(voltage)`. No state clamping.

Both also define `validate_parameters()` (checks the bounds above), `resistance(state)` (`ValueError` outside `[0, 1]`) and `state_derivative(voltage, state)`.

`Memristor(name, nodes, model, state=0.5)`:

| Member | Behavior |
| --- | --- |
| `current(voltage)` | `model.current(voltage, self.state)` |
| `state_derivative(voltage)` | `model.state_derivative(voltage, self.state)` |
| `get_parameters()` | `{"model.<key>": value, ..., "state": state}` |
| `set_parameter(parameter, value)` | `"state"` (in `[0, 1]`) or `"model.<key>"`; the latter reruns `model.validate_parameters()` if present. |

Neither method advances `state`.

### `TransientSolver` (`solver.py`)

```python
TransientSolver(circuit, current_tolerance=1e-12, voltage_tolerance=1e-10,
                relative_tolerance=1e-6, max_iterations=100, max_subdivisions=8)
```

`ValueError` for non-positive tolerances, `max_iterations < 1` or `max_subdivisions < 0`. `NotImplementedError` if the circuit contains a `Memristor`. Then `_check_topology()` raises `ValueError` for:

- A loop made only of ideal voltage sources (including two in parallel), whatever their values.
- A non-ground node with no path to ground through any component other than a current source.

`Simulation(circuit)` raises these too, since it builds the solver. An empty circuit passes.

At construction it caches `nodes`, `voltage_sources`, `inductors`, `branch_components` (sources then inductors), `node_indices`, `branch_indices` (by name), `n_nodes`, `n_branches`, `n_unknowns`. The component list itself is read live. **Do not change circuit topology after constructing a solver or `Simulation`.**

Public method:

```python
solve_transient(time, initial_voltages=None) -> dict  # see result dictionary
```

- `time`: 1-D, at least two points, finite, strictly increasing (`ValueError`).
- `initial_voltages`: `{node: volts}`. Omitted nodes are 0 V. Unknown nodes and non-finite values raise `ValueError`; ground may only be 0.
- Initial node voltages must satisfy every voltage source at `time[0]` (`rtol=1e-7`, `atol=voltage_tolerance`), otherwise `ValueError`. So a source that is nonzero at `t0` requires `initial_voltages`.
- Initial capacitor voltages come from the initial node voltages. **Initial inductor currents are always 0** and cannot be set.
- Index 0 is the initial condition, not a solved point: voltage source, inductor and capacitor currents are reported as 0; other components are evaluated from the initial voltages.

Private methods (`x` = node voltages followed by branch currents):

| Method | Role |
| --- | --- |
| `_check_topology()` | Union-find checks described above; run once at construction. |
| `_node_index(node)` | Index into `x`, `None` for ground, `ValueError` if unknown. |
| `_node_voltage(node, x)` | Node voltage, `0.0` for ground. |
| `_add_current(residual, jacobian, nodes, current, conductance)` | Stamps a voltage-dependent or fixed current into the KCL rows. |
| `_add_branch_current(residual, jacobian, nodes, index, current)` | Stamps a branch-current unknown into the KCL rows. |
| `_differential_conductance(component, voltage)` | Uses `component.differential_conductance` (finite difference if absent). If the component has `V_threshold` and `abs(voltage)` is at it, uses a central difference. `ValueError` if non-finite. |
| `_assemble(x, t, dt, previous_voltages, previous_inductor_currents)` | Returns `(residual, jacobian, scales)`. |
| `_residual_norm(residual, scales)` | `max(abs(residual) / scales)`; converged when `<= 1`. |
| `_newton_solve(x, t, dt, previous_voltages, previous_inductor_currents)` | Damped Newton on the scaled system. Returns `x` or raises `RuntimeError`. |
| `_update_history(x)` | Returns `(capacitor_voltages, inductor_currents)`, dicts keyed by name. |
| `_advance(x, t_start, t_stop, previous_voltages, previous_inductor_currents, depth=0)` | Solves one time step. On `RuntimeError`, splits it in half recursively up to `max_subdivisions`. Returns `(x, step_previous_voltages, step_previous_inductor_currents, step_dt)` for the final accepted substep. These values are used to calculate component currents correctly, even when subdivision occurs. |
| `_component_currents(x, t, previous_voltages, previous_inductor_currents, dt=None)` | Current of every component; capacitor current is 0 when `dt is None`. |

Numerics:

- Modified nodal analysis with backward Euler. A KCL row is the sum of currents **leaving** the node.
- Source row: `V - Vs(t) = 0`. Inductor row: `V - L * (I - I_prev) / dt = 0`. Capacitor: `I = C * (V - V_prev) / dt`, conductance `C/dt`, no branch unknown. `V_prev` is the capacitor voltage at the previous accepted time step. If a time step is subdivided, each substep uses the voltage from the preceding accepted substep. Reported capacitor current uses the voltage difference and actual duration of the last accepted substep.
- Time-step subdivision: `_advance` recursively splits failed steps. Capacitor and inductor histories are updated between accepted substeps, never after rejected Newton iterations. The final substep's previous histories and actual `dt` are returned for component-current evaluation.
- Sources and inductors evaluate at the end of the step.
- Current-row scale: `current_tolerance` plus `relative_tolerance * abs(I)` for each attached component. Voltage-row scale: `voltage_tolerance` plus `relative_tolerance` times `abs(Vs)` (source) or `max(abs(V), abs(L dI/dt))` (inductor).
- Damping halves the Newton step up to 24 times; a trial is accepted if its norm is `< norm * (1 - 1e-4 * damping)` or `<= 1`.
- Dense `np.linalg.solve`; a singular matrix becomes `RuntimeError`.

`_assemble` and `_component_currents` dispatch by `isinstance` in this order: `VoltageSource`, `Inductor`, `Capacitor` (in `_assemble`), `CurrentSource`, then a generic branch. The generic branch (resistor, gate, any new memoryless component) calls `component.current(voltage)` **without `t`**.

### Parameter fitting

```python
calculate_residual(parameters, simulation_function, data, model_args=(),
                   model_kwargs=None, scales=None, weights=None, masks=None) -> ndarray

optimize_parameters(simulation_function, parameters, data, model_args=(),
                    model_kwargs=None, scales=None, weights=None, masks=None,
                    bounds=(-np.inf, np.inf), method="trf", loss="linear",
                    f_scale=1.0, x_scale="jac", max_nfev=None,
                    verbose=0) -> scipy.optimize.OptimizeResult
```

`simulation_function(parameters, *model_args, **model_kwargs)` receives a 1-D float array and returns a dict of arrays. It should build a fresh circuit on each call.

`calculate_residual`:

- `data`: non-empty dict `{channel: array}`. `parameters` must be 1-D and finite.
- For each channel in `data`: `(simulated - experimental) / scale * sqrt(weight)`, flattened, then concatenated in `data` order. Extra simulated channels are ignored.
- `scales[channel]`: broadcastable, positive, default 1. `weights[channel]`: positive scalar, default 1. `masks[channel]`: broadcastable boolean, `True` = include. Non-finite experimental points are always excluded.
- Errors: `TypeError` (function not callable, or result not a dict), `KeyError` (missing channel), `ValueError` (bad input, shape mismatch, no valid points, non-finite simulation, bad scale or weight).

`optimize_parameters` requires a non-empty, 1-D, finite initial guess, wraps `calculate_residual` in an inner `objective(parameter_values)`, and calls `least_squares`. The fitted values are in `result.x`. It does not expose `diff_step` or `ftol`/`xtol`/`gtol`.

## Circuit Visualization

- Use `Schemdraw` for circuit schematic generation through the existing `memcircuitsim.visualization` module.
- Keep circuit visualization separate from circuit construction, numerical simulation, and parameter optimization.
- Simulation functions must return numerical results only. Do not create or display schematics or plots inside simulation functions.
- Do not draw intermediate circuits during parameter fitting or optimization. Draw the final optimized circuit only after fitting has completed.
- Construct the schematic using the actual component parameters and connections of the circuit being visualized.
- Circuit visualization must not modify the underlying circuit, component parameters, or simulation results.
- Preserve the terminal ordering of components when drawing symbols. The first and second component terminals must correspond to the first and second schematic terminals, respectively.
- Draw wires so that electrical connections are clear. Avoid disconnected wires, overlapping symbols, and unnecessary diagonal connections.
- Support user-defined node positions through the `layout` argument.
- Support parallel components and different circuit topologies without assuming a particular component arrangement.
- Keep node labels, component labels, component values, and ground symbols independently configurable.

### Drawing Options

The `draw_circuit()` function should support the following options:

| Argument | Default | Description |
|---|---|---|
| `layout` | `None` | User-defined node positions. |
| `show_node_labels` | `False` | Display node names. |
| `show_component_labels` | `True` | Display component names. |
| `show_values` | `True` | Include component parameter values in labels. |
| `show_ground` | `True` | Display the ground symbol. |

- Preserve these defaults when modifying the visualization module.
- Users must be able to override each option independently.
- Keep schematic drawing functionality within the visualization module. Do not introduce drawing dependencies into the component, circuit, or solver implementations.
- Treat `Schemdraw` as an optional visualization dependency. Import it only when schematic functionality is requested.

## Known issues

Do not rely on this behavior, and do not fix it as a side effect of unrelated work; tell the user if it affects the task. Remove an entry when it is fixed and has a regression test.

1. **The topology check is structural only.** A node tied to ground only through voltage gates passes, but is undetermined while they are inside their thresholds. It may then raise `RuntimeError` or keep its previous value.

## Adding functionality

### New memoryless two-terminal component

1. Add a module in `components/`, subclass `Component`, validate in `__init__` and `set_parameter`, implement `current(voltage, **kwargs)`.
2. Override `differential_conductance` if the law is piecewise or has a cheap exact derivative.
3. Export it in `components/__init__.py`.
4. The generic solver branch handles it. Note that any `V_threshold` attribute triggers the threshold-derivative logic.

### New dynamic, stateful or time-dependent component

The generic branch is not enough. Check every one of:

- `TransientSolver.__init__` (branch or state unknowns, indices).
- `_assemble` (residual, Jacobian, scales).
- `_update_history`, and its use in `_advance` and `solve_transient` (history changes only after an accepted step).
- `_component_currents`.
- `_check_topology`, if the component does not provide a path to ground (as with current sources).
- Initial conditions in `solve_transient`.
- Subclass order in the `isinstance` chains.

### Memristor support

State must be part of the transient solution with its own history, like capacitor and inductor history. Do not mutate `Memristor.state` inside Newton iterations (rejected trials and subdivided steps would corrupt it), and do not simulate it as a fixed resistor. Decide with the user how state bounds are enforced (the models do not clamp) and whether state appears in the result dictionary. Remove the `NotImplementedError` only when this is complete and tested.

## Working agreement for agents

Before editing:

1. Read the files you will change and their tests.
2. Check abstract methods and signatures.
3. Trace how the component is assembled and how current, voltage and state are recorded.
4. Confirm sign conventions and units.
5. Make the smallest change that solves the task.

While editing:

- Preserve public APIs, names and result keys unless the task requires a change.
- Do not rewrite or reformat unrelated code.
- Do not add a dependency without explaining why. Prefer the standard library and NumPy.
- Do not silently change physical assumptions, integration method, tolerances or sign conventions.
- Unsupported features must fail with a clear error, never return plausible wrong results.
- Do not clip invalid values, suppress singular-matrix errors, mask them with pseudoinverses or added diagonal terms, or treat non-convergence as success.
- Keep the solver responsible for integration; do not put it in components.

## Python style

- PEP 8, four spaces, `snake_case`, `PascalCase` classes, `UPPER_SNAKE_CASE` constants.
- Imports at the top: standard library, third-party, local.
- Descriptive names; `R`, `C`, `L`, `V` only where they clarify equations or short test setups.
- Type hints on new public functions when types are clear; no annotation-only churn.
- No unnecessary classes, layers, factories or decorators.
- Short section comments (`# Components`, `# Circuit`, `# Results`), no decorative banners.
- Comments go above the code and explain why (signs, discretization, scaling, initial conditions), not what.
- NumPy-style docstrings (`Parameters`, `Returns`, `Raises`) with units and sign conventions for new public APIs.

## Testing

Use `pytest`, `pytest.mark.parametrize` and `np.testing.assert_allclose`.

- Component tests: constitutive equations, defaults, updates, invalid values (and that a failed update leaves the old value).
- Circuit tests: series/parallel equivalence, KCL, KVL, transients.
- Solver tests: initialization, source constraints, convergence, singular topologies, subdivision.
- Compare against the **backward Euler** discrete solution, for example `q = 1 / (1 + dt / tau)` for an RC step. Use time-step refinement to test convergence to the continuous solution.
- Skip index 0 when checking source or capacitor currents.
- Cover positive, negative and zero excitation and small and large magnitudes.
- Choose `rtol`/`atol` from the physical scale. Never loosen them just to pass.
- Add a regression test for every numerical bug fixed.

Existing helpers (each local to its test file):

| File | Helper |
| --- | --- |
| `test_resistor.py` | `simulate_resistor_network(voltage, resistors)` |
| `test_capacitors.py` | `simulate_capacitor_network(capacitors, voltage, initial_voltages)` |
| `test_inductors.py` | `simulate_inductor_network(inductors, voltage_slope, initial_voltages)`, `expected_inductor_current(inductance, voltage_slope)` |
| `test_combinations.py` | `simulate_circuit(components, source_voltage, dt, n_steps, initial_voltages)` |

Each helper adds `V1` between `n1` and ground. `test_solver.py` has no helpers. There are no dedicated tests yet for `VoltageGate` or `CurrentSource` behavior, memristors, parameter fitting or `Circuit` errors, and solver coverage is limited to subdivision and topology.

## Commands

From the repository root:

```bash
python -m pip install -e ".[dev]"
pytest -v
pytest -x -vv --tb=long
pytest -v tests/test_resistor.py
python memcircuitsim/test.py   # fitting demo; set MPLBACKEND=Agg when headless
```

Baseline: 96 tests pass.

## Completion summary

Report what changed and why, the files changed (including this one), the exact commands run with pass/fail status, anything not run, and remaining limitations. Never claim a test passed unless it ran and passed.
