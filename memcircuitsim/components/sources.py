import numpy as np

from .base import Component

class VoltageSource(Component):

    def __init__(self, name, nodes, voltage):

        super().__init__(name, nodes)

        if not callable(voltage):
            self.validate_parameter("voltage", voltage)

        self.voltage_source = voltage

    def voltage(self, current=None, t=0.0, **kwargs):

        if callable(self.voltage_source):
            value = self.voltage_source(t)
        else:
            value = self.voltage_source

        return self.validate_parameter("voltage", value)

    def current(self, voltage, **kwargs):

        raise NotImplementedError(
            "Voltage source current is determined by the circuit solver."
        )

    def set_parameter(self, parameter, value):

        if parameter != "voltage_source":
            raise ValueError(f"Unknown parameter: {parameter}")

        if not callable(value):
            self.validate_parameter(parameter, value)

        self.voltage_source = value


class CurrentSource(Component):

    def __init__(self, name, nodes, current):

        super().__init__(name, nodes)

        if not callable(current):
            self.validate_parameter("current", current)

        self.current_source = current

    def current(self, voltage=None, t=0.0, **kwargs):

        if callable(self.current_source):
            value = self.current_source(t)
        else:
            value = self.current_source

        return self.validate_parameter("current", value)

    def set_parameter(self, parameter, value):

        if parameter != "current_source":
            raise ValueError(f"Unknown parameter: {parameter}")

        if not callable(value):
            self.validate_parameter(parameter, value)

        self.current_source = value
