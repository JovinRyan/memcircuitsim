
import numpy as np

from .components.capacitors import Capacitor
from .components.inductors import Inductor
from .components.memristors import Memristor
from .components.sources import VoltageSource, CurrentSource


class TransientSolver:

    def __init__(
        self,
        circuit,
        current_tolerance=1e-12,
        voltage_tolerance=1e-10,
        relative_tolerance=1e-6,
        max_iterations=100,
        max_subdivisions=8
    ):

        self.circuit = circuit

        self.current_tolerance = current_tolerance
        self.voltage_tolerance = voltage_tolerance
        self.relative_tolerance = relative_tolerance
        self.max_iterations = max_iterations
        self.max_subdivisions = max_subdivisions

        if current_tolerance <= 0 or voltage_tolerance <= 0:
            raise ValueError("Absolute tolerances must be positive.")

        if relative_tolerance <= 0:
            raise ValueError("Relative tolerance must be positive.")

        if max_iterations < 1 or max_subdivisions < 0:
            raise ValueError("Iteration limits are invalid.")

        self.nodes = circuit.nodes

        self.voltage_sources = [
            c for c in circuit.components
            if isinstance(c, VoltageSource)
        ]

        self.inductors = [
            c for c in circuit.components
            if isinstance(c, Inductor)
        ]

        self.branch_components = (
            self.voltage_sources + self.inductors
        )

        self.node_indices = {
            node: i for i, node in enumerate(self.nodes)
        }

        self.branch_indices = {
            component.name: len(self.nodes) + i
            for i, component in enumerate(self.branch_components)
        }

        self.n_nodes = len(self.nodes)
        self.n_branches = len(self.branch_components)
        self.n_unknowns = self.n_nodes + self.n_branches

        for component in circuit.components:

            if isinstance(component, Memristor):
                raise NotImplementedError(
                    "Stateful memristors are not yet supported by "
                    "this solver. Their internal state must be included "
                    "in the transient equations."
                )

    def _node_index(self, node):

        if node == self.circuit.ground:
            return None

        if node not in self.node_indices:
            raise ValueError(f"Unknown node: {node}")

        return self.node_indices[node]

    def _node_voltage(self, node, x):

        index = self._node_index(node)

        if index is None:
            return 0.0

        return x[index]

    def _add_current(self, residual, jacobian, nodes, current, conductance):

        n1, n2 = nodes

        i1 = self._node_index(n1)
        i2 = self._node_index(n2)

        if i1 is not None:
            residual[i1] += current
            jacobian[i1, i1] += conductance

        if i2 is not None:
            residual[i2] -= current
            jacobian[i2, i2] += conductance

        if i1 is not None and i2 is not None:
            jacobian[i1, i2] -= conductance
            jacobian[i2, i1] -= conductance

    def _add_branch_current(self, residual, jacobian, nodes, index, current):

        n1, n2 = nodes

        i1 = self._node_index(n1)
        i2 = self._node_index(n2)

        if i1 is not None:
            residual[i1] += current
            jacobian[i1, index] += 1.0

        if i2 is not None:
            residual[i2] -= current
            jacobian[i2, index] -= 1.0

    def _differential_conductance(self, component, voltage):

        conductance_function = getattr(
            component,
            "differential_conductance",
            None
        )

        if conductance_function is None:

            step = np.sqrt(np.finfo(float).eps) * max(
                1.0, abs(voltage)
            )

            current_plus = component.current(voltage + step)
            current_minus = component.current(voltage - step)

            conductance = (
                (current_plus - current_minus) / (2 * step)
            )

        else:

            conductance = conductance_function(voltage)

        # Use a generalized derivative at a hard voltage threshold.

        threshold = getattr(component, "V_threshold", None)

        if threshold is not None:

            step = np.sqrt(np.finfo(float).eps) * max(
                1.0, abs(voltage), abs(threshold)
            )

            if abs(abs(voltage) - threshold) <= 2 * step:

                current_plus = component.current(voltage + step)
                current_minus = component.current(voltage - step)

                conductance = (
                    (current_plus - current_minus) / (2 * step)
                )

        if not np.isfinite(conductance):
            raise ValueError(
                f"Invalid differential conductance in {component.name}."
            )

        return conductance

    def _assemble(
        self,
        x,
        t,
        dt,
        previous_voltages,
        previous_inductor_currents
    ):

        residual = np.zeros(self.n_unknowns)
        jacobian = np.zeros((self.n_unknowns, self.n_unknowns))

        current_scales = np.full(
            self.n_nodes,
            self.current_tolerance
        )

        voltage_scales = np.full(
            self.n_branches,
            self.voltage_tolerance
        )

        for component in self.circuit.components:

            n1, n2 = component.nodes

            v1 = self._node_voltage(n1, x)
            v2 = self._node_voltage(n2, x)

            voltage = v1 - v2

            i1 = self._node_index(n1)
            i2 = self._node_index(n2)

            if isinstance(component, VoltageSource):

                index = self.branch_indices[component.name]
                current = x[index]

                self._add_branch_current(
                    residual,
                    jacobian,
                    component.nodes,
                    index,
                    current
                )

                residual[index] = (
                    voltage - component.voltage(t=t)
                )

                if i1 is not None:
                    jacobian[index, i1] = 1.0

                if i2 is not None:
                    jacobian[index, i2] = -1.0

                voltage_scales[index - self.n_nodes] += (
                    self.relative_tolerance *
                    abs(component.voltage(t=t))
                )

                if i1 is not None:
                    current_scales[i1] += (self.relative_tolerance * abs(current))

                if i2 is not None:
                    current_scales[i2] += (self.relative_tolerance * abs(current))

            elif isinstance(component, Inductor):

                index = self.branch_indices[component.name]
                current = x[index]

                previous_current = (
                    previous_inductor_currents[component.name]
                )

                self._add_branch_current(
                    residual,
                    jacobian,
                    component.nodes,
                    index,
                    current
                )

                residual[index] = (
                    voltage -
                    component.inductance *
                    (current - previous_current) / dt
                )

                if i1 is not None:
                    jacobian[index, i1] = 1.0

                if i2 is not None:
                    jacobian[index, i2] = -1.0

                jacobian[index, index] = (
                    -component.inductance / dt
                )

                voltage_scales[index - self.n_nodes] += (
                    self.relative_tolerance *
                    max(abs(voltage), abs(
                        component.inductance *
                        (current - previous_current) / dt
                    ))
                )

                if i1 is not None:
                    current_scales[i1] += (self.relative_tolerance * abs(current))

                if i2 is not None:
                    current_scales[i2] += (self.relative_tolerance * abs(current))

            elif isinstance(component, Capacitor):

                previous_voltage = previous_voltages[component.name]

                current = (
                    component.capacitance *
                    (voltage - previous_voltage) / dt
                )

                conductance = component.capacitance / dt

                self._add_current(
                    residual,
                    jacobian,
                    component.nodes,
                    current,
                    conductance
                )

                if i1 is not None:
                    current_scales[i1] += (self.relative_tolerance * abs(current))

                if i2 is not None:
                    current_scales[i2] += (self.relative_tolerance * abs(current))

            elif isinstance(component, CurrentSource):

                current = component.current(
                    voltage=voltage,
                    t=t
                )

                self._add_current(
                    residual,
                    jacobian,
                    component.nodes,
                    current,
                    0.0
                )

                if i1 is not None:
                    current_scales[i1] += (self.relative_tolerance * abs(current))

                if i2 is not None:
                    current_scales[i2] += (self.relative_tolerance * abs(current))

            else:

                current = component.current(voltage)

                conductance = self._differential_conductance(
                    component,
                    voltage
                )

                self._add_current(
                    residual,
                    jacobian,
                    component.nodes,
                    current,
                    conductance
                )

                if i1 is not None:
                    current_scales[i1] += (self.relative_tolerance * abs(current))

                if i2 is not None:
                    current_scales[i2] += (self.relative_tolerance * abs(current))

        scales = np.concatenate((
            current_scales,
            voltage_scales
        ))

        return residual, jacobian, scales

    def _residual_norm(self, residual, scales):

        return np.max(np.abs(residual) / scales)

    def _newton_solve(
        self,
        x,
        t,
        dt,
        previous_voltages,
        previous_inductor_currents
    ):

        for iteration in range(self.max_iterations):

            residual, jacobian, scales = self._assemble(
                x,
                t,
                dt,
                previous_voltages,
                previous_inductor_currents
            )

            norm = self._residual_norm(residual, scales)

            if norm <= 1.0:
                return x

            try:
                scaled_jacobian = jacobian / scales[:, None]
                scaled_residual = residual / scales

                delta = np.linalg.solve(
                    scaled_jacobian,
                    -scaled_residual
                )

            except np.linalg.LinAlgError as error:

                raise RuntimeError(
                    "Circuit equations are singular. Check for "
                    "floating nodes, disconnected components, "
                    "or conflicting ideal voltage sources."
                ) from error

            if not np.all(np.isfinite(delta)):
                raise RuntimeError(
                    f"Non-finite Newton update at t={t}."
                )

            # Damped Newton iteration

            damping = 1.0
            accepted = False

            for _ in range(24):

                x_trial = x + damping * delta

                trial_residual, _, trial_scales = self._assemble(
                    x_trial,
                    t,
                    dt,
                    previous_voltages,
                    previous_inductor_currents
                )

                trial_norm = self._residual_norm(
                    trial_residual,
                    trial_scales
                )

                if (
                    trial_norm < norm * (1 - 1e-4 * damping)
                    or trial_norm <= 1.0
                ):

                    x = x_trial
                    accepted = True
                    break

                damping *= 0.5

            if not accepted:

                raise RuntimeError(
                    f"Newton iteration could not reduce the residual "
                    f"at t={t:.6e}. Scaled residual: {norm:.6e}"
                )

        raise RuntimeError(
            f"Newton iteration failed to converge at t={t:.6e}. "
            f"Scaled residual: {norm:.6e}"
        )

    def _update_history(self, x):

        voltages = {}
        inductor_currents = {}

        for component in self.circuit.components:

            if isinstance(component, Capacitor):

                n1, n2 = component.nodes

                voltages[component.name] = (
                    self._node_voltage(n1, x) -
                    self._node_voltage(n2, x)
                )

            elif isinstance(component, Inductor):

                index = self.branch_indices[component.name]

                inductor_currents[component.name] = x[index]

        return voltages, inductor_currents
    
    def _advance(
        self,
        x,
        t_start,
        t_stop,
        previous_voltages,
        previous_inductor_currents,
        depth=0
    ):

        dt = t_stop - t_start

        try:

            x_new = self._newton_solve(
                x.copy(),
                t_stop,
                dt,
                previous_voltages,
                previous_inductor_currents
            )

            return (
                x_new,
                previous_voltages,
                previous_inductor_currents,
                dt
            )

        except RuntimeError as error:
            if depth >= self.max_subdivisions:
                raise RuntimeError(
                    f"Time step failed at t={t_stop:.6e} after "
                    f"{depth} subdivisions."
                ) from error

            t_mid = 0.5 * (t_start + t_stop)

            x_mid, _, _, _ = self._advance(
                x,
                t_start,
                t_mid,
                previous_voltages,
                previous_inductor_currents,
                depth + 1
            )

            mid_voltages, mid_inductor_currents = (
                self._update_history(x_mid)
            )

            return self._advance(
                x_mid,
                t_mid,
                t_stop,
                mid_voltages,
                mid_inductor_currents,
                depth + 1
            )

    def _component_currents(
        self,
        x,
        t,
        previous_voltages,
        previous_inductor_currents,
        dt=None
    ):

        currents = {}

        for component in self.circuit.components:

            n1, n2 = component.nodes

            voltage = (
                self._node_voltage(n1, x) -
                self._node_voltage(n2, x)
            )

            if isinstance(component, VoltageSource):

                current = x[self.branch_indices[component.name]]

            elif isinstance(component, Inductor):

                current = x[self.branch_indices[component.name]]

            elif isinstance(component, Capacitor):

                if dt is None:
                    current = 0.0
                else:
                    current = (
                        component.capacitance *
                        (voltage - previous_voltages[component.name]) / dt
                    )

            elif isinstance(component, CurrentSource):

                current = component.current(
                    voltage=voltage,
                    t=t
                )

            else:

                current = component.current(voltage)

            currents[component.name] = current

        return currents

    def solve_transient(self, time, initial_voltages=None):

        time = np.asarray(time, dtype=float)

        if time.ndim != 1 or len(time) < 2:
            raise ValueError("time must contain at least two points.")

        if (
            not np.all(np.isfinite(time))
            or np.any(np.diff(time) <= 0)
        ):
            raise ValueError(
                "time must be finite and strictly increasing."
            )

        initial_voltages = initial_voltages or {}

        x = np.zeros(self.n_unknowns)

        for node, voltage in initial_voltages.items():

            if not np.isfinite(voltage):
                raise ValueError(
                    f"Initial voltage for {node} must be finite."
                )

            if node == self.circuit.ground:

                if voltage != 0:
                    raise ValueError("Ground voltage must be zero.")

                continue

            if node not in self.node_indices:
                raise ValueError(f"Unknown node: {node}")

            x[self.node_indices[node]] = voltage

        # Check that initial node voltages satisfy ideal voltage sources.

        for component in self.voltage_sources:

            n1, n2 = component.nodes

            voltage = (
                self._node_voltage(n1, x) -
                self._node_voltage(n2, x)
            )

            source_voltage = component.voltage(t=time[0])

            if not np.isclose(
                voltage,
                source_voltage,
                rtol=1e-7,
                atol=self.voltage_tolerance
            ):

                raise ValueError(
                    f"Initial voltages are inconsistent with "
                    f"voltage source {component.name} at t={time[0]:.6e}. "
                    f"Expected {source_voltage:.6e} V, got {voltage:.6e} V."
                )

        previous_voltages, previous_inductor_currents = (
            self._update_history(x)
        )

        voltages = np.zeros((len(time), self.n_nodes))

        currents = {
            component.name: np.zeros(len(time))
            for component in self.circuit.components
        }

        voltages[0] = x[:self.n_nodes]

        initial_currents = self._component_currents(
            x,
            time[0],
            previous_voltages,
            previous_inductor_currents
        )

        for name, current in initial_currents.items():
            currents[name][0] = current

        for k in range(1, len(time)):

            dt = time[k] - time[k - 1]

            x, step_previous_voltages, step_previous_inductor_currents, step_dt = (
                self._advance(
                    x,
                    time[k - 1],
                    time[k],
                    previous_voltages,
                    previous_inductor_currents
                )
            )

            voltages[k] = x[:self.n_nodes]

            step_currents = self._component_currents(
                x,
                time[k],
                step_previous_voltages,
                step_previous_inductor_currents,
                step_dt
            )

            for name, current in step_currents.items():
                currents[name][k] = current

            previous_voltages, previous_inductor_currents = (
                self._update_history(x)
            )

        return {
            "time": time,
            "nodes": self.nodes,
            "voltages": voltages,
            "currents": currents
        }
