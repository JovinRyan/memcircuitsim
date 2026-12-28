
import numpy as np
import matplotlib.pyplot as plt

from memcircuitsim.components import (
    Inductor,
    VoltageGate,
    VoltageSource
)

from memcircuitsim.circuit import Circuit
from memcircuitsim.solver import TransientSolver

from memcircuitsim.parameter_fitting.optimize_parameters import (
    optimize_parameters
)
from memcircuitsim.visualization import draw_circuit

# Simulation function

def simulate_voltage_gate_inductor(parameters, time, frequency):

    log_L, log_R, V_threshold, log_Vmax, phase = parameters

    L = 10**log_L
    R = 10**log_R
    Vmax = 10**log_Vmax

    # Components

    V1 = VoltageSource(
        name="V1",
        nodes=("n1", "0"),
        voltage=lambda t: Vmax * np.sin(
            2 * np.pi * frequency * t + phase
        )
    )

    L1 = Inductor(
        name="L1",
        nodes=("n1", "n2"),
        inductance=L
    )

    VG1 = VoltageGate(
        name="VG1",
        nodes=("n2", "0"),
        V_threshold=V_threshold,
        resistance=R
    )


    # Circuit

    circuit = Circuit()

    circuit.add(V1)
    circuit.add(L1)
    circuit.add(VG1)

    # Initial conditions

    V_initial = Vmax * np.sin(phase)


    # Simulation

    solver = TransientSolver(circuit)

    results = solver.solve_transient(
        time,
        initial_voltages={
            "n1": V_initial,
            "n2": 0.0
        }
    )


    # Results

    voltage_model = results["voltages"][
        :, results["nodes"].index("n1")
    ]

    current_model = results["currents"]["L1"]

    return {
        "voltage": voltage_model,
        "current": current_model
    }


# Plotting function

def plot_results(
    time,
    voltage_data,
    current_data,
    model_data,
    frequency,
    title,
    model_label
):

    voltage_model = model_data["voltage"]
    current_model = model_data["current"]

    fig, axes = plt.subplots(3, 1, figsize=(7, 9))


    # V-t Plot

    axes[0].scatter(
        time * 1e9,
        voltage_data,
        s=5,
        alpha=0.4,
        label="Data"
    )

    axes[0].plot(
        time * 1e9,
        voltage_model,
        label=model_label
    )

    axes[0].set_xlabel("Time (ns)")
    axes[0].set_ylabel("Voltage (V)")
    axes[0].set_title("Source Voltage vs Time")
    axes[0].legend(frameon=False)


    # I-t Plot

    axes[1].scatter(
        time[1:] * 1e9,
        current_data[1:] * 1e3,
        s=5,
        alpha=0.4,
        label="Data"
    )

    axes[1].plot(
        time[1:] * 1e9,
        current_model[1:] * 1e3,
        label=model_label
    )

    axes[1].set_xlabel("Time (ns)")
    axes[1].set_ylabel("Current (mA)")
    axes[1].set_title("Inductor Current vs Time")
    axes[1].legend(frameon=False)


    # I-V Plot: last two cycles

    iv_mask = time >= time[-1] - 2 / frequency

    axes[2].scatter(
        voltage_data[iv_mask],
        current_data[iv_mask] * 1e3,
        s=7,
        alpha=0.4,
        label="Data"
    )

    axes[2].plot(
        voltage_model[iv_mask],
        current_model[iv_mask] * 1e3,
        label=model_label
    )

    axes[2].set_xlabel("Source Voltage (V)")
    axes[2].set_ylabel("Current (mA)")
    axes[2].set_title("Pinched I-V Hysteresis")
    axes[2].legend(frameon=False)


    # Formatting

    fig.suptitle(title)

    for ax in axes:

        ax.minorticks_on()
        ax.tick_params(
            which="both",
            direction="in",
            top=True,
            right=True
        )

    fig.tight_layout()


# Generate synthetic data

frequency = 50e6

n_cycles = 10
steps_per_cycle = 300

dt = 1 / (frequency * steps_per_cycle)

time = np.arange(
    0,
    n_cycles / frequency + dt / 2,
    dt
)


# True circuit parameters

L_true = 1e-6
R_true = 1.5e3
V_threshold_true = 2.5
Vmax_true = 12.0
phase_true = 0.0

true_parameters = [
    np.log10(L_true),
    np.log10(R_true),
    V_threshold_true,
    np.log10(Vmax_true),
    phase_true
]


# Generate ideal data

data_clean = simulate_voltage_gate_inductor(
    true_parameters,
    time,
    frequency
)


