import numpy as np
from export import mat, mesh
from rig import v
from scipy.interpolate import CubicSpline
from scipy.spatial import cKDTree


def attach(base, shifts):
    # Trace the upper lid from the tear duct to the outer corner on both sides.
    ids = [6847, 6886, 6844, 6841, 6838, 6785, 6784, 6790, 6793, 6796, 6799, 6805]
    mirror = cKDTree(v).query(v[ids] * [-1, 1, 1])[1]
    t = (v[ids, 0] - 0.16) / 0.252

    def build(pos, mode=None):
        pts = []
        faces = []
        offset = 0

        def strip(rows):
            nonlocal offset
            n, h, m, _ = rows.shape
            step = np.arange(n * h * m).reshape(n, h, m) + offset
            quads = np.stack(
                [step[:, :-1, :-1], step[:, :-1, 1:], step[:, 1:, 1:], step[:, 1:, :-1]], -1
            )
            faces.append(quads.reshape(-1, 4))
            pts.append(rows.reshape(-1, 3))
            offset += rows.size // 3

        rng = np.random.default_rng(753)
        for sign, ix, blink in [(1, ids, "blinkLeft"), (-1, mirror, "blinkRight")]:
            line = CubicSpline(t, pos[ix], axis=0)
            u = np.linspace(0.065, 0.999, 48)
            a = line(u)
            a[:, 2] += 0.008
            taper = np.sin(u * np.pi) ** 0.4 * np.minimum(1, (u - 0.065) * 10)
            w = (0.005 + 0.04 * u**2) * taper
            edges = a.copy()
            a[:, 1] -= (0.001 + 0.008 * u**2) * taper
            edges[:, 1] += w
            edges[:, 2] += 0.002
            strip(np.stack([a, edges], 1)[None])

            # Three slightly different lengths per tuft. Keep the same strand
            # layout at every expression endpoint.
            roots = np.linspace(0.14, 0.988, 22) + rng.uniform(-0.01, 0.01, 22)
            u = np.repeat(roots, 3) + np.tile([-0.013, 0, 0.013], len(roots))
            start = line(u)
            start[:, 2] += 0.009
            length = (0.037 + 0.073 * u**1.4) * rng.uniform(0.89, 1.11, len(u))
            length *= np.tile([0.72, 1.0, 0.85], len(roots)) * np.minimum(1.0, u * 3.4)
            jitter = np.repeat(rng.normal(0, 0.06, len(roots)), 3) + rng.normal(0, 0.032, len(u))
            width = (0.002 + 0.0035 * u**2) * rng.uniform(0.75, 1.15, len(u))
            s = np.linspace(0, 1, 7)[None, :]
            dx = (1.03 * u - 0.11 + jitter)[:, None] * s * (1.18 - 0.26 * s)
            dy = (1.36 * s * s - 0.59 * s) * (1 - 0.52 * u[:, None] ** 2)
            if mode == blink:
                dy[:] = -0.49 * s + 0.17 * s**2
            dz = s * (0.99 - 0.21 * s) * np.ones_like(dx)
            path = start[:, None, :] + np.stack([sign * dx, dy, dz], -1) * length[:, None, None]
            cross = np.stack([np.ones_like(dx), -0.55 * sign * dx, np.zeros_like(dx)], -1)
            rad = width[:, None, None] * (1 - s[:, :, None] ** 1.2)
            strip(np.stack([path + cross * rad, path - cross * rad], 2))
        return np.vstack(pts), np.vstack(faces)

    P, F = build(base)
    tags = ["blinkLeft", "blinkRight", "happy", "relaxed", "skeptical", "laugh", "angry", "surprised"]
    targets = {k: build(base + shifts[k], k)[0] - P for k in tags}
    mesh("Eyelashes", P, F, "head", mat("Lashes", "261818", rough=0.93, emit=0.13), targets=targets)
