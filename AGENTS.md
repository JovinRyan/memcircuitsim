# AGENTS.md

Project instructions for coding agents working on `memcircuitsim`.

## Project purpose

`memcircuitsim` is a lightweight Python circuit simulator focused on transient analysis of circuits containing resistors, capacitors, inductors, voltage/current sources, voltage gates, and eventually stateful memristor models.

Priorities, in order:

1. Correct circuit physics and numerical behavior.
2. A simple, understandable API.
3. Small, focused changes that fit the existing architecture.
4. Tests that demonstrate correctness, including edge cases.
5. Minimal dependencies and maintainable code.

Do not add complexity or abstractions without a concrete need.

## Repository layout

The package is expected to follow this structure. Inspect the repository before relying on a path; do not create duplicate modules if the layout has changed.

```text
memcircuitsim/
├── memcircuitsim/
│   ├── components/
│   │   ├── __init__.py
│   │   ├── base.py
│   │   ├── capacitors.py
│   │   ├── inductors.py
│   │   ├── memristors.py
│   │   ├── resistors.py
│   │   ├── sources.py
│   │   └── voltage_gates.py
│   ├── circuit.py
│   ├── simulation.py
│   └── solver.py
├── tests/
└── pyproject.toml
```

Responsibilities:

- `components/base.py`: common component interface and parameter validation.
- `components/*.py`: individual component models; keep component-specific behavior here.
- `circuit.py`: component collection, names, and node connectivity.
- `solver.py`: transient circuit equations and numerical solution.
- `simulation.py`: user-facing simulation setup, execution, and result access.
- `tests/`: component-level and circuit-level tests.

Keep the solver responsible for numerical integration. Do not duplicate transient integration logic inside individual components.

## Working agreement for agents

Before editing:

1. Read the relevant source files, especially `base.py`, the component being changed, `solver.py`, and existing tests.
2. Check abstract methods and method signatures before implementing a component. A subclass must implement every required abstract method.
3. Trace how a component is assembled and how its current, voltage, and state are recorded by the solver.
4. Identify the sign convention and units used by the surrounding code.
5. Make the smallest change that solves the task.

While editing:

- Preserve existing public APIs unless the task requires an API change.
- Do not rename public classes, methods, arguments, or result keys without a clear reason.
- Do not rewrite unrelated code or reformat whole files.
- Do not add a dependency without explaining why it is needed. Prefer the Python standard library and NumPy.
- Do not silently change physical assumptions, integration methods, solver tolerances, or component sign conventions.
- Do not make tests pass by weakening assertions or relaxing tolerances without a numerical justification.
- Do not claim that a component or circuit configuration is supported unless the solver actually handles it.
- If a feature is not implemented, fail explicitly with a useful error rather than returning plausible but incorrect results.

After editing:

1. Run the narrowest relevant test file first.
2. Run the full test suite when practical.
3. Report the exact commands run and whether they passed.
4. State any tests not run and any known limitations.

## Python style

Follow PEP 8 unless an existing local convention is already established.

- Use four spaces for indentation.
- Use `snake_case` for functions, methods, variables, and module names.
- Use `PascalCase` for classes.
- Use `UPPER_SNAKE_CASE` for module-level constants.
- Keep imports at the top of the file and group them as standard library, third-party, then local imports, with blank lines between groups.
- Prefer explicit, descriptive variable names. Use conventional circuit symbols (`R`, `C`, `L`, `V`) only where they make equations or short test setups clearer.
- Keep functions focused. Avoid one-letter names except for conventional mathematical quantities in short equations or tests.
- Add type hints to new public functions and methods when the types are clear. Do not introduce broad annotation-only changes to unrelated code.
- Avoid unnecessary classes, inheritance layers, factories, decorators, and helper abstractions.

## Comments and docstrings

Use comments consistently. Comments should explain intent, assumptions, or non-obvious numerical/physical reasoning—not narrate each line of code.

### Section comments

Use short section comments to divide a file into logical parts, matching this style:

```python
# Components

# Circuit

# Simulation

# Results
```

Use sentence case or concise title case consistently. Do not add decorative banners, repeated separator characters, or long comment art.

### Inline comments

- Put a comment above the code it explains.
- Explain *why* a step is needed, especially for sign conventions, discretization, numerical scaling, and initial conditions.
- Remove comments that merely restate the next line.
- Keep comments current when code changes.

Good:

```python
# Backward Euler uses the previous-step capacitor voltage.
current = capacitance * (voltage - previous_voltage) / dt
```

Avoid:

```python
# Calculate current.
current = capacitance * (voltage - previous_voltage) / dt
```

### Docstrings

- Add docstrings to new public classes and public methods when their behavior is not self-evident.
- Use a consistent NumPy-style docstring format for scientific APIs: a brief summary, then `Parameters`, `Returns`, and `Raises` sections when applicable.
- Document units for physical quantities (for example, `resistance : float`, `Resistance in ohms.`).
- Document sign conventions and whether a quantity is instantaneous, a time derivative, or a stored state.
- Do not add verbose docstrings to trivial private helpers.

Example:

