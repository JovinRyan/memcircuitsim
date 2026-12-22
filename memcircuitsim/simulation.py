
import numpy as np

from .solver import TransientSolver


class Simulation:

    def __init__(self, circuit):

        self.circuit = circuit
        self.solver = TransientSolver(circuit)

        self.results = None

    def run(self, t_start, t_stop, dt, initial_voltages=None):

        if dt <= 0:
            raise ValueError("dt must be positive.")

        if t_stop <= t_start:
            raise ValueError("t_stop must be greater than t_start.")

        time = np.arange(t_start, t_stop, dt)

        if len(time) == 0 or time[-1] < t_stop:
            time = np.append(time, t_stop)

        self.results = self.solver.solve_transient(
            time,
            initial_voltages=initial_voltages
        )

        return self.results

    def voltage(self, node1, node2):

        if self.results is None:
            raise RuntimeError("Run the simulation first.")

        def get_node_voltage(node):

            if node == self.circuit.ground:
                return np.zeros(len(self.results["time"]))

            index = self.results["nodes"].index(node)

            return self.results["voltages"][:, index]

        return get_node_voltage(node1) - get_node_voltage(node2)

    def current(self, component):

        if self.results is None:
            raise RuntimeError("Run the simulation first.")

        if component not in self.results["currents"]:
            raise ValueError(f"Unknown component: {component}")

        return self.results["currents"][component]

    @property
    def time(self):

        if self.results is None:
            raise RuntimeError("Run the simulation first.")

        return self.results["time"]
