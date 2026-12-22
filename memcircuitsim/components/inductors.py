from .base import Component

class Inductor(Component):

    def __init__(self, name, nodes, inductance):

        super().__init__(name, nodes)

        self.inductance = self.validate_parameter(
            "inductance", inductance, minimum=0
        )

    def voltage(self, current, di_dt=0.0, **kwargs):

        return self.inductance * di_dt

    def set_parameter(self, parameter, value):

        if parameter == "inductance":

            value = self.validate_parameter(
                parameter, value, minimum=0
            )

        super().set_parameter(parameter, value)
