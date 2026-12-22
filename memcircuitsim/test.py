from memcircuitsim.components import VoltageGate

VG1 = VoltageGate(
    name="VG1",
    nodes=("n1", "n2"),
    V_threshold=2.5,
    resistance=12/(6*10**9)
)

import numpy as np
import matplotlib.pyplot as plt

V = np.linspace(-12, 12, 1000)

I = np.array([VG1.current(v) for v in V])

fig, ax = plt.subplots(figsize=(7, 4.5))

ax.plot(V, I)

ax.set_xlabel("Voltage (V)")
ax.set_ylabel("Current (A)")
ax.set_title("Voltage Gate I–V Curve")

ax.minorticks_on()
ax.tick_params(which="both", direction="in", top=True, right=True)

fig.tight_layout()
plt.show()