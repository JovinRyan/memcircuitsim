from .base import Component

class Resistor(Component):

    def __init__(self, name, nodes, resistance):

        super().__init__(name, nodes)

        self.resistance = self.validate_parameter(
            "resistance", resistance, minimum=0
        )

    def current(self, voltage, **kwargs):

        return voltage / self.resistance

    def voltage(self, current, **kwargs):

        return current * self.resistance

    def conductance(self):

        return 1 / self.resistance

    def set_parameter(self, parameter, value):

        if parameter == "resistance":

            value = self.validate_parameter(
                parameter, value, minimum=0
            )

        super().set_parameter(parameter, value)
