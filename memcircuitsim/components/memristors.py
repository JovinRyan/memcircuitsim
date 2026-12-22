
from abc import ABC, abstractmethod

import numpy as np

from .base import Component


class MemristorModel(ABC):

    def __init__(self, **parameters):

        self.parameters = parameters

    @abstractmethod
    def resistance(self, state):
        pass

    @abstractmethod
    def state_derivative(self, voltage, state):
        pass

    def current(self, voltage, state):

        resistance = self.resistance(state)

        resistance = Component.validate_parameter(
            "memristor resistance", resistance, minimum=0
        )

        return voltage / resistance

    def set_parameter(self, parameter, value):

        if parameter not in self.parameters:
            raise ValueError(f"Unknown model parameter: {parameter}")

        self.parameters[parameter] = Component.validate_parameter(
            parameter, value
        )


class LinearDriftModel(MemristorModel):

    def __init__(self, Ron, Roff, mu_v, D):

        super().__init__(
            Ron=Ron,
            Roff=Roff,
            mu_v=mu_v,
            D=D
        )

        self.validate_parameters()

    def validate_parameters(self):

        for parameter in ("Ron", "Roff", "mu_v", "D"):

            self.parameters[parameter] = Component.validate_parameter(
                parameter, self.parameters[parameter], minimum=0
            )

        if self.parameters["Roff"] <= self.parameters["Ron"]:
            raise ValueError("Roff must be greater than Ron.")

    def resistance(self, state):

        state = Component.validate_parameter(
            "state", state, minimum=0, strict=False
        )

        if state > 1:
            raise ValueError("Memristor state must not exceed 1.")

        p = self.parameters

        return p["Ron"] * state + p["Roff"] * (1 - state)

    def state_derivative(self, voltage, state):

        p = self.parameters

        current = self.current(voltage, state)

        return (
            p["mu_v"] * p["Ron"] / p["D"]**2
        ) * current


class ThresholdModel(MemristorModel):

    def __init__(self, Ron, Roff, k, V_threshold):

        super().__init__(
            Ron=Ron,
            Roff=Roff,
            k=k,
            V_threshold=V_threshold
        )

        self.validate_parameters()

    def validate_parameters(self):

        for parameter in ("Ron", "Roff", "k", "V_threshold"):

            self.parameters[parameter] = Component.validate_parameter(
                parameter, self.parameters[parameter], minimum=0,
                strict=parameter != "V_threshold"
            )

        if self.parameters["Roff"] <= self.parameters["Ron"]:
            raise ValueError("Roff must be greater than Ron.")

    def resistance(self, state):

        state = Component.validate_parameter(
            "state", state, minimum=0, strict=False
        )

        if state > 1:
            raise ValueError("Memristor state must not exceed 1.")

        p = self.parameters

        return p["Ron"] * state + p["Roff"] * (1 - state)

    def state_derivative(self, voltage, state):

        p = self.parameters

        threshold = p["V_threshold"]

        if abs(voltage) <= threshold:
            return 0.0

        return (
            p["k"] *
            (abs(voltage) - threshold) *
            np.sign(voltage)
        )


class Memristor(Component):

    def __init__(self, name, nodes, model, state=0.5):

        super().__init__(name, nodes)

        self.model = model

        self.state = self.validate_parameter(
            "state", state, minimum=0, strict=False
        )

        if self.state > 1:
            raise ValueError("Memristor state must not exceed 1.")

    def current(self, voltage, **kwargs):

        return self.model.current(voltage, self.state)

    def state_derivative(self, voltage, **kwargs):

        return self.model.state_derivative(voltage, self.state)

    def get_parameters(self):

        parameters = {
            f"model.{key}": value
            for key, value in self.model.parameters.items()
        }

        parameters["state"] = self.state

        return parameters

    def set_parameter(self, parameter, value):

        if parameter == "state":

            value = self.validate_parameter(
                parameter, value, minimum=0, strict=False
            )

            if value > 1:
                raise ValueError("Memristor state must not exceed 1.")

            self.state = value

        elif parameter.startswith("model."):

            key = parameter.split(".", 1)[1]

            self.model.set_parameter(key, value)

            if hasattr(self.model, "validate_parameters"):
                self.model.validate_parameters()

        else:

            raise ValueError(f"Unknown parameter: {parameter}")