# Add measurement noise

rng = np.random.default_rng(42)

sigma_voltage = 5e-3
sigma_current = 20e-5

voltage_data = (
    data_clean["voltage"] +
    rng.normal(0, sigma_voltage, len(time))
)

current_data = (
    data_clean["current"] +
    rng.normal(0, sigma_current, len(time))
)


# Experimental data dictionary

data = {
    "voltage": voltage_data,
    "current": current_data
}


# Initial parameter guesses

x0 = [
    np.log10(1.3e-6),
    np.log10(1.8e3),
    2.8,
    np.log10(11.0),
    0.1
]


# Parameter bounds

lower_bounds = [
    np.log10(1e-8),
    np.log10(1e2),
    0.1,
    np.log10(6.0),
    -np.pi
]

upper_bounds = [
    np.log10(1e-5),
    np.log10(1e5),
    8.0,
    np.log10(20.0),
    np.pi
]


# Residual normalization

scales = {
    "voltage": sigma_voltage,
    "current": sigma_current
}


# Exclude initial current sample

masks = {
    "current": np.arange(len(time)) > 0
}


# Pre-fitting simulation

initial_model = simulate_voltage_gate_inductor(
    x0,
    time,
    frequency
)


# Pre-fitting plots

plot_results(
    time,
    voltage_data,
    current_data,
    initial_model,
    frequency,
    "Voltage-Gated Inductor - Before Fitting",
    "Initial Guess"
)


# Optimization

fit = optimize_parameters(
    simulation_function=simulate_voltage_gate_inductor,
    parameters=x0,
    data=data,
    model_args=(time, frequency),
    scales=scales,
    masks=masks,
    bounds=(lower_bounds, upper_bounds),
    method="trf",
    loss="linear",
    x_scale="jac",
    max_nfev=1000
)


# Fitted parameters

L_fit = 10**fit.x[0]
R_fit = 10**fit.x[1]
V_threshold_fit = fit.x[2]
Vmax_fit = 10**fit.x[3]
phase_fit = fit.x[4]


# Post-fitting simulation

fitted_model = simulate_voltage_gate_inductor(
    fit.x,
    time,
    frequency
)

# Draw optimized circuit


V1 = VoltageSource(
    name="V1",
    nodes=("n1", "0"),
    voltage=lambda t: Vmax_fit * np.sin(
        2 * np.pi * frequency * t + phase_fit
    )
)

L1 = Inductor(
    name="L1",
    nodes=("n1", "n2"),
    inductance=L_fit
)

VG1 = VoltageGate(
    name="VG1",
    nodes=("n2", "0"),
    V_threshold=V_threshold_fit,
    resistance=R_fit
)

optimized_circuit = Circuit()

optimized_circuit.add(V1)
optimized_circuit.add(L1)
optimized_circuit.add(VG1)

drawing = draw_circuit(
    optimized_circuit,
    layout={
        "0": (0, 0),
        "n1": (0, 3),
        "n2": (4, 3),
    },
    show_node_labels=False
)

drawing.draw()

# Post-fitting plots

plot_results(
    time,
    voltage_data,
    current_data,
    fitted_model,
    frequency,
    "Voltage-Gated Inductor - After Fitting",
    "Fitted Model"
)


# Parameter comparison

print("\nTrue parameters:")
print(f"Inductance:       {L_true:.6e} H")
print(f"Gate resistance:  {R_true:.6e} Ohm")
print(f"Threshold voltage: {V_threshold_true:.6e} V")
print(f"Voltage amplitude: {Vmax_true:.6e} V")
print(f"Phase:            {phase_true:.6f} rad")


print("\nInitial parameters:")
print(f"Inductance:       {10**x0[0]:.6e} H")
print(f"Gate resistance:  {10**x0[1]:.6e} Ohm")
print(f"Threshold voltage: {x0[2]:.6e} V")
print(f"Voltage amplitude: {10**x0[3]:.6e} V")
print(f"Phase:            {x0[4]:.6f} rad")


print("\nFitted parameters:")
print(f"Inductance:       {L_fit:.6e} H")
print(f"Gate resistance:  {R_fit:.6e} Ohm")
print(f"Threshold voltage: {V_threshold_fit:.6e} V")
print(f"Voltage amplitude: {Vmax_fit:.6e} V")
print(f"Phase:            {phase_fit:.6f} rad")

print(f"\nResidual cost: {fit.cost:.6e}")
print(f"Optimization successful: {fit.success}")
print(f"Message: {fit.message}")


plt.show()
