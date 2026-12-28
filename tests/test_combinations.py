import numpy as np
import pytest

from memcircuitsim.components import (
    Resistor,
    Capacitor,
    Inductor,
    VoltageSource
)

from memcircuitsim.circuit import Circuit
from memcircuitsim.simulation import Simulation


# Helper functions

def simulate_circuit(components, source_voltage, dt, n_steps, initial_voltages):

    V1 = VoltageSource(
        name="V1",
        nodes=("n1", "0"),
        voltage=source_voltage
    )

    circuit = Circuit()
    circuit.add(V1)

    for component in components:
        circuit.add(component)

    simulation = Simulation(circuit)

    simulation.run(
        t_start=0,
        t_stop=n_steps * dt,
        dt=dt,
        initial_voltages=initial_voltages
    )

    return simulation


# RC circuit tests

@pytest.mark.parametrize(
    "resistance, capacitance, voltage",
    [
        (1e3, 1e-6, 1.0),
        (2e3, 5e-7, -2.0),
        (100, 1e-3, 0.5),
    ]
)
def test_rc_series(resistance, capacitance, voltage):

    R = Resistor(
        name="R1",
        nodes=("n1", "n2"),
        resistance=resistance
    )

    C = Capacitor(
        name="C1",
        nodes=("n2", "0"),
        capacitance=capacitance
    )

    tau = resistance * capacitance
    dt = tau / 100
    n_steps = 300

    simulation = simulate_circuit(
        [R, C],
        voltage,
        dt,
        n_steps,
        {
            "n1": voltage,
            "n2": 0.0
        }
    )


    # Results

    I_R = simulation.current("R1")
    I_C = simulation.current("C1")

    V_R = simulation.voltage("n1", "n2")
    V_C = simulation.voltage("n2", "0")


    # Expected backward Euler solution

    q = 1 / (1 + dt / tau)
    n = np.arange(1, len(simulation.time))

    I_expected = (voltage / resistance) * q**n
    V_C_expected = voltage * (1 - q**n)


    # Assertions

    np.testing.assert_allclose(
        I_R[1:],
        I_expected,
        rtol=1e-7,
        atol=1e-12
    )

    np.testing.assert_allclose(
        I_C[1:],
        I_expected,
        rtol=1e-7,
        atol=1e-12
    )

    np.testing.assert_allclose(
        V_C[1:],
        V_C_expected,
        rtol=1e-7,
        atol=1e-10
    )

    # KCL

    np.testing.assert_allclose(
        I_R[1:],
        I_C[1:],
        rtol=1e-7,
        atol=1e-12
    )

    # KVL

    np.testing.assert_allclose(
        V_R + V_C,
        voltage,
        rtol=1e-7,
        atol=1e-10
    )


@pytest.mark.parametrize(
    "resistance, capacitance, voltage_slope",
    [
        (1e3, 2e-6, 1e3),
        (2e3, 1e-6, -2e3),
        (100, 5e-6, 500),
    ]
)
def test_rc_parallel(resistance, capacitance, voltage_slope):

    R = Resistor(
        name="R1",
        nodes=("n1", "0"),
        resistance=resistance
    )

    C = Capacitor(
        name="C1",
        nodes=("n1", "0"),
        capacitance=capacitance
    )

    dt = 1e-5
    n_steps = 100

    simulation = simulate_circuit(
        [R, C],
        lambda t: voltage_slope * t,
        dt,
        n_steps,
        {"n1": 0.0}
    )


    # Results

    t = simulation.time
    V = simulation.voltage("n1", "0")

    I_R = simulation.current("R1")
    I_C = simulation.current("C1")
    I_V = simulation.current("V1")

    I_total = I_R + I_C


    # Expected currents

    I_R_expected = voltage_slope * t / resistance
    I_C_expected = capacitance * voltage_slope


    # Assertions

    np.testing.assert_allclose(
        I_R,
        I_R_expected,
        rtol=1e-7,
        atol=1e-12
    )

    np.testing.assert_allclose(
        I_C[1:],
        I_C_expected,
        rtol=1e-7,
        atol=1e-12
    )

    np.testing.assert_allclose(
        V,
        voltage_slope * t,
        rtol=1e-7,
        atol=1e-10
    )

    # KCL: source current has the opposite sign to load current.

    np.testing.assert_allclose(
        I_V[1:],
        -I_total[1:],
        rtol=1e-7,
        atol=1e-12
    )


# RL circuit tests

