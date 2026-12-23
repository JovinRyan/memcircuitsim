
import numpy as np


def calculate_residual(
    parameters,
    simulation_function,
    data,
    model_args=(),
    model_kwargs=None,
    scales=None,
    weights=None,
    masks=None
):
    """
    Calculate the combined residual between simulated and experimental data.

    Parameters
    ----------
    parameters : array_like
        Model parameters supplied to the simulation function.

    simulation_function : callable
        Function that accepts parameters and returns a dictionary
        containing simulated measurement arrays.

    data : dict
        Dictionary containing experimental measurement arrays.

    model_args : tuple, optional
        Additional positional arguments passed to the simulation function.

    model_kwargs : dict, optional
        Additional keyword arguments passed to the simulation function.

    scales : dict, optional
        Residual normalization scales for each measurement channel.
        Defaults to 1.0 for each channel.

    weights : dict, optional
        Relative weights for each measurement channel.
        Defaults to 1.0 for each channel.

    masks : dict, optional
        Boolean masks specifying which data points to include.

    Returns
    -------
    numpy.ndarray
        Concatenated normalized residual vector.
    """

    if not callable(simulation_function):
        raise TypeError("simulation_function must be callable.")

    if not isinstance(data, dict) or not data:
        raise ValueError("data must be a non-empty dictionary.")

    model_kwargs = {} if model_kwargs is None else model_kwargs
    scales = {} if scales is None else scales
    weights = {} if weights is None else weights
    masks = {} if masks is None else masks

    parameters = np.asarray(parameters, dtype=float)

    if parameters.ndim != 1:
        raise ValueError("parameters must be a one-dimensional array.")

    if not np.all(np.isfinite(parameters)):
        raise ValueError("parameters must contain finite values.")

    # Run simulation

    model_data = simulation_function(
        parameters,
        *model_args,
        **model_kwargs
    )

    if not isinstance(model_data, dict):
        raise TypeError(
            "simulation_function must return a dictionary."
        )

    residuals = []

    for channel, experimental_data in data.items():

        if channel not in model_data:
            raise KeyError(
                f"Simulation results are missing channel '{channel}'."
            )

        experimental_data = np.asarray(
            experimental_data,
            dtype=float
        )

        simulated_data = np.asarray(
            model_data[channel],
            dtype=float
        )

        if experimental_data.shape != simulated_data.shape:
            raise ValueError(
                f"Shape mismatch for '{channel}': "
                f"experimental {experimental_data.shape}, "
                f"simulated {simulated_data.shape}."
            )

        # Normalization scale

        scale = np.asarray(
            scales.get(channel, 1.0),
            dtype=float
        )

        try:
            scale = np.broadcast_to(
                scale,
                experimental_data.shape
            )

        except ValueError as error:
            raise ValueError(
                f"Invalid scale shape for '{channel}'."
            ) from error

        # Data mask

        valid = np.isfinite(experimental_data)

        if channel in masks:

            mask = np.asarray(
                masks[channel],
                dtype=bool
            )

            try:
                mask = np.broadcast_to(mask, valid.shape)

            except ValueError as error:
                raise ValueError(
                    f"Invalid mask shape for '{channel}'."
                ) from error

            valid &= mask

        if not np.any(valid):
            raise ValueError(
                f"No valid data points for '{channel}'."
            )

        if not np.all(np.isfinite(simulated_data[valid])):
            raise ValueError(
                f"Non-finite simulation results for '{channel}'."
            )

        if (
            not np.all(np.isfinite(scale[valid]))
            or np.any(scale[valid] <= 0)
        ):
            raise ValueError(
                f"Scales for '{channel}' must be finite and positive."
            )

        # Calculate residual

        residual = (
            simulated_data[valid] -
            experimental_data[valid]
        ) / scale[valid]

        # Channel weighting

        weight = weights.get(channel, 1.0)

        if not np.isfinite(weight) or weight <= 0:
            raise ValueError(
                f"Weight for '{channel}' must be positive and finite."
            )

        residual *= np.sqrt(weight)

        residuals.append(residual.ravel())

    return np.concatenate(residuals)
