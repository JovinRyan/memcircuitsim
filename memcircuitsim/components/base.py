from abc import ABC, abstractmethod

import numpy as np


class Component(ABC):

    def __init__(self, name, nodes):

        self.name = name
        self.nodes = tuple(nodes)

        if len(self.nodes) != 2:
            raise ValueError("Components must have exactly two terminals.")

        if self.nodes[0] == self.nodes[1]:
            raise ValueError("Component terminals must connect to different nodes.")

    @staticmethod
    def validate_parameter(name, value, minimum=None, strict=True):

        if not np.isscalar(value) or not np.isreal(value):
            raise TypeError(f"{name} must be a real scalar.")

        if not np.isfinite(value):
            raise ValueError(f"{name} must be finite.")

        if minimum is not None:

            if strict and value <= minimum:
                raise ValueError(f"{name} must be greater than {minimum}.")

            elif not strict and value < minimum:
                raise ValueError(f"{name} must be greater than or equal to {minimum}.")

        return value

    @abstractmethod
    def current(self, voltage, **kwargs):
        pass

    def voltage(self, current, **kwargs):

        raise NotImplementedError(
            f"{self.__class__.__name__} does not implement voltage()."
        )

    def differential_conductance(self, voltage, **kwargs):

        dv = max(abs(voltage) * 1e-6, 1e-8)

        return (
            self.current(voltage + dv, **kwargs) -
            self.current(voltage - dv, **kwargs)
        ) / (2 * dv)

    def state_derivative(self, voltage, **kwargs):

        return None

    def get_parameters(self):

        return {
            key: value
            for key, value in vars(self).items()
            if key not in ("name", "nodes")
            and isinstance(value, (int, float, np.number))
        }

    def set_parameter(self, parameter, value):

        if parameter not in self.get_parameters():
            raise ValueError(f"Unknown parameter: {parameter}")

        self.validate_parameter(parameter, value)

        setattr(self, parameter, value)

    def __repr__(self):

        return (
            f"{self.__class__.__name__}"
            f"(name='{self.name}', nodes={self.nodes})"
        )
