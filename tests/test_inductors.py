import numpy as np
import pytest

from memcircuitsim.components import Inductor, VoltageSource
from memcircuitsim.circuit import Circuit
from memcircuitsim.simulation import Simulation


# Helper functions

def simulate_inductor_network(inductors, voltage_slope, initial_voltages):

    V1 = VoltageSource(
        name="V1",
        nodes=("n1", "0"),
        voltage=lambda t: voltage_slope * t
    )

    circuit = Circuit()
    circuit.add(V1)

    for inductor in inductors:
        circuit.add(inductor)

    simulation = Simulation(circuit)

    simulation.run(
        t_start=0,
        t_stop=5e-9,
        dt=1e-9,
        initial_voltages=initial_voltages
    )

    return simulation


def expected_inductor_current(inductance, voltage_slope):

    dt = 1e-9
    n_steps = 5

    # Backward Euler integration of V(t) = voltage_slope * t

    return (
        voltage_slope * dt**2 *
        n_steps * (n_steps + 1) / (2 * inductance)
    )


# Inductor component tests

@pytest.mark.parametrize(
    "inductance, di_dt",
    [
        (1e-9, 1e6),
        (1e-9, -1e6),
        (1e-6, 1e3),
        (1e-3, -1e3),
        (1e-9, 0),
        (1.0, 1e-3),
    ]
)
def test_inductor_voltage(inductance, di_dt):

    inductor = Inductor(
        name="L1",
        nodes=("n1", "0"),
        inductance=inductance
    )

    voltage = inductor.voltage(
        current=1.0,
        di_dt=di_dt
    )

    assert np.isclose(
        voltage,
        inductance * di_dt
    )


def test_inductor_default_voltage():

    inductor = Inductor(
        name="L1",
        nodes=("n1", "0"),
        inductance=1e-6
    )

    assert inductor.voltage(current=5.0) == 0.0


def test_inductor_set_parameter():

    inductor = Inductor(
        name="L1",
        nodes=("n1", "0"),
        inductance=1e-6
    )

    inductor.set_parameter("inductance", 2e-6)

    assert inductor.inductance == 2e-6

    assert np.isclose(
        inductor.voltage(current=1.0, di_dt=1e6),
        2.0
    )


@pytest.mark.parametrize(
    "inductance",
    [
        0,
        -1,
        -1e-9,
        -1e-18
    ]
)
def test_inductor_invalid_inductance(inductance):

    with pytest.raises(ValueError):

        Inductor(
            name="L1",
            nodes=("n1", "0"),
            inductance=inductance
        )


@pytest.mark.parametrize(
    "inductance",
    [
        0,
        -1,
        -1e-9,
        -1e-18
    ]
)
def test_inductor_set_invalid_parameter(inductance):

    inductor = Inductor(
        name="L1",
        nodes=("n1", "0"),
        inductance=1e-6
    )

    with pytest.raises(ValueError):
        inductor.set_parameter("inductance", inductance)

    assert inductor.inductance == 1e-6


# Inductor circuit tests

@pytest.mark.parametrize(
    "inductance_1, inductance_2, voltage_slope",
    [
        (1e-6, 3e-6, 1e6),
        (2e-6, 2e-6, -1e6),
        (1e-3, 2e-3, 2e9),
        (1e-6, 3e-6, 0),
    ]
)
def test_inductor_series_equivalence(
    inductance_1,
    inductance_2,
    voltage_slope
):

    inductance_eq = inductance_1 + inductance_2

    # Single equivalent inductor

    Leq = Inductor(
        name="Leq",
        nodes=("n1", "0"),
        inductance=inductance_eq
    )

    eq_simulation = simulate_inductor_network(
        [Leq],
        voltage_slope,
        {"n1": 0.0}
    )


    # Two inductors in series

    L1 = Inductor(
        name="L1",
        nodes=("n1", "n2"),
        inductance=inductance_1
    )

    L2 = Inductor(
        name="L2",
        nodes=("n2", "0"),
        inductance=inductance_2
    )

    series_simulation = simulate_inductor_network(
        [L1, L2],
        voltage_slope,
        {
            "n1": 0.0,
            "n2": 0.0
        }
    )


    # Currents

    I_eq = eq_simulation.current("Leq")[-1]

    I_L1 = series_simulation.current("L1")[-1]
    I_L2 = series_simulation.current("L2")[-1]


    # Expected current

    I_expected = expected_inductor_current(
        inductance_eq,
        voltage_slope
    )


    # Assertions

    np.testing.assert_allclose(
        I_eq,
        I_expected,
        rtol=1e-8,
        atol=1e-12
    )

    np.testing.assert_allclose(
        I_eq,
        I_L1,
        rtol=1e-8,
        atol=1e-12
    )

    np.testing.assert_allclose(
        I_L1,
        I_L2,
        rtol=1e-8,
        atol=1e-12
    )


@pytest.mark.parametrize(
    "inductance_1, inductance_2, voltage_slope",
    [
        (1e-6, 3e-6, 1e6),
        (2e-6, 2e-6, -1e6),
        (1e-3, 2e-3, 2e9),
        (1e-6, 3e-6, 0),
    ]
)
def test_inductor_parallel_equivalence(
    inductance_1,
    inductance_2,
    voltage_slope
):

    inductance_eq = (
        inductance_1 * inductance_2 /
        (inductance_1 + inductance_2)
    )

    # Single equivalent inductor

    Leq = Inductor(
        name="Leq",
        nodes=("n1", "0"),
        inductance=inductance_eq
    )

    eq_simulation = simulate_inductor_network(
        [Leq],
        voltage_slope,
        {"n1": 0.0}
    )


    # Two inductors in parallel

    L1 = Inductor(
        name="L1",
        nodes=("n1", "0"),
        inductance=inductance_1
    )

    L2 = Inductor(
        name="L2",
        nodes=("n1", "0"),
        inductance=inductance_2
    )

    parallel_simulation = simulate_inductor_network(
        [L1, L2],
        voltage_slope,
        {"n1": 0.0}
    )


    # Currents

    I_eq = eq_simulation.current("Leq")[-1]

    I_L1 = parallel_simulation.current("L1")[-1]
    I_L2 = parallel_simulation.current("L2")[-1]

    I_parallel = I_L1 + I_L2


    # Expected branch currents

    I_L1_expected = expected_inductor_current(
        inductance_1,
        voltage_slope
    )

    I_L2_expected = expected_inductor_current(
        inductance_2,
        voltage_slope
    )

    I_eq_expected = expected_inductor_current(
        inductance_eq,
        voltage_slope
    )


    # Assertions

    np.testing.assert_allclose(
        I_eq,
        I_eq_expected,
        rtol=1e-8,
        atol=1e-12
    )

    np.testing.assert_allclose(
        I_L1,
        I_L1_expected,
        rtol=1e-8,
        atol=1e-12
    )

    np.testing.assert_allclose(
        I_L2,
        I_L2_expected,
        rtol=1e-8,
        atol=1e-12
    )

    np.testing.assert_allclose(
        I_eq,
        I_parallel,
        rtol=1e-8,
        atol=1e-12
    )