```python
def voltage(self, current, di_dt=0.0, **kwargs):
    """Calculate the inductor voltage.

    Parameters
    ----------
    current : float
        Current through the inductor, in amperes.
    di_dt : float, optional
        Time derivative of current, in amperes per second.

    Returns
    -------
    float
        Voltage from the first terminal to the second terminal, in volts.
    """
```

## Component conventions

All ordinary two-terminal components use the existing `Component` base class and its established constructor and validation API.

- Preserve the component terminal order in `nodes=(node1, node2)`.
- Define positive component voltage as `V(node1) - V(node2)`.
- Define positive component current as flowing from `node1` to `node2`.
- Keep parameter validation in the component and use `validate_parameter()` / `set_parameter()` consistently with the base class.
- Inspect the base class to determine whether a parameter boundary is strict. Tests must agree with the actual documented validation contract.
- Do not let a component method pretend to calculate a dynamic quantity from insufficient instantaneous information.

Typical ideal component relations:

- Resistor: `I = V / R`.
- Capacitor: `I = C * dV/dt`.
- Inductor: `V = L * dI/dt`.

The component methods express constitutive relations. The transient solver may discretize these relations; tests of solver output should use the solver's actual integration scheme when checking discrete numerical results.

Stateful components, especially memristors, require explicit state initialization, state evolution, and coupling to the electrical equations. Do not implement them as memoryless resistors or add a placeholder solver path that returns incorrect results.

## Circuit and solver conventions

- The circuit ground node is `circuit.ground` (normally `"0"`) and has zero voltage.
- Reusing a node name means the terminals are electrically connected.
- The solver uses modified nodal analysis (MNA): node voltages and the required branch-current unknowns are solved together.
- Current sign convention: positive current leaves the first terminal and enters the second terminal.
- Preserve this convention in residual assembly, reported component currents, KCL tests, and plots.
- Ideal voltage sources impose voltage constraints and have branch-current unknowns.
- Inductors require branch-current unknowns in the current MNA formulation.
- Capacitor and inductor history terms must be updated only after an accepted time step.
- The current transient implementation uses backward Euler for capacitor and inductor time derivatives. Do not compare it directly to a continuous-time solution at finite `dt` without accounting for discretization error.
- Initial node voltages must satisfy ideal voltage-source constraints at the initial time. Check how capacitor voltages and inductor currents are initialized before changing initialization behavior.
- Floating nodes, conflicting ideal sources, and singular topologies should produce useful errors; do not mask them with arbitrary diagonal terms or pseudoinverses.
- Any change to residual scaling, tolerances, Jacobian assembly, damping, or time-step subdivision must be justified and tested on multiple circuit types.

## Testing conventions

Use `pytest`, `pytest.mark.parametrize`, and NumPy assertions.

Organize tests by behavior:

- Component tests: constitutive equations, defaults, parameter updates, invalid parameters, and edge cases.
- Circuit tests: series/parallel equivalence, current and voltage division, KCL, KVL, and transient responses.
- Solver tests: initialization, source constraints, convergence, singular topologies, time-step handling, and comparison with analytical or discrete reference solutions.

Test representative cases:

- Positive, negative, and zero excitation where physically valid.
- Small and large parameter magnitudes.
- Boundary and invalid parameter values.
- Both series and parallel topologies.
- Initial conditions and transient behavior.

For numerical assertions:

- Prefer `np.testing.assert_allclose()` for arrays and floating-point values.
- Choose `rtol` and `atol` based on the physical scale and expected numerical error.
- Do not use a large `atol` that makes a near-zero result meaningless.
- Do not loosen tolerances just to make a failing test pass.
- For backward-Euler simulations, compare against a backward-Euler discrete reference when testing the implementation itself. Use time-step refinement when testing convergence toward a continuous solution.
- Check KCL and KVL independently of individual component equations where possible.
- Give tests descriptive names that state the behavior being checked.
- Keep test helper functions small and specific; avoid hiding important topology or initial conditions in complicated fixtures.

## Numerical correctness requirements

Numerical code must be treated as physics code, not just code that runs.

- Keep units explicit in variable names or docstrings when ambiguity is possible.
- Keep residual rows dimensionally consistent; current equations use current scales and voltage constraints use voltage scales.
- Separate absolute and relative tolerances. Relative scaling must be based on a defensible characteristic magnitude and must not cause a large residual to be accepted merely because the scale grew with the residual.
- Check both residual convergence and the resulting physical constraints (KCL, KVL, source equations, and component laws).
- Do not silently clip invalid values, suppress singular-matrix errors, or treat non-convergence as success.
- When a solver test fails, identify the failing equation and inspect residuals, Jacobian entries, units, and sign conventions before changing tolerances.
- Add regression tests for every numerical bug fixed.

## Commands

Run commands from the repository root.

```bash
# Install the package in editable mode, if it is not already installed.
python -m pip install -e .

# Run the complete test suite.
pytest -v

# Stop at the first failure and show a detailed traceback.
pytest -x -vv --tb=long

# Run one test module.
pytest -v tests/test_resistors.py
```

If the actual test directory or package layout differs, inspect it and use the repository's existing convention rather than creating a second test layout.

## Completion summary

When finishing a task, report:

- What changed and why.
- Which files changed.
- Tests and commands run, including pass/fail status.
- Any remaining limitations or follow-up work.

Do not claim tests passed unless they were actually executed and passed.
