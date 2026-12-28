from math import pi

import numpy as np
from export import mat
from groom import Geo, blend, unitvec
from rig import b, skin, v, weights
from scipy.interpolate import CubicSpline
from scipy.spatial import cKDTree

P = skin(v, weights)
F = b["faceVerts"].reshape(-1, 4)[:, [0, 1, 2, 0, 2, 3]].reshape(-1, 3)
tree = cKDTree(P[:13380])


def closeweights(X):
    d, ind = tree.query(X, k=4)
    wf = 1 / (d + 0.015) ** 2
    return (weights[ind] * wf[:, :, None]).sum(1) / wf.sum(1)[:, None]


def ray(points, dirs, faces):
    tri = P[faces]
    p0 = tri[:, 0]
    a = tri[:, 1] - p0
    bb = tri[:, 2] - p0
    wp = []
    V = []
    for p, d in zip(points, dirs):
        h = np.cross(d, bb)
        det = (a * h).sum(1)
        s = p - p0
        q = np.cross(s, a)
        with np.errstate(divide="ignore", invalid="ignore"):
            u = (s * h).sum(1) / det
            w = (q @ d) / det
            t = (bb * q).sum(1) / det
            ids = np.where((u >= -1e-5) & (w >= -1e-5) & (u + w <= 1.00001) & (t > 0))[0]
        if not len(ids):
            V.append(p + 0.42 * d)
            wp.append(closeweights(np.array([V[-1]]))[0])
            continue
        i = ids[np.argmin(t[ids])]
        V.append(p + t[i] * d)
        wp.append(np.array([1 - u[i] - w[i], u[i], w[i]]) @ weights[faces[i]])
    return np.array(V), np.array(wp)


def jewelry():
    metal = Geo()
    dark = Geo()
    phi = np.linspace(0, 2 * pi, 64)
    for k in [0, 1]:
        half = np.array(
            [
                [0, 5.09, 0.72],
                [0.225, 5.14, 0.677],
                [0.36, 5.23, 0.576],
                [0.455, 5.32, 0.481],
                [0.478, 5.405, 0.323],
                [0.465, 5.454, 0.082],
                [0.32, 5.45, -0.136],
                [0, 5.46, -0.219],
            ]
            if k == 0
            else [
                [0, 4.47, 1.122],
                [0.201, 4.54, 1.075],
                [0.384, 4.689, 1.002],
                [0.513, 4.91, 0.839],
                [0.573, 5.106, 0.673],
                [0.57, 5.262, 0.521],
                [0.525, 5.36, 0.358],
                [0.422, 5.413, 0.032],
                [0.30, 5.45, -0.151],
                [0, 5.46, -0.229],
            ]
        )
        p = np.vstack([half, half[-2::-1] * [-1, 1, 1]])
        metal.tube(
            p,
            0.010 + 0.004 * k,
            "ffce78",
            lambda p: blend(np.clip((p[:, 1] - 4.7) / 1.35, 0, 0.62), "neck", "upperChest"),
            ref=(0, 1, 0),
            steps=100,
            n=6,
        )
        x, y, z = p[0]
        if k == 0:
            a = np.linspace(0, 2 * pi, 38)
            pt = np.stack(
                [
                    0.078 * np.sin(a) ** 3,
                    y
                    - 0.064
                    + 0.0055 * (13 * np.cos(a) - 5 * np.cos(2 * a) - 2 * np.cos(3 * a) - np.cos(4 * a)),
                    z + 0.035 - 0.025 * np.cos(a),
                ],
                axis=1,
            )
            metal.tube(pt, 0.010, "fac168", closeweights, n=6, steps=48)
            metal.sphere(
                [x, y - 0.009, z + 0.013], [0.019, 0.027, 0.018], "ffd18b", closeweights(p[:1]), n=8, m=7
            )
        else:
            z += 0.035
            pt = np.stack(
                [0.05 * np.sin(phi), y - 0.051 + 0.064 * np.cos(phi), z - 0.033 * np.cos(phi)], 1
            )
            metal.tube(pt, 0.011, "ffce75", closeweights, n=7, steps=34)
            r = np.array(
                [[0.073, 0.019], [0.073, -0.019], [-0.073, -0.019], [-0.073, 0.019], [0.073, 0.019]]
            )
            case = np.array(
                [np.c_[r[:, 0], np.full(5, y - h), r[:, 1] + z + h * 0.56] for h in [0.082, 0.24]]
            )
            metal.patch(case, "efad4d", closeweights(case.reshape(-1, 3)))
            metal.sphere(
                [0, y - 0.155, z + 0.113],
                [0.015, 0.021, 0.009],
                "78471f",
                closeweights(case[0, :1]),
                n=9,
                m=6,
            )
    phi = np.linspace(0, 2 * pi, 80)
    belt = []
    for y in [0.707, 0.727, 0.86, 0.917]:
        belt.append(
            np.stack([1.586 * np.sin(phi), y - 0.035 * np.cos(phi), 0.186 + 1.196 * np.cos(phi)], 1)
        )
    belt = np.array(belt)
    dark.patch(belt, "130e10", closeweights(belt.reshape(-1, 3)))
    metal.tube(
        [
            [-0.17, 0.828, 1.401],
            [0.17, 0.828, 1.401],
            [0.17, 0.68, 1.401],
            [-0.17, 0.68, 1.401],
            [-0.17, 0.828, 1.401],
        ],
        0.026,
        "cd914c",
        closeweights,
        n=7,
        steps=22,
    )
    dark.build("Belt", mat("Oiled leather", rough=0.59, emit=0.07))
    metal.build("Heart and padlock", mat("Brushed gold", rough=0.27, metal=0.32, emit=0.1))


