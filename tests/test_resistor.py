import numpy as np
import pytest

from memcircuitsim.components import Resistor, VoltageSource
from memcircuitsim.circuit import Circuit
from memcircuitsim.simulation import Simulation


def simulate_resistor_network(voltage, resistors):

    V1 = VoltageSource(
        name="V1",
        nodes=("n1", "0"),
        voltage=voltage
    )

    circuit = Circuit()
    circuit.add(V1)

    for resistor in resistors:
        circuit.add(resistor)

    simulation = Simulation(circuit)

    simulation.run(
        t_start=0,
        t_stop=1e-9,
        dt=1e-9,
        initial_voltages={"n1": voltage}
    )

    return simulation


# Resistor component tests

@pytest.mark.parametrize(
    "resistance, voltage",
    [
        (1, 1),
        (1, -1),
        (1, 0),
        (2, 4),
        (2, -4),
        (1e-3, 1),
        (1e3, 12),
        (1e9, 12),
    ]
)
def test_resistor_ohms_law(resistance, voltage):

    resistor = Resistor(
        name="R1",
        nodes=("n1", "0"),
        resistance=resistance
    )

    current = resistor.current(voltage)

    assert np.isclose(current, voltage / resistance)

    assert np.isclose(
        resistor.voltage(current),
        voltage
    )


@pytest.mark.parametrize(
    "resistance",
    [
        1e-3,
        1,
        1e3,
        1e9
    ]
)
def test_resistor_conductance(resistance):

    resistor = Resistor(
        name="R1",
        nodes=("n1", "0"),
        resistance=resistance
    )

    assert np.isclose(
        resistor.conductance(),
        1 / resistance
    )


def test_resistor_set_parameter():

    resistor = Resistor(
        name="R1",
        nodes=("n1", "0"),
        resistance=2
    )

    resistor.set_parameter("resistance", 4)

    assert resistor.resistance == 4
    assert np.isclose(resistor.current(8), 2)
    assert np.isclose(resistor.conductance(), 0.25)


@pytest.mark.parametrize(
    "resistance",
    [
        0,
        -1,
        -1e-9
    ]
)
def test_resistor_invalid_resistance(resistance):

    with pytest.raises(ValueError):

        Resistor(
            name="R1",
            nodes=("n1", "0"),
            resistance=resistance
        )


@pytest.mark.parametrize(
    "resistance",
    [
        0,
        -1,
        -1e-9
    ]
)
def test_resistor_set_invalid_parameter(resistance):

    resistor = Resistor(
        name="R1",
        nodes=("n1", "0"),
        resistance=2
    )

    with pytest.raises(ValueError):
        resistor.set_parameter("resistance", resistance)

    # Original parameter should remain unchanged.

    assert resistor.resistance == 2


# Circuit tests

@pytest.mark.parametrize(
    "voltage",
    [
        -12,
        -1,
        -1e-6,
        0,
        1e-6,
        1,
        12
    ]
)
def test_resistor_parallel_equivalence(voltage):

    # Single resistor circuit

    Rs = Resistor(
        name="Rs",
        nodes=("n1", "0"),
        resistance=1
    )

    s_simulation = simulate_resistor_network(
        voltage,
        [Rs]
    )


    # Two parallel resistor circuit

    Rp1 = Resistor(
        name="Rp1",
        nodes=("n1", "0"),
        resistance=2
    )

    Rp2 = Resistor(
        name="Rp2",
        nodes=("n1", "0"),
        resistance=2
    )

    p_simulation = simulate_resistor_network(
        voltage,
        [Rp1, Rp2]
    )


    # Currents

    I_single = s_simulation.current("Rs")[-1]

    I_p1 = p_simulation.current("Rp1")[-1]
    I_p2 = p_simulation.current("Rp2")[-1]

    I_parallel = I_p1 + I_p2


    # Assertions

    np.testing.assert_allclose(
        I_single,
        voltage,
        rtol=1e-10,
        atol=1e-14
    )

    np.testing.assert_allclose(
        I_p1,
        voltage / 2,
        rtol=1e-10,
        atol=1e-14
    )

    np.testing.assert_allclose(
        I_p2,
        voltage / 2,
        rtol=1e-10,
        atol=1e-14
    )

    np.testing.assert_allclose(
        I_single,
        I_parallel,
        rtol=1e-10,
        atol=1e-14
    )
