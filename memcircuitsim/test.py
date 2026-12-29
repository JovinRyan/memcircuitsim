import numpy as np
import matplotlib.pyplot as plt

from memcircuitsim.circuit import Circuit
from memcircuitsim.components import Inductor, VoltageGate, VoltageSource
from memcircuitsim.parameter_fitting import (
    Dataset,
    FitParameter,
    fit_circuit,
)
from memcircuitsim.solver import TransientSolver
from memcircuitsim.visualization import draw_circuit


# Circuit: component values here are placeholders for fitted parameters.

circuit = Circuit()
circuit.add(VoltageSource("V1", ("n1", "0"), 0.0))
circuit.add(Inductor("L1", ("n1", "n2"), 1.0))
circuit.add(VoltageGate("VG1", ("n2", "0"), V_threshold=1.0, resistance=1.0))


def sine(frequency, amplitude, phase):
    return lambda t: amplitude * np.sin(2 * np.pi * frequency * t + phase)


# Synthetic measurements: replace with loaded experimental data.

true_values = {"L": 1e-6, "R": 1.5e3, "Vt": 2.5, "Vmax": 12.0}
sigma_voltage = 5e-3
sigma_current = 20e-5
rng = np.random.default_rng(42)
frequencies = [25e6, 50e6, 100e6]

datasets = []

for frequency in frequencies:

    truth = Circuit()
    truth.add(VoltageSource(
        "V1", ("n1", "0"), sine(frequency, true_values["Vmax"], 0.0)
    ))
    truth.add(Inductor("L1", ("n1", "n2"), true_values["L"]))
    truth.add(VoltageGate(
        "VG1", ("n2", "0"), true_values["Vt"], true_values["R"]
    ))

    time = np.linspace(0.0, 5 / frequency, 1501)

    results = TransientSolver(truth).solve_transient(time)
    voltage = results["voltages"][:, results["nodes"].index("n1")]
    current = results["currents"]["L1"]

    # Keep every third sample, to show that data need not match the
    # simulation grid.
    time, voltage, current = time[::3], voltage[::3], current[::3]

    datasets.append(Dataset(
        time,
        voltage=voltage + rng.normal(0, sigma_voltage, len(time)),
        current=current + rng.normal(0, sigma_current, len(time)),
        max_dt=1 / (frequency * 300),
        name=f"{frequency / 1e6:g} MHz",
    ))


def set_drive(circuit, values, dataset):

    frequency = float(dataset.name.split()[0]) * 1e6
    circuit.get_component("V1").set_parameter(
        "voltage_source",
        sine(frequency, values["Vmax"], values["phase"])
    )


# Fit

fit = fit_circuit(
    circuit,
    parameters={
        "L1.inductance": FitParameter(1.3e-6, 1e-8, 1e-5),
        "VG1.resistance": FitParameter(1.8e3, 1e2, 1e5),
        "VG1.V_threshold": FitParameter(2.8, 0.1, 8.0),
        "Vmax": FitParameter(11.0, 6.0, 20.0),
        "phase": FitParameter(0.1, -np.pi, np.pi),
    },
    datasets=datasets,
    voltage_nodes=("n1", "0"),
    current_component="L1",
    setup=set_drive,
    scales={"voltage": sigma_voltage, "current": sigma_current},
)

for key, value in fit.values.items():
    print(f"{key:18s}{value:.6e}")

print(f"Success: {fit.optimization.success}, cost: {fit.optimization.cost:.6e}")


# Plots

fig, axes = plt.subplots(len(datasets), 2, figsize=(10, 9))

for row, dataset, model in zip(axes, datasets, fit.predictions):

    row[0].scatter(dataset.time * 1e9, dataset.current * 1e3, s=5, alpha=0.4)
    row[0].plot(model["time"][1:] * 1e9, model["current"][1:] * 1e3)
    row[0].set(title=dataset.name, xlabel="Time (ns)", ylabel="Current (mA)")

    row[1].scatter(dataset.voltage, dataset.current * 1e3, s=5, alpha=0.4)
    row[1].plot(model["voltage"][1:], model["current"][1:] * 1e3)
    row[1].set(xlabel="Voltage (V)", ylabel="Current (mA)")

fig.tight_layout()

draw_circuit(
    fit.circuits[0],
    layout={"0": (0, 0), "n1": (0, 3), "n2": (4, 3)},
).draw()

plt.show()