@pytest.mark.parametrize(
    "resistance, inductance, voltage",
    [
        (100, 10e-3, 1.0),
        (10, 1e-3, -2.0),
        (1e3, 1e-2, 5.0),
    ]
)
def test_rl_series(resistance, inductance, voltage):

    R = Resistor(
        name="R1",
        nodes=("n1", "n2"),
        resistance=resistance
    )

    L = Inductor(
        name="L1",
        nodes=("n2", "0"),
        inductance=inductance
    )

    tau = inductance / resistance
    dt = tau / 100
    n_steps = 300

    simulation = simulate_circuit(
        [R, L],
        voltage,
        dt,
        n_steps,
        {
            "n1": voltage,
            "n2": voltage
        }
    )


    # Results

    I_R = simulation.current("R1")
    I_L = simulation.current("L1")

    V_R = simulation.voltage("n1", "n2")
    V_L = simulation.voltage("n2", "0")


    # Expected backward Euler solution

    q = 1 / (1 + resistance * dt / inductance)
    n = np.arange(1, len(simulation.time))

    I_expected = (
        voltage / resistance
    ) * (1 - q**n)


    # Assertions

    np.testing.assert_allclose(
        I_L[1:],
        I_expected,
        rtol=1e-7,
        atol=1e-12
    )

    np.testing.assert_allclose(
        I_R,
        I_L,
        rtol=1e-7,
        atol=1e-12
    )

    # KVL

    np.testing.assert_allclose(
        V_R + V_L,
        voltage,
        rtol=1e-7,
        atol=1e-10
    )


@pytest.mark.parametrize(
    "resistance, inductance, voltage_slope",
    [
        (1e3, 1e-3, 1e3),
        (2e3, 4e-3, -2e3),
        (500, 2e-3, 500),
    ]
)
def test_rl_parallel(resistance, inductance, voltage_slope):

    R = Resistor(
        name="R1",
        nodes=("n1", "0"),
        resistance=resistance
    )

    L = Inductor(
        name="L1",
        nodes=("n1", "0"),
        inductance=inductance
    )

    dt = 1e-5
    n_steps = 100

    simulation = simulate_circuit(
        [R, L],
        lambda t: voltage_slope * t,
        dt,
        n_steps,
        {"n1": 0.0}
    )


    # Results

    t = simulation.time
    I_R = simulation.current("R1")
    I_L = simulation.current("L1")
    I_V = simulation.current("V1")

    I_total = I_R + I_L


    # Expected currents

    n = np.arange(len(t))

    I_R_expected = voltage_slope * t / resistance

    I_L_expected = (
        voltage_slope * dt**2 /
        (2 * inductance)
    ) * n * (n + 1)


    # Assertions

    np.testing.assert_allclose(
        I_R,
        I_R_expected,
        rtol=1e-7,
        atol=1e-12
    )

    np.testing.assert_allclose(
        I_L,
        I_L_expected,
        rtol=1e-7,
        atol=1e-12
    )

    # KCL

    np.testing.assert_allclose(
        I_V[1:],
        -I_total[1:],
        rtol=1e-7,
        atol=1e-12
    )


# RLC circuit tests

def test_rlc_series():

    resistance = 10
    inductance = 1e-3
    capacitance = 1e-6
    voltage = 1.0

    R = Resistor(
        name="R1",
        nodes=("n1", "n2"),
        resistance=resistance
    )

    L = Inductor(
        name="L1",
        nodes=("n2", "n3"),
        inductance=inductance
    )

    C = Capacitor(
        name="C1",
        nodes=("n3", "0"),
        capacitance=capacitance
    )

    dt = 1e-6
    n_steps = 500

    simulation = simulate_circuit(
        [R, L, C],
        voltage,
        dt,
        n_steps,
        {
            "n1": voltage,
            "n2": voltage,
            "n3": 0.0
        }
    )


    # Results

    I_R = simulation.current("R1")
    I_L = simulation.current("L1")
    I_C = simulation.current("C1")

    V_R = simulation.voltage("n1", "n2")
    V_L = simulation.voltage("n2", "n3")
    V_C = simulation.voltage("n3", "0")


    # KCL: series branch currents must be equal.

    np.testing.assert_allclose(
        I_R,
        I_L,
        rtol=1e-7,
        atol=1e-12
    )

    np.testing.assert_allclose(
        I_L,
        I_C,
        rtol=1e-7,
        atol=1e-12
    )

    # KVL

    np.testing.assert_allclose(
        V_R + V_L + V_C,
        voltage,
        rtol=1e-7,
        atol=1e-10
    )

    # Resistor constitutive equation

    np.testing.assert_allclose(
        I_R,
        V_R / resistance,
        rtol=1e-7,
        atol=1e-12
    )

    # Inductor backward Euler equation

    np.testing.assert_allclose(
        V_L[1:],
        inductance * np.diff(I_L) / dt,
        rtol=1e-7,
        atol=1e-10
    )

    # Capacitor backward Euler equation

    np.testing.assert_allclose(
        I_C[1:],
        capacitance * np.diff(V_C) / dt,
        rtol=1e-7,
        atol=1e-12
    )


