from pathlib import Path

import numpy as np

DATA_DIR = Path(__file__).parent.parent / "dataraw"


def read_data_file(filepath):
    data = np.loadtxt(filepath)
    energy = data[:, 0]
    xmu = data[:, 1]
    return energy, xmu