def marks():
    tat = Geo()
    for s in [-1, 1]:
        lines = []

        def stroke(xy, r=0.010, n=36):
            e = CubicSpline(np.linspace(0, 1, len(xy)), xy)(np.linspace(0, 1, n))
            lines.append(
                (
                    e,
                    np.broadcast_to(r, (n,))
                    if np.isscalar(r)
                    else np.interp(np.linspace(0, 1, n), np.linspace(0, 1, len(r)), r),
                )
            )

        if s < 0:
            for X, Y, rot, size in [(1.94, 0.11, 0.32, 0.295), (2.67, 0.015, 0.85, 0.24)]:
                for a in np.linspace(0, 2 * pi, 6, endpoint=False) + rot:
                    tangent = np.array([np.cos(a), np.sin(a)]) * size
                    normal = np.array([-np.sin(a), np.cos(a)]) * size
                    l = np.array([X, Y])
                    pts = [
                        l + tangent * k + normal * g
                        for k, g in [
                            (0, 0),
                            (0.56, 0.188),
                            (0.8, 0.10),
                            (1.06, -0.14),
                            (0.56, -0.23),
                            (0.26, -0.12),
                            (0, 0),
                        ]
                    ]
                    stroke(pts, [0.006, 0.012, 0.008, 0.004, 0.011, 0.01, 0.004], 24)
                    stroke(
                        [l, l + tangent * 0.25, l + 0.66 * tangent + 0.036 * normal],
                        [0.008, 0.005, 0.001],
                        12,
                    )
                for a in np.arange(0, 2 * np.pi, 0.94):
                    stroke([l, l + 0.09 * np.array([np.cos(a), np.sin(a)])], 0.007, 5)
            stroke(
                [
                    [1.6, 0.04],
                    [1.78, 0.41],
                    [2.01, 0.42],
                    [2.29, 0.23],
                    [2.61, -0.38],
                    [2.87, -0.21],
                    [3.11, 0.095],
                ],
                [0.004, 0.018, 0.01, 0.022, 0.002],
            )
            stroke(
                [[1.84, -0.21], [2.04, -0.29], [2.34, -0.13], [2.68, 0.33], [2.94, 0.28]],
                [0.001, 0.011, 0.016, 0.006, 0.001],
            )
        for i in range(2):
            k = 2.04 + 0.59 * i
            stroke(
                [
                    [k - 0.25, 0.69],
                    [k - 0.16, 0.46],
                    [k + 0.11, 0.22],
                    [k + 0.2, -0.04],
                    [k + 0.12, -0.34],
                    [k - 0.08, -0.66],
                ],
                [0.004, 0.021, 0.010, 0.015, 0.002],
            )
            for X, Y, A in [
                (k - 0.11, 0.4, -1),
                (k, 0.32, 1),
                (k + 0.14, 0.19, -1),
                (k + 0.2, -0.12, 1),
            ]:
                stroke(
                    [[X, Y], [X + 0.067 * A, Y + 0.016], [X + 0.139 * A, Y + 0.092]],
                    [0.02, 0.015, 0.001],
                    9,
                )
        region = F[
            (s * P[F, 0].mean(1) > 1.36) & (s * P[F, 0].mean(1) < 3.32) & (P[F, 1].mean(1) > 3.86)
        ]
        a = np.vstack([e for e, r in lines])
        start = np.stack([s * a[:, 0], np.full(len(a), 4.55), np.full(len(a), 0.23)], axis=1)
        th = a[:, 1] * 1.96 + 0.35
        dr = np.stack([np.zeros(len(a)), np.sin(th), np.cos(th)], axis=1)
        pp, ww = ray(start, dr, region)
        k = 0
        for xy, r in lines:
            loc = slice(k, k + len(xy))
            k += len(xy)
            p = pp[loc] + dr[loc] * 0.006
            t = unitvec(np.gradient(p, axis=0))
            width = unitvec(np.cross(t, dr[loc])) * r[:, None]
            patch = np.stack([p - width, p + width], axis=1)
            tat.patch(patch, "34282a", np.repeat(ww[loc], 2, axis=0))
    tat.build("Lilies and thorns", mat("Ink", rough=0.98, emit=0.014))


def attach():
    jewelry()
    marks()
