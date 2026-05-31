import numpy as np

from zeus.constants import PI


def make_window(x, xmin, xmax, dx, window_type):
    win = np.ones_like(x)
    window_type = window_type.lower()
    if dx <= 0:
        win[(x < xmin) | (x > xmax)] = 0
        return win

    if window_type == "hanning":
        left_region = (x >= xmin - dx) & (x < xmin + dx)
        right_region = (x > xmax - dx) & (x <= xmax + dx)
        for i in np.where(left_region)[0]:
            arg = PI * (x[i] - (xmin - dx)) / (2 * dx)
            win[i] = np.cos(arg) ** 2
        for i in np.where(right_region)[0]:
            arg = PI * (x[i] - (xmax - dx)) / (2 * dx)
            win[i] = np.sin(arg) ** 2
    elif window_type in ("kaiser", "kaiser-bessel"):
        beta = 2.5
        left_region = (x >= xmin - dx) & (x < xmin + dx)
        right_region = (x > xmax - dx) & (x <= xmax + dx)
        for i in np.where(left_region)[0]:
            arg = 1 - ((x[i] - (xmin - dx)) / dx) ** 2
            if arg >= 0:
                win[i] = np.i0(beta * np.sqrt(arg)) / np.i0(beta)
            else:
                win[i] = 0
        for i in np.where(right_region)[0]:
            arg = 1 - ((x[i] - (xmax + dx)) / dx) ** 2
            if arg >= 0:
                win[i] = np.i0(beta * np.sqrt(arg)) / np.i0(beta)
            else:
                win[i] = 0
    else:
        win[(x < xmin) | (x > xmax)] = 0

    win[(x >= xmin + dx) & (x <= xmax - dx)] = 1.0
    win[(x < xmin - dx) | (x > xmax + dx)] = 0.0
    return win
