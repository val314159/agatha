import numpy as np
from scipy.interpolate import PchipInterpolator


def smooth(t):
    u = np.clip(t, 0.0, 1.0)
    return u * u * (3 - 2 * u)


def curve(y, points):
    h, z = np.array(points).T
    return PchipInterpolator(h, z)(np.clip(y, h[0], h[-1]))


def lids(p):
    # Eyelid contour, tapered along the outside corner, leaving eye centers fixed.
    x, y, z = p.T
    X = abs(x)
    t = smooth((z - 1.002) / 0.18) * np.exp(-(((y - 6.84) / 0.115) ** 4) - ((X - 0.315) / 0.195) ** 6)
    s = 1 / (1 + np.exp(np.clip(-20 * (X - 0.344), -40, 40)))
    dx = 0.008 * s * t + 0.001 * t * np.exp(-(((X - 0.145) / 0.08) ** 2))
    dy = (0.003 * s - 0.004) * t
    # Taper the open corners and ease the lower lid up to meet the iris.
    gap = 6.85 + 0.08 * (X - 0.29) - y
    dy += 0.008 * t * smooth((gap + 0.006) / 0.042) * np.exp(-(((X - 0.292) / 0.163) ** 4))
    dy += 0.004 * t * smooth((-gap + 0.003) / 0.043) * np.exp(-(((X - 0.283) / 0.075) ** 2))
    dy -= 0.005 * t * np.exp(-(((X - 0.16) / 0.057) ** 2))
    dz = 0.005 * s * t
    return np.c_[dx * np.sign(x), dy, dz]


