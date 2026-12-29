import numpy as np
import pytest

pytest.importorskip("scipy")

from memcircuitsim.circuit import Circuit
from memcircuitsim.components import Capacitor, Resistor, VoltageSource
from memcircuitsim.parameter_fitting import (
    Dataset,
    FitParameter,
    calculate_residual,
    fit_circuit,
)


def make_circuit():

    circuit = Circuit()
    circuit.add(VoltageSource("V1", ("in", "0"), 0.0))
    circuit.add(Resistor("R1", ("in", "out"), 1.0))
    circuit.add(Capacitor("C1", ("out", "0"), 1e-9))

    return circuit


def sine(frequency, amplitude=1.0):
    return lambda t: amplitude * np.sin(2 * np.pi * frequency * t)


def make_dataset(frequency, n_samples, resistance=1000.0, amplitude=1.0):

    # Exact RC response to a sine, starting with an uncharged capacitor.
    time = np.linspace(0.0, 3 / frequency, n_samples)
    tau = resistance * 1e-9
    w = 2 * np.pi * frequency
    a = w * tau
    v_out = amplitude / (1 + a**2) * (
        np.sin(w * time) - a * np.cos(w * time) + a * np.exp(-time / tau)
    )
    current = (amplitude * np.sin(w * time) - v_out) / resistance

    return Dataset(
        time,
        voltage=v_out,
        current=current,
        sources={"V1": sine(frequency, amplitude)},
        max_dt=1 / (frequency * 1000),
    )


# Residual resampling

def test_residual_interpolates_onto_data_times():

    def model(parameters):
        time = np.linspace(0.0, 1.0, 11)
        return {"time": time, "voltage": parameters[0] * time}

    residual = calculate_residual(
        [2.0],
        model,
        {"time": [0.05, 0.55, 1.0], "voltage": [0.1, 1.1, 2.0]},
    )

    np.testing.assert_allclose(residual, 0.0, atol=1e-12)


def test_residual_does_not_extrapolate():

    def model(parameters):
        return {"time": [0.0, 1.0], "voltage": [0.0, 1.0]}

    with pytest.raises(ValueError, match="outside"):
        calculate_residual(
            [1.0], model, {"time": [0.0, 2.0], "voltage": [0.0, 1.0]}
        )


# Fitting

def test_fit_recovers_values_from_two_frequencies():

    circuit = make_circuit()
    result = fit_circuit(
        circuit,
        {
            "R1.resistance": FitParameter(3000.0, 100.0, 1e4),
            "C1.capacitance": FitParameter(3e-10, 1e-11, 1e-8),
        },
        [make_dataset(1e5, 101), make_dataset(5e5, 137)],
        voltage_nodes=("out", "0"),
        current_component="R1",
    )

    np.testing.assert_allclose(result.values["R1.resistance"], 1000.0, rtol=1e-2)
    np.testing.assert_allclose(result.values["C1.capacitance"], 1e-9, rtol=1e-2)
    assert circuit.get_component("R1").resistance == 1.0
    assert len(result.predictions) == 2


def test_free_parameter_is_passed_to_setup():

    def setup(circuit, values, dataset):
        circuit.get_component("V1").set_parameter(
            "voltage_source", sine(1e5, values["amplitude"])
        )

    circuit = make_circuit()
    circuit.get_component("R1").set_parameter("resistance", 1000.0)

    result = fit_circuit(
        circuit,
        {"amplitude": FitParameter(1.0, 0.1, 10.0)},
        make_dataset(1e5, 101, amplitude=2.0),
        voltage_nodes=("out", "0"),
        current_component="R1",
        setup=setup,
    )

    # Backward Euler error at 1000 steps per cycle is a few tenths of 1 %.
    np.testing.assert_allclose(result.values["amplitude"], 2.0, rtol=5e-3)


@pytest.mark.parametrize(
    "parameters, nodes",
    [
        ({"R1.nope": FitParameter(1.0, 0.5, 2.0)}, ("out", "0")),
        ({"free": FitParameter(1.0, 0.5, 2.0)}, ("out", "0")),
        ({"R1.resistance": FitParameter(1.0, 0.5, 2.0)}, ("zz", "0")),
        ({"R1.resistance": FitParameter(1.0, 0.5, 2.0)}, None),
    ]
)
def test_invalid_input_raises(parameters, nodes):

    with pytest.raises(ValueError):
        fit_circuit(
            make_circuit(),
            parameters,
            make_dataset(1e5, 11),
            voltage_nodes=nodes,
            current_component="R1",
        )