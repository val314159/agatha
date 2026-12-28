import numpy as np
from refineface import smooth


# Deform the existing sculpt and every expression endpoint in the same coordinates.
def orbit(p):
    x, y, z = p.T
    X = abs(x)
    mask = smooth((z - 0.985) / 0.192) * np.exp(-(((y - 6.84) / 0.182) ** 4))
    side = np.exp(-(((X - 0.455) / 0.122) ** 2) - ((y - 6.823) / 0.11) ** 2)
    recess = -0.036 * np.exp(-(((X - 0.29) / 0.227) ** 6)) - 0.026 * side
    return mask * recess


def socket(p):
    x, y, z = p.T
    X = abs(x)
    inner = np.exp(-(((X - 0.182) / 0.06) ** 2))
    outer = np.exp(-(((X - 0.416) / 0.072) ** 2))
    t = smooth((z - 1.014) / 0.165) * np.exp(-(((y - 6.84) / 0.105) ** 4) - ((X - 0.3) / 0.192) ** 6)
    dx = (-0.013 * outer + 0.010 * inner) * t
    dy = t * (
        -0.012 * outer
        - 0.006 * inner
        - 0.011 * smooth((y - 6.824) / 0.052)
        + 0.004 * np.exp(-(((X - 0.278) / 0.062) ** 2))
    )
    dy -= 0.008 * t * np.exp(-(((X - 0.300) / 0.088) ** 2)) * smooth((6.841 - y) / 0.028)
    dy += (
        0.021
        * np.exp(-(((X - 0.41) / 0.097) ** 2) - ((y - 7.045) / 0.069) ** 2)
        * smooth((z - 0.975) / 0.2)
    )
    dy -= (
        0.010
        * np.exp(-(((X - 0.16) / 0.064) ** 2) - ((y - 6.978) / 0.085) ** 2)
        * smooth((z - 0.975) / 0.2)
    )
    # Round the inner corner and open the medial half of the upper lid.
    # Apply the same local deformation to the blink and expression endpoints.
    upper = smooth((y - 6.814) / 0.044)
    inner_lid = np.exp(-(((X - 0.193) / 0.054) ** 2))
    dx += t * (0.011 * inner_lid - 0.011 * outer)
    dy += t * upper * (
        0.012 * np.exp(-(((X - 0.22) / 0.048) ** 2))
        - 0.002 * np.exp(-(((X - 0.286) / 0.038) ** 2))
        + 0.001 * outer
    )
    # Let the lower lid meet the iris with a gentle curve, above the tear duct.
    dy += t * (1 - upper) * (
        0.015 * np.exp(-(((X - 0.199) / 0.057) ** 2))
        + 0.005 * np.exp(-(((X - 0.368) / 0.055) ** 2))
    )
    dy -= 0.012 * t * np.exp(-(((X - 0.153) / 0.024) ** 2))
    # Wrap the corners over the sclera as they move toward the pupil.
    dz = orbit(p) + t * (0.012 * outer + 0.014 * inner_lid)
    return p + np.c_[dx * np.sign(x), dy, dz]


def shape(p):
    x, y, z = p.T
    X = abs(x)

    def bell(a, b, c, d):
        return np.exp(-(((X - a) / c) ** 2) - ((y - b) / d) ** 2)

    mask = smooth((z - 0.6) / 0.52) * smooth((y - 5.54) / 0.18)
    # Recede the brow root, move the nose tip up and round the transition.
    a = smooth((z - 1.225) / 0.158)
    dz = -0.013 * bell(0.0, 6.824, 0.093, 0.13)
    dz += 0.018 * bell(0.0, 6.641, 0.102, 0.092)
    dz -= 0.021 * bell(0.0, 6.475, 0.085, 0.072)
    dz += 0.008 * bell(0.066, 6.481, 0.038, 0.054)
    dy = 0.043 * bell(0.01, 6.477, 0.121, 0.111) * smooth((z - 1.385) / 0.14)
    dy += 0.009 * bell(0.105, 6.442, 0.075, 0.088)
    dz += 0.016 * bell(0.122, 6.456, 0.049, 0.058)
    dz -= 0.009 * bell(0.156, 6.455, 0.031, 0.067)
    # Profile around the lips and rounded end of the chin.
    dz += 0.012 * bell(0.023, 6.263, 0.127, 0.076) - 0.014 * bell(0.0, 6.132, 0.15, 0.064)
    dz -= 0.027 * bell(0.0, 5.99, 0.24, 0.109)
    dz -= 0.015 * bell(0.0, 5.909, 0.18, 0.075)
    dz -= 0.010 * bell(0.0, 6.341, 0.117, 0.045)
    dz -= 0.002 * bell(0.0, 6.219, 0.122, 0.024)
    dz += 0.006 * bell(0.147, 6.186, 0.056, 0.056)
    dy += 0.003 * bell(0.13, 6.201, 0.077, 0.09)
    dy += 0.004 * bell(0.0, 6.19, 0.193, 0.126)
    dy += 0.004 * bell(0.194, 6.206, 0.099, 0.122)
    dy = dy * a - 0.026 * bell(0.0, 5.861, 0.187, 0.104) * smooth((z - 1.035) / 0.241)
    dy += 0.016 * bell(0.30, 5.896, 0.231, 0.146) * smooth((1.17 - z) / 0.30)
    dz *= smooth((z - 0.98) / 0.326)
    dz += 0.009 * bell(0.24, 6.189, 0.091, 0.113) * a
    # Soften the high point of the cheek just below the outer canthus.
    dz -= 0.011 * bell(0.42, 6.61, 0.126, 0.135)
    return socket(p + np.c_[np.zeros_like(x), dy * mask, dz * mask])