def refine(p):
    x, y, z = p.T
    X = abs(x)
    a = smooth((z - 0.32) / 0.58) * smooth((y - 5.50) / 0.36) * smooth((7.48 - y) / 0.35)
    sg = np.sign(x)

    def G(x0, y0, rx, ry):
        return np.exp(-(((X - x0) / rx) ** 2) - ((y - y0) / ry) ** 2)

    # Lower the nasal base and lips relative to the horizontal pupil line.
    dy = curve(
        y,
        [
            (5.40, 0.0),
            (5.67, 0.0),
            (5.84, -0.032),
            (6.05, -0.055),
            (6.25, -0.065),
            (6.404, -0.057),
            (6.525, -0.055),
            (6.68, -0.022),
            (6.81, 0.0),
            (7.87, 0.0),
        ],
    )
    dy *= np.exp(-((X / 0.44) ** 4)) * smooth((z - 0.76) / 0.38)
    # Smooth jaw underside into the chin point. Retain neck and head joints.
    dy += 0.044 * G(0.0, 5.81, 0.61, 0.178) * smooth((1.19 - z) / 0.39)
    dy += 0.007 * G(0.31, 5.94, 0.209, 0.154) - 0.009 * G(0.0, 5.859, 0.14, 0.091)
    # Taper the mandible and keep a more defined change in plane below the cheekbone.
    dx = -0.014 * G(0.251, 5.922, 0.231, 0.136) + 0.008 * G(0.428, 6.10, 0.155, 0.117)
    dx += 0.001 * G(0.499, 6.197, 0.15, 0.136) - 0.022 * G(0.544, 6.380, 0.158, 0.148)
    dx += 0.007 * G(0.575, 6.658, 0.183, 0.148)
    # Give height and forward projection to the malar eminences.
    dz = 0.044 * G(0.385, 6.622, 0.191, 0.169) + 0.009 * G(0.49, 6.659, 0.134, 0.099)
    dz += 0.014 * G(0.245, 6.559, 0.126, 0.127) - 0.014 * G(0.38, 6.35, 0.142, 0.114)
    dz -= 0.006 * G(0.455, 6.295, 0.123, 0.128)
    dy += 0.020 * G(0.407, 6.609, 0.194, 0.149)
    dz += 0.007 * G(0.49, 6.226, 0.111, 0.122)
    # Ease between the eyes, then shape bridge, lobule and alae separately.
    core = smooth((z - 1.12) / 0.23)
    bridge = curve(
        y,
        [
            (6.345, 0),
            (6.421, 0.004),
            (6.472, 0.046),
            (6.511, 0.042),
            (6.548, 0.032),
            (6.587, 0.010),
            (6.657, -0.003),
            (6.73, -0.012),
            (6.835, -0.024),
            (6.9, -0.014),
            (7, 0.001),
            (7.10, 0.002),
            (7.24, 0.0),
        ],
    )
    dz += bridge * np.exp(-((X / 0.101) ** 2)) * core
    dz -= 0.014 * G(0.083, 6.687, 0.05, 0.154) * core
    dz += 0.023 * G(0.118, 6.512, 0.039, 0.055) * core
    dz -= 0.010 * G(0.077, 6.465, 0.027, 0.032) * core
    dz += 0.008 * G(0.046, 6.552, 0.04, 0.05) * core
    dx += 0.010 * G(0.05, 6.540, 0.045, 0.058) * core + 0.009 * G(0.133, 6.495, 0.055, 0.071) * core
    dx -= 0.009 * G(0.084, 6.72, 0.062, 0.142) * core
    dy += 0.002 * G(0.124, 6.493, 0.048, 0.057) * core
    dy += 0.010 * G(0.02, 6.54, 0.072, 0.086) * core + 0.013 * G(0.016, 6.436, 0.062, 0.047) * core
    # Round the lower outline of the tip and give the nostrils a defined rim.
    dz += 0.013 * G(0.0, 6.485, 0.065, 0.043) * core + 0.014 * G(0.01, 6.536, 0.071, 0.041) * core
    dz -= 0.012 * G(0.01, 6.597, 0.101, 0.075) * core
    dz += 0.012 * G(0.134, 6.496, 0.045, 0.044) * core
    dy += 0.005 * G(0.084, 6.460, 0.044, 0.039) * core
    dy -= 0.006 * G(0.14, 6.481, 0.033, 0.044) * core
    dx -= 0.011 * G(0.152, 6.484, 0.092, 0.094) * core
    # Relax the upper lip projection and give the jaw a small rounded apex.
    dz -= 0.024 * G(0.0, 6.316, 0.164, 0.051)
    dz += 0.014 * G(0.0, 6.176, 0.113, 0.051)
    dz -= 0.001 * G(0.0, 6.099, 0.14, 0.052)
    dz += 0.027 * G(0.0, 5.985, 0.228, 0.137)
    dz -= 0.011 * G(0.24, 6.02, 0.12, 0.107)
    dy += 0.004 * G(0.211, 6.235, 0.095, 0.061)
    dx += 0.008 * G(0.195, 6.259, 0.091, 0.073)
    dx *= smooth(X / 0.22) * smooth((z - 0.425) / 0.47)
    off = p + np.c_[sg * dx, dy, dz] * a[:, None] + lids(p)
    # Define the alar groove and round the underside, in sculpt coordinates.
    x, y, z = off.T
    X = abs(x)

    def mark(x0, y0, z0, rx, ry, rz):
        return np.exp(-(((X - x0) / rx) ** 2) - ((y - y0) / ry) ** 2 - ((z - z0) / rz) ** 2)

    bump = mark(0.146, 6.451, 1.445, 0.054, 0.056, 0.064)
    divot = mark(0.171, 6.459, 1.354, 0.039, 0.061, 0.027)
    corner = mark(0.114, 6.463, 1.512, 0.039, 0.051, 0.041)
    dx = 0.012 * bump - 0.009 * divot - 0.012 * corner
    dy = 0.027 * mark(0.115, 6.394, 1.363, 0.083, 0.068, 0.081)
    dy -= 0.010 * mark(0.10, 6.438, 1.519, 0.055, 0.051, 0.046)
    dy -= 0.011 * mark(0.0, 6.412, 1.55, 0.070, 0.046, 0.048)
    dy += 0.006 * mark(0.028, 6.507, 1.57, 0.071, 0.052, 0.071)
    dz = 0.015 * bump - 0.013 * divot + 0.005 * mark(0.0, 6.42, 1.56, 0.050, 0.036, 0.067)
    dz -= 0.005 * mark(0.00, 6.485, 1.60, 0.052, 0.058, 0.039)
    # A slight sweep in the nostril arch, with softer wings.
    dy += 0.017 * mark(0.087, 6.434, 1.511, 0.039, 0.042, 0.046)
    dy -= 0.005 * mark(0.097, 6.396, 1.408, 0.04, 0.049, 0.045)
    dy -= 0.004 * mark(0.138, 6.444, 1.43, 0.03, 0.049, 0.098)
    dx -= 0.006 * bump
    dz += 0.009 * mark(0.033, 6.418, 1.543, 0.06, 0.048, 0.042)
    dz += 0.008 * mark(0.056, 6.324, 1.408, 0.107, 0.054, 0.064)
    dy += 0.003 * mark(0.012, 6.51, 1.588, 0.061, 0.078, 0.045)
    return off + np.c_[sg * dx, dy, dz]


def chinUV(p, u, t):
    x, y, z = p.T
    h = smooth((6.08 - y) / 0.251)
    under = smooth((1.333 - z) / 0.229)
    t = np.minimum(t + under * h * 73, 1328.0)
    lim = np.interp(
        t,
        [0, 180, 290, 450, 670, 990, 1100, 1200, 1260, 1290, 1300, 1318, 1340],
        [430, 396, 355, 385, 398, 335, 294, 197, 134, 87, 62, 51, 60],
    )
    return 562 + np.clip(u - 562, -lim, lim), t
