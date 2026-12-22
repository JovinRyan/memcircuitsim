from .base import Component

class Capacitor(Component):

    def __init__(self, name, nodes, capacitance):

        super().__init__(name, nodes)

        self.capacitance = self.validate_parameter(
            "capacitance", capacitance, minimum=0
        )

    def current(self, voltage, dv_dt=0.0, **kwargs):

        return self.capacitance * dv_dt

    def set_parameter(self, parameter, value):

        if parameter == "capacitance":

            value = self.validate_parameter(
                parameter, value, minimum=0
            )

        super().set_parameter(parameter, value)
