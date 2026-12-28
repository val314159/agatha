import numpy as np
from export import mat, mesh
from rig import v
from scipy.interpolate import CubicSpline
from scipy.spatial import cKDTree


def attach(base, shifts):
    # Anchor the lash line on the real upper and lower lid loops.
    loops = [
        [6847, 6886, 6844, 6841, 6838, 6785, 6784, 6790, 6793, 6796, 6799, 6805],
        [6856, 6837, 6834, 6831, 6828, 6825, 6820, 6817, 6814, 6811, 6808],
    ]
    tree = cKDTree(v)
    anchors = []
    for side in [1, -1]:
        for k, ids in enumerate(loops):
            ix = tree.query(v[ids] * [side, 1, 1])[1]
            t = (abs(v[ix, 0]) - 0.16) / 0.252
            anchors.append((side, k == 0, ix, t))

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
        for sign, top, ix, t in anchors:
            line = CubicSpline(t, pos[ix], axis=0)
            closed = top and mode == ("blinkLeft" if sign == 1 else "blinkRight")
            u = np.linspace(0.064, 0.994, 44)
            a = line(u)
            a[:, 2] += 0.006
            taper = np.sin(u * np.pi) ** 0.5
            w = ((0.008 + 0.032 * u**1.25) if top else 0.0013) * taper
            edges = a.copy()
            a[:, 1] += (-0.003 if top else 0.0006) * taper
            edges[:, 1] += w if top else -w
            edges[:, 2] += 0.002
            strip(np.stack([a, edges], 1)[None])
            count = 63 if top else 29
            u = np.linspace(0.113 if top else 0.145, 0.99, count) + rng.uniform(-0.005, 0.005, count)
            start = line(u)
            start[:, 2] += 0.006
            start[:, 1] += 0.002 if top else -0.001
            length = (0.049 + 0.067 * u**1.5 if top else 0.020 + 0.022 * u) * rng.uniform(
                0.72, 1.13, count
            )
            jitter = rng.normal(0, 0.074, count)
            length *= np.minimum(1.0, u * 4)
            width = (0.0027 if top else 0.0011) * rng.uniform(0.58, 1.3, count)
            s = np.linspace(0, 1, 7)[None, :]
            dx = (1.27 * u - 0.235 + jitter)[:, None] * s * (0.72 + 0.21 * s)
            dy = (0.84 * s * s - 0.20 * s if top else -0.62 * s + 0.13 * s * s) * (
                1 - 0.55 * u[:, None] ** 2
            )
            if closed:
                dy -= 1.05 * s
            dz = s * (0.99 - 0.21 * s) * np.ones_like(dx)
            path = start[:, None, :] + np.stack([sign * dx, dy, dz], -1) * length[:, None, None]
            cross = np.stack([np.ones_like(dx), -0.55 * sign * dx, np.zeros_like(dx)], -1)
            rad = width[:, None, None] * (1 - s[:, :, None] ** 1.4)
            strip(np.stack([path + cross * rad, path - cross * rad], 2))
        return np.vstack(pts), np.vstack(faces)

    P, F = build(base)
    tags = ["blinkLeft", "blinkRight", "happy", "relaxed", "skeptical", "laugh", "angry", "surprised"]
    targets = {k: build(base + shifts[k], k)[0] - P for k in tags}
    mesh("Eyelashes", P, F, "head", mat("Lashes", "251717", rough=0.94, emit=0.04), targets=targets)
