
import numpy as np

from .base import Component


class VoltageGate(Component):

    def __init__(self, name, nodes, V_threshold, resistance):

        super().__init__(name, nodes)

        self.V_threshold = self.validate_parameter(
            "V_threshold", V_threshold, minimum=0, strict=False
        )

        self.resistance = self.validate_parameter(
            "resistance", resistance, minimum=0
        )

    def current(self, voltage, **kwargs):

        if abs(voltage) <= self.V_threshold:
            return 0.0

        return (
            voltage - np.sign(voltage) * self.V_threshold
        ) / self.resistance

    def differential_conductance(self, voltage, **kwargs):

        if abs(voltage) <= self.V_threshold:
            return 0.0

        return 1 / self.resistance

    def set_parameter(self, parameter, value):

        if parameter == "V_threshold":

            value = self.validate_parameter(
                parameter, value, minimum=0, strict=False
            )

        elif parameter == "resistance":

            value = self.validate_parameter(
                parameter, value, minimum=0
            )

        else:

            raise ValueError(f"Unknown parameter: {parameter}")

        setattr(self, parameter, value)
