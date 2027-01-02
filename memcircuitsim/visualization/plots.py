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

def plot_dataset(
    dataset,
    time_scale=1.0,
    time_unit="s",
):
    """Plot the I-V, I-t, and V-t curves of a dataset.

    Only curves with the required measurement data are plotted.

    Parameters
    ----------
    dataset : Dataset
        Measurement dataset to plot.
    time_scale : float, optional
        Multiplier applied to time for the horizontal axis.
    time_unit : str, optional
        Label for the horizontal-axis time unit.

    Returns
    -------
    tuple
        Matplotlib figure and dictionary of axes, keyed by "IV",
        "IT", and "VT". Only axes for available curves are included.
    """
    import matplotlib.pyplot as plt

    curves = []

    if dataset.voltage is not None and dataset.current is not None:
        curves.append("IV")

    if dataset.current is not None:
        curves.append("IT")

    if dataset.voltage is not None:
        curves.append("VT")

    if not curves:
        raise ValueError("Dataset contains no measurement data.")

    fig, axes = plt.subplots(
        len(curves),
        1,
        figsize=(7, 4.5 * len(curves)),
        squeeze=False,
    )

    axes = {
        curve: ax
        for curve, ax in zip(curves, axes[:, 0])
    }

    label = dataset.name or "Dataset"
    time = dataset.time * time_scale

    for curve, ax in axes.items():

        if curve == "IV":
            ax.plot(
                dataset.voltage,
                dataset.current,
                label=label,
            )
            ax.set_xlabel("Voltage (V)")
            ax.set_ylabel("Current (A)")
            ax.set_title("I-V")

        elif curve == "IT":
            ax.plot(
                time,
                dataset.current,
                label=label,
            )
            ax.set_xlabel(f"Time ({time_unit})")
            ax.set_ylabel("Current (A)")
            ax.set_title("I-t")

        elif curve == "VT":
            ax.plot(
                time,
                dataset.voltage,
                label=label,
            )
            ax.set_xlabel(f"Time ({time_unit})")
            ax.set_ylabel("Voltage (V)")
            ax.set_title("V-t")

        ax.legend(frameon=False)
        _format_axes(ax)

    fig.tight_layout()

    return fig, axes

def plot_datasets(
    datasets,
    time_scale=1.0,
    time_unit="s",
):
    """Plot I-V, I-t, and V-t curves for multiple datasets.

    All available curves of the same type are plotted on the same
    axes. Each dataset is identified by its name in the legend.

    Parameters
    ----------
    datasets : iterable of Dataset
        Measurement datasets to plot.
    time_scale : float, optional
        Multiplier applied to time for the horizontal axes.
    time_unit : str, optional
        Label for the horizontal-axis time units.

    Returns
    -------
    tuple
        Matplotlib figure and dictionary of axes, keyed by "IV",
        "IT", and "VT". Only axes for which measurement data are
        available are included.
    """
    import matplotlib.pyplot as plt

    datasets = list(datasets)

    curves = []

    if any(
        dataset.voltage is not None and dataset.current is not None
        for dataset in datasets
    ):
        curves.append("IV")

    if any(dataset.current is not None for dataset in datasets):
        curves.append("IT")

    if any(dataset.voltage is not None for dataset in datasets):
        curves.append("VT")

    if not curves:
        raise ValueError("No measurement data available to plot.")

    fig, axes = plt.subplots(
        len(curves),
        1,
        figsize=(7, 4.5 * len(curves)),
        squeeze=False,
    )

    axes = {
        curve: ax
        for curve, ax in zip(curves, axes[:, 0])
    }

    for dataset in datasets:

        label = dataset.name or "Dataset"
        time = dataset.time * time_scale

        if "IV" in axes and dataset.voltage is not None and dataset.current is not None:
            axes["IV"].plot(
                dataset.voltage,
                dataset.current,
                label=label,
            )

        if "IT" in axes and dataset.current is not None:
            axes["IT"].plot(
                time,
                dataset.current,
                label=label,
            )

        if "VT" in axes and dataset.voltage is not None:
            axes["VT"].plot(
                time,
                dataset.voltage,
                label=label,
            )

    for curve, ax in axes.items():

        if curve == "IV":
            ax.set_xlabel("Voltage (V)")
            ax.set_ylabel("Current (A)")
            ax.set_title("I-V")

        elif curve == "IT":
            ax.set_xlabel(f"Time ({time_unit})")
            ax.set_ylabel("Current (A)")
            ax.set_title("I-t")

        elif curve == "VT":
            ax.set_xlabel(f"Time ({time_unit})")
            ax.set_ylabel("Voltage (V)")
            ax.set_title("V-t")

        ax.legend(frameon=False)
        _format_axes(ax)

    fig.tight_layout()

    return fig, axes