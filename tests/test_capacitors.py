import numpy as np
import pytest

from memcircuitsim.components import Capacitor, VoltageSource
from memcircuitsim.circuit import Circuit
from memcircuitsim.simulation import Simulation


def simulate_capacitor_network(capacitors, voltage, initial_voltages):

    V1 = VoltageSource(
        name="V1",
        nodes=("n1", "0"),
        voltage=voltage
    )

    circuit = Circuit()
    circuit.add(V1)

    for capacitor in capacitors:
        circuit.add(capacitor)

    simulation = Simulation(circuit)

    simulation.run(
        t_start=0,
        t_stop=5e-9,
        dt=1e-9,
        initial_voltages=initial_voltages
    )

    return simulation


# Capacitor component tests

@pytest.mark.parametrize(
    "capacitance, dv_dt",
    [
        (1e-12, 1e6),
        (1e-12, -1e6),
        (1e-9, 1e3),
        (1e-6, -1e3),
        (1e-9, 0),
        (1, 1e-3),
    ]
)
def test_capacitor_current(capacitance, dv_dt):

    capacitor = Capacitor(
        name="C1",
        nodes=("n1", "0"),
        capacitance=capacitance
    )

    current = capacitor.current(
        voltage=1.0,
        dv_dt=dv_dt
    )

    assert np.isclose(
        current,
        capacitance * dv_dt
    )


def test_capacitor_default_current():

    capacitor = Capacitor(
        name="C1",
        nodes=("n1", "0"),
        capacitance=1e-9
    )

    assert capacitor.current(voltage=5.0) == 0.0


@pytest.mark.parametrize(
    "capacitance",
    [
        1e-18,
        1e-12,
        1e-9,
        1e-6,
        1.0
    ]
)
def test_capacitor_zero_voltage_derivative(capacitance):

    capacitor = Capacitor(
        name="C1",
        nodes=("n1", "0"),
        capacitance=capacitance,
    )

    assert capacitor.current(
        voltage=5.0,
        dv_dt=0.0
    ) == 0.0

def test_capacitor_set_parameter():

    capacitor = Capacitor(
        name="C1",
        nodes=("n1", "0"),
        capacitance=1e-9
    )

    capacitor.set_parameter("capacitance", 2e-9)

    assert capacitor.capacitance == 2e-9

    assert np.isclose(
        capacitor.current(voltage=1.0, dv_dt=1e6),
        2e-3
    )


@pytest.mark.parametrize(
    "capacitance",
    [
        -1,
        -1e-9,
        -1e-18
    ]
)
def test_capacitor_invalid_capacitance(capacitance):

    with pytest.raises(ValueError):

        Capacitor(
            name="C1",
            nodes=("n1", "0"),
            capacitance=capacitance
        )


@pytest.mark.parametrize(
    "capacitance",
    [
        -1,
        -1e-9,
        -1e-18
    ]
)
def test_capacitor_set_invalid_parameter(capacitance):

    capacitor = Capacitor(
        name="C1",
        nodes=("n1", "0"),
        capacitance=1e-9
    )

    with pytest.raises(ValueError):
        capacitor.set_parameter("capacitance", capacitance)

    assert capacitor.capacitance == 1e-9


# Capacitor circuit tests

@pytest.mark.parametrize(
    "capacitance_1, capacitance_2, slope",
    [
        (1e-12, 3e-12, 1e6),
        (1e-9, 1e-9, -1e6),
        (1e-6, 4e-6, 200),
    ]
)
def test_capacitor_parallel_equivalence(
    capacitance_1,
    capacitance_2,
    slope
):

    capacitance_eq = capacitance_1 + capacitance_2

    voltage = lambda t: slope * t

    # Single equivalent capacitor

    Ceq = Capacitor(
        name="Ceq",
        nodes=("n1", "0"),
        capacitance=capacitance_eq
    )

    eq_simulation = simulate_capacitor_network(
        [Ceq],
        voltage,
        {"n1": 0.0}
    )


    # Two capacitors in parallel

    C1 = Capacitor(
        name="C1",
        nodes=("n1", "0"),
        capacitance=capacitance_1
    )

    C2 = Capacitor(
        name="C2",
        nodes=("n1", "0"),
        capacitance=capacitance_2
    )

    parallel_simulation = simulate_capacitor_network(
        [C1, C2],
        voltage,
        {"n1": 0.0}
    )


    # Currents

    I_eq = eq_simulation.current("Ceq")[-1]

    I_C1 = parallel_simulation.current("C1")[-1]
    I_C2 = parallel_simulation.current("C2")[-1]

    I_parallel = I_C1 + I_C2


    # Assertions

    np.testing.assert_allclose(
        I_eq,
        capacitance_eq * slope,
        rtol=1e-8,
        atol=1e-12
    )

    np.testing.assert_allclose(
        I_C1,
        capacitance_1 * slope,
        rtol=1e-8,
        atol=1e-12
    )

    np.testing.assert_allclose(
        I_C2,
        capacitance_2 * slope,
        rtol=1e-8,
        atol=1e-12
    )

    np.testing.assert_allclose(
        I_eq,
        I_parallel,
        rtol=1e-8,
        atol=1e-12
    )


@pytest.mark.parametrize(
    "capacitance_1, capacitance_2, slope",
    [
        (1e-12, 3e-12, 1e6),
        (2e-9, 2e-9, -1e6),
        (1e-6, 4e-6, 200),
    ]
)
def test_capacitor_series_equivalence(
    capacitance_1,
    capacitance_2,
    slope
):

    capacitance_eq = (
        capacitance_1 * capacitance_2 /
        (capacitance_1 + capacitance_2)
    )

    voltage = lambda t: slope * t

    # Single equivalent capacitor

    Ceq = Capacitor(
        name="Ceq",
        nodes=("n1", "0"),
        capacitance=capacitance_eq
    )

    eq_simulation = simulate_capacitor_network(
        [Ceq],
        voltage,
        {"n1": 0.0}
    )


    # Two capacitors in series

    C1 = Capacitor(
        name="C1",
        nodes=("n1", "n2"),
        capacitance=capacitance_1
    )

    C2 = Capacitor(
        name="C2",
        nodes=("n2", "0"),
        capacitance=capacitance_2
    )

    series_simulation = simulate_capacitor_network(
        [C1, C2],
        voltage,
        {
            "n1": 0.0,
            "n2": 0.0
        }
    )


    # Currents

    I_eq = eq_simulation.current("Ceq")[-1]

    I_C1 = series_simulation.current("C1")[-1]
    I_C2 = series_simulation.current("C2")[-1]


    # Assertions

    np.testing.assert_allclose(
        I_eq,
        capacitance_eq * slope,
        rtol=1e-8,
        atol=1e-12
    )

    np.testing.assert_allclose(
        I_C1,
        I_C2,
        rtol=1e-8,
        atol=1e-12
    )

    np.testing.assert_allclose(
        I_eq,
        I_C1,
        rtol=1e-8,
        atol=1e-12
    )
