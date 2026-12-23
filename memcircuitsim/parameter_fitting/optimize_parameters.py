import numpy as np
from scipy.optimize import least_squares
from .residual import calculate_residual

def optimize_parameters(
    simulation_function,
    parameters,
    data,
    model_args=(),
    model_kwargs=None,
    scales=None,
    weights=None,
    masks=None,
    bounds=(-np.inf, np.inf),
    method="trf",
    loss="linear",
    f_scale=1.0,
    x_scale="jac",
    max_nfev=None,
    verbose=0
):
    """
    Optimize circuit parameters against experimental data.

    Parameters
    ----------
    simulation_function : callable
        Function that accepts a parameter array and returns
        a dictionary of simulated measurement arrays.

    parameters : array_like
        Initial parameter guesses, in the same order expected
        by simulation_function.

    data : dict
        Dictionary containing experimental measurement arrays.

    model_args : tuple, optional
        Additional positional arguments passed to simulation_function.

    model_kwargs : dict, optional
        Additional keyword arguments passed to simulation_function.

    scales : dict, optional
        Residual normalization scales for each measurement channel.

    weights : dict, optional
        Relative weights for each measurement channel.

    masks : dict, optional
        Boolean masks specifying which data points to include.

    bounds : tuple, optional
        Lower and upper parameter bounds.

    method : str, optional
        Optimization method used by least_squares.

    loss : str, optional
        Loss function used by least_squares.

    f_scale : float, optional
        Robust loss transition scale.

    x_scale : str or array_like, optional
        Parameter scaling used by least_squares.

    max_nfev : int, optional
        Maximum number of function evaluations.

    verbose : int, optional
        Optimization verbosity.

    Returns
    -------
    scipy.optimize.OptimizeResult
        Optimization results, including fitted parameters in result.x.
    """

    parameters = np.asarray(parameters, dtype=float)

    if parameters.ndim != 1:
        raise ValueError("parameters must be a one-dimensional array.")

    if len(parameters) == 0:
        raise ValueError("At least one parameter is required.")

    if not np.all(np.isfinite(parameters)):
        raise ValueError("Initial parameters must be finite.")

    model_kwargs = {} if model_kwargs is None else model_kwargs

    # Residual function for optimization

    def objective(parameter_values):

        return calculate_residual(
            parameter_values,
            simulation_function,
            data,
            model_args=model_args,
            model_kwargs=model_kwargs,
            scales=scales,
            weights=weights,
            masks=masks
        )

    # Optimization

    result = least_squares(
        objective,
        parameters,
        bounds=bounds,
        method=method,
        loss=loss,
        f_scale=f_scale,
        x_scale=x_scale,
        max_nfev=max_nfev,
        verbose=verbose
    )

    return result
