import pandas as pd
import numpy as np
from pathlib import Path

from memcircuitsim.parameter_fitting import Dataset


def read_IVT_csv(
    filepath: Path,
    I_header: str = "current",
    V_header: str = "voltage",
    T_header: str = "time",
    dataset_name: str = "External Dataset",
) -> Dataset:
    """Read current, voltage, and time data from a CSV file.

    Parameters
    ----------
    filepath : Path
        Path to the CSV file.
    I_header : str, optional
        Column name containing current data (nA).
    V_header : str, optional
        Column name containing voltage data (V).
    T_header : str, optional
        Column name containing time data (s).
    dataset_name : str, optional
        Name assigned to the resulting dataset.

    Returns
    -------
    Dataset
        Dataset containing the filtered time, voltage, and current
        arrays. Only samples with strictly increasing time values
        are retained. The maximum time step is set to the largest
        difference between consecutive retained samples.
    """
    data_csv = pd.read_csv(filepath)

    I = data_csv[I_header].to_numpy()
    V = data_csv[V_header].to_numpy()
    T = data_csv[T_header].to_numpy()

    running_time_max = np.maximum.accumulate(T)
    mask = np.r_[True, T[1:] > running_time_max[:-1]]

    T = T[mask]
    V = V[mask]
    I = I[mask]

    return Dataset(
        T,
        V,
        I,
        max_dt=max(np.diff(T)),
        name=dataset_name,
    )
