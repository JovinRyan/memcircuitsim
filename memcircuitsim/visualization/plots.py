def _get_axes(ax=None):
    """Get a Matplotlib figure and axes."""
    import matplotlib.pyplot as plt

    if ax is None:
        fig, ax = plt.subplots(figsize=(7, 4.5))
    else:
        fig = ax.figure

    return fig, ax


def _format_axes(ax):
    """Apply the project's standard plot formatting."""
    ax.minorticks_on()
    ax.tick_params(
        which="both",
        direction="in",
        top=True,
        right=True,
    )


def plot_voltage(
    simulation,
    node1,
    node2="0",
    ax=None,
    time_scale=1.0,
    time_unit="s",
):
    """Plot the voltage between two circuit nodes.

    Parameters
    ----------
    simulation : Simulation
        Completed simulation.
    node1 : str
        First node. Its voltage is the positive reference.
    node2 : str, optional
        Second node. Defaults to ground.
    ax : matplotlib.axes.Axes, optional
        Existing axes to plot on.
    time_scale : float, optional
        Multiplier applied to time for the horizontal axis.
    time_unit : str, optional
        Label for the horizontal-axis time unit.

    Returns
    -------
    tuple
        Matplotlib figure and axes.
    """
    fig, ax = _get_axes(ax)

    time = simulation.time * time_scale
    voltage = simulation.voltage(node1, node2)

    ax.plot(
        time,
        voltage,
        label=f"V({node1}, {node2})",
    )

    ax.set_xlabel(f"Time ({time_unit})")
    ax.set_ylabel("Voltage (V)")
    ax.legend(frameon=False)

    _format_axes(ax)
    fig.tight_layout()

    return fig, ax


def plot_current(
    simulation,
    component_name,
    ax=None,
    time_scale=1.0,
    time_unit="s",
):
    """Plot the current through a circuit component.

    Positive current flows from the component's first terminal to
    its second terminal.

    Parameters
    ----------
    simulation : Simulation
        Completed simulation.
    component_name : str
        Name of the component whose current is plotted.
    ax : matplotlib.axes.Axes, optional
        Existing axes to plot on.
    time_scale : float, optional
        Multiplier applied to time for the horizontal axis.
    time_unit : str, optional
        Label for the horizontal-axis time unit.

    Returns
    -------
    tuple
        Matplotlib figure and axes.
    """
    fig, ax = _get_axes(ax)

    time = simulation.time * time_scale
    current = simulation.current(component_name)

    ax.plot(
        time,
        current,
        label=f"I({component_name})",
    )

    ax.set_xlabel(f"Time ({time_unit})")
    ax.set_ylabel("Current (A)")
    ax.legend(frameon=False)

    _format_axes(ax)
    fig.tight_layout()

    return fig, ax