@pytest.mark.parametrize(
    "resistance, inductance, capacitance, voltage_slope",
    [
        (1e3, 1e-3, 1e-6, 1e3),
        (2e3, 2e-3, 2e-6, -2e3),
        (500, 5e-3, 5e-6, 500),
    ]
)
def test_rlc_parallel(
    resistance,
    inductance,
    capacitance,
    voltage_slope
):

    R = Resistor(
        name="R1",
        nodes=("n1", "0"),
        resistance=resistance
    )

    L = Inductor(
        name="L1",
        nodes=("n1", "0"),
        inductance=inductance
    )

    C = Capacitor(
        name="C1",
        nodes=("n1", "0"),
        capacitance=capacitance
    )

    dt = 1e-5
    n_steps = 100

    simulation = simulate_circuit(
        [R, L, C],
        lambda t: voltage_slope * t,
        dt,
        n_steps,
        {"n1": 0.0}
    )


    # Results

    t = simulation.time

    I_R = simulation.current("R1")
    I_L = simulation.current("L1")
    I_C = simulation.current("C1")
    I_V = simulation.current("V1")

    I_total = I_R + I_L + I_C


    # Expected currents

    n = np.arange(len(t))

    I_R_expected = (
        voltage_slope * t / resistance
    )

    I_C_expected = (
        np.full(len(t), capacitance * voltage_slope)
    )

    I_L_expected = (
        voltage_slope * dt**2 /
        (2 * inductance)
    ) * n * (n + 1)


    # Assertions

    np.testing.assert_allclose(
        I_R,
        I_R_expected,
        rtol=1e-7,
        atol=1e-12
    )

    np.testing.assert_allclose(
        I_C[1:],
        I_C_expected[1:],
        rtol=1e-7,
        atol=1e-12
    )

    np.testing.assert_allclose(
        I_L,
        I_L_expected,
        rtol=1e-7,
        atol=1e-12
    )

    # KCL

    np.testing.assert_allclose(
        I_V[1:],
        -I_total[1:],
        rtol=1e-7,
        atol=1e-12
    )


def test_rc_series_subdivided_current(monkeypatch):

    resistance = 1e3
    capacitance = 1e-6
    voltage = 1.0

    R = Resistor(
        name="R1",
        nodes=("n1", "n2"),
        resistance=resistance
    )

    C = Capacitor(
        name="C1",
        nodes=("n2", "0"),
        capacitance=capacitance
    )

    tau = resistance * capacitance
    dt = tau / 10

    circuit = Circuit()
    circuit.add(VoltageSource(
        name="V1",
        nodes=("n1", "0"),
        voltage=voltage
    ))
    circuit.add(R)
    circuit.add(C)

    simulation = Simulation(circuit)

    original_newton_solve = simulation.solver._newton_solve
    calls = 0

    def fail_once(
        x,
        t,
        dt,
        previous_voltages,
        previous_inductor_currents
    ):
        nonlocal calls

        calls += 1

        if calls == 1:
            raise RuntimeError("Force time-step subdivision.")

        return original_newton_solve(
            x,
            t,
            dt,
            previous_voltages,
            previous_inductor_currents
        )

    monkeypatch.setattr(
        simulation.solver,
        "_newton_solve",
        fail_once
    )

    simulation.run(
        t_start=0.0,
        t_stop=dt,
        dt=dt,
        initial_voltages={
            "n1": voltage,
            "n2": 0.0
        }
    )

    q = 1 / (1 + dt / (2 * tau))

    V_C_mid = voltage * (1 - q)
    V_C_final = voltage * (1 - q**2)

    I_expected = (
        capacitance *
        (V_C_final - V_C_mid) /
        (dt / 2)
    )

    np.testing.assert_allclose(
        simulation.voltage("n2", "0")[-1],
        V_C_final,
        rtol=1e-7,
        atol=1e-12
    )

    np.testing.assert_allclose(
        simulation.current("C1")[-1],
        I_expected,
        rtol=1e-7,
        atol=1e-12
    )

    assert calls == 3
