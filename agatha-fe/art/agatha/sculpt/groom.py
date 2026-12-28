from math import pi

import numpy as np
from export import mat, mesh, rgb
from rig import J, fixweights, here, names, tailcurve
from scipy.interpolate import CubicSpline

rng = np.random.default_rng(882)


def unitvec(v):
    return v / np.maximum(1e-10, np.linalg.norm(v, axis=-1, keepdims=True))


def grid(rows, cols):
    b = np.arange(rows * cols).reshape(rows, cols)[:-1, :-1].flatten()
    return np.stack((b, b + 1, b + 1 + cols, b + cols), axis=1)


def blend(y, n, k):
    a = fixweights(n)
    b = fixweights(k)
    return a * y[:, None] + b * (1 - y[:, None])


class Geo:
    def __init__(self):
        self.ps = []
        self.fs = []
        self.uv = []
        self.cs = []
        self.ws = []
        self.N = 0

    def patch(self, p, c, w, t=None):
        n, m, _ = p.shape
        a = p.reshape(-1, 3)
        self.ps.append(a)
        self.fs.append(grid(n, m) + self.N)
        self.N += n * m
        self.cs.append(np.broadcast_to(rgb(c), p.shape).reshape(-1, 3))
        self.ws.append(np.broadcast_to(fixweights(w), (len(a), J)))
        if t is not None:
            self.uv.append(t.reshape(-1, 2))

    def sphere(self, center, r, c, w, n=18, m=14):
        a = np.linspace(0, 2 * pi, n + 1)[None, :]
        b = np.linspace(-pi / 2 + 0.0001, pi / 2 - 0.0001, m + 1)[:, None]
        p = np.stack([np.cos(b) * np.sin(a), np.sin(b) + a * 0, np.cos(b) * np.cos(a)], axis=2)
        self.patch(p * r + center, c, w)

    def tube(
        self, pts, r, c, w, n=10, steps=30, stretch=1.0, ref=(0, 0, 1), hair=False, twist=0.0, phase=0.0
    ):
        pts = np.array(pts)
        t = np.linspace(0, 1, steps)
        cs = CubicSpline(np.linspace(0, 1, len(pts)), pts)
        path = cs(t)
        tangent = unitvec(cs(t, 1))
        right = unitvec(np.cross(tangent, ref))
        if hair:
            for i in range(1, len(t)):
                prev = right[i - 1]
                right[i] = unitvec(prev - np.dot(prev, tangent[i]) * tangent[i])
        up = np.cross(right, tangent)
        angle = np.linspace(0, 2 * pi, n + 1)[None, :, None]
        a = angle + twist * t[:, None, None] + phase
        if not np.isscalar(r):
            r = np.interp(t, np.linspace(0, 1, len(r)), r)
        r = np.broadcast_to(r, (steps,))[:, None, None]
        p = path[:, None] + r * (np.cos(a) * right[:, None] + np.sin(a) * up[:, None] * stretch)
        uv = None
        if hair:
            c = (
                rgb(c)[None, None, :]
                * (1.10 + 0.14 * np.sin(angle * 4) + 0.22 * np.cos(angle * 3.0))
                * (0.68 + 0.66 * np.sin(t[:, None, None] * 2.33))
            )
            uv = np.stack(
                [
                    np.broadcast_to(np.linspace(0, 1, n + 1)[None, :], (steps, n + 1)),
                    np.broadcast_to((0.02 + 0.96 * t)[:, None], (steps, n + 1)),
                ],
                -1,
            )
        if callable(w):
            w = w(p.reshape(-1, 3))
        self.patch(p, c, w, uv)

    def build(self, name, matid):
        mesh(
            name,
            np.vstack(self.ps),
            np.vstack(self.fs),
            np.vstack(self.ws),
            matid,
            uv=np.vstack(self.uv) if self.uv else None,
            colors=np.vstack(self.cs),
        )


def roots(P):
    a = np.clip((P[:, 1] - 4.88) / 1.35, 0, 1)
    w = blend(a * a * (3 - 2 * a), "head", "upperChest")
    b = np.clip((3.82 - P[:, 1]) / 1.8, 0, 1)
    return w * (1 - b[:, None]) + fixweights("chest") * b[:, None]


def hair():
    curls = Geo()
    cap = Geo()
    silks = Geo()
    a = np.linspace(-pi, pi, 60)[None, :]
    b = np.linspace(0.001, 1, 24)[:, None] * (1.73 - 0.728 * np.cos(a))
    scalp = np.stack(
        [0.814 * np.sin(b) * np.sin(a), 6.94 + 1.075 * np.cos(b), 0.425 + 0.99 * np.sin(b) * np.cos(a)],
        2,
    )
    cap.patch(scalp, "521e11", "head")
    cap.build("Hairline", mat("Chestnut roots", rough=0.68, emit=0.015))

    def lock(points, r, color, aspect=0.75, ref=(0, 0, 1), n=12, tw=0.7, tips=1):
        phases = rng.uniform(-0.7, 0.7)
        curls.tube(
            points,
            r,
            color,
            roots,
            n=n,
            steps=43,
            stretch=aspect,
            ref=ref,
            hair=True,
            twist=tw,
            phase=phases,
        )
        for k in range(tips):
            strand = np.array(points).copy()
            theta = rng.uniform(0.3, 2.8)
            rr = np.interp(np.linspace(0, 1, len(points)), np.linspace(0, 1, len(r)), r)
            tan = unitvec(np.gradient(strand, axis=0))
            side = unitvec(np.cross(tan, ref))
            norm = np.cross(side, tan)
            strand += (side * np.cos(theta) + norm * np.sin(theta) * aspect) * rr[:, None] * 1.04
            strand[-1] += [rng.uniform(-0.12, 0.12), -0.11, 0.026]
            silks.tube(
                strand,
                [0.002, 0.010, 0.006, 0.009, 0.0009],
                rng.choice(["b74b24", "a44123", "8f3519", "5c190d"]),
                roots,
                n=4,
                steps=40,
                ref=ref,
            )

    for x in np.linspace(-1, 1, 15):
        phi = x * 6
        end = rng.uniform(1.95, 3.21)
        back = np.array(
            [
                [0.04 + x * 0.23, 7.83, 0.89],
                [0.11 + x * 0.55, 7.93 - 0.24 * x * x, 0.37],
                [x * 0.80, 7.72 - 0.32 * x * x, -0.24 + 0.35 * x * x],
                [x * 0.91, 7.06, -0.56 + 0.63 * x * x],
                [x * 0.98 + 0.044 * np.sin(phi), 6.3, -0.64 + 0.49 * x * x],
                [x * 0.98 + 0.079 * np.sin(phi + 2), 5.64, -0.63 + 0.13 * x * x],
                [x * 1.18 + 0.108 * np.sin(phi + 4), 4.91, -0.93 + 0.14 * x * x],
                [x * 1.09 + 0.13 * np.cos(phi), 4.23, -1.09 + 0.19 * x * x],
                [x * 1.12 + 0.12 * np.cos(phi + 2.4), 3.59, -1.07 + 0.19 * x * x],
                [x * 1.06 - 0.093 * np.cos(phi), 3.02, -0.98 + 0.21 * x * x],
                [x * 1.07 + 0.14 * np.sin(phi + 1), end, -0.98 + 0.10 * x * x],
            ]
        )
        back[-2, 1] = max(end + 0.39, back[-2, 1])
        lock(
            back,
            [0.075, 0.20, 0.22, 0.216, 0.235, 0.255, 0.213, 0.175, 0.116, 0.012],
            rng.choice(["812e17", "893114", "72240e", "923518", "6e2412"]),
            0.92,
            ref=(0, 0, -1),
            tw=rng.uniform(0.1, 2),
            tips=1,
        )
    for s in [-1, 1]:
        for i in range(6):
            j = i / 5
            depth = 0.95 - j * 1.27
            fall = rng.uniform(3.02, 4.2)
            path = [
                [0.1 + s * 0.04, 7.85, depth * 0.57 + 0.52],
                [s * 0.45, 7.87 - 0.1 * j, depth + 0.15],
                [s * 0.74, 7.57, depth + 0.22],
                [s * 0.817, 7.03, depth + 0.18],
                [s * 0.789, 6.50, depth + 0.099],
                [s * 0.896, 6.05, depth + 0.105],
                [s * 1.13, 5.43, depth + (1 - j) * 0.35 - j * 0.21],
                [s * 1.22, 4.85, depth + (1 - j) * 0.40 - j * 0.47],
                [s * 1.12, 4.39, depth + (1 - j) * 0.44 - j * 0.52],
                [s * 0.97, fall, depth + (1 - j) * 0.73 - j * 0.57],
            ]
            if j < 0.78:
                path = path[:6] + [
                    [s * (0.97 + 0.095 * np.sin(j * 18)), 5.53, 0.24 - j * 0.8],
                    [s * 1.14, 4.99, -0.73],
                    [s * 1.28, 4.30, -0.92],
                    [s * 1.12, 3.63, -0.95],
                    [s * 1.32, fall - 0.81, -0.99],
                ]
            lock(
                path,
                [0.092, 0.206, 0.215, 0.226, 0.221, 0.215, 0.182, 0.174, 0.138, 0.006],
                rng.choice(["893015", "863717", "9c3618", "7e2a14"]),
                0.82,
                ref=(s, 0, 0.52),
                tw=s * 1.47,
                tips=2,
            )
    for s in [-1, 1]:
        for i in range(3 if s < 0 else 2):
            k = i * 0.108
            path = [
                [0.132, 7.56, 1.19 - k],
                [0.115 + 0.27 * s, 7.83 + k * 0.41, 1.27 - k * 0.34],
                [s * 0.437, 7.60 + 0.38 * k, 1.366 - k * 0.42],
                [s * (0.571 + k), 7.30, 1.25 - k * 0.53],
                [s * (0.701 + k), 6.98, 1.205 - k * 0.66],
                [s * (0.748 + k), 6.62, 1.139 - k * 0.74],
                [s * (0.649 + k), 6.23, 1.18 - k * 0.63],
                [s * (0.692 + k), 5.92, 1.225 - k * 0.6],
                [s * (0.797 + k), 5.51, 1.179 - k * 0.29],
                [s * (0.906 + k), 5.06, 1.097 - k * 0.26],
                [s * (0.904 + k), 4.62, 1.185 - k * 0.16],
                [s * (0.847 + k), 4.20, 1.404 - k * 0.13],
                [s * (0.998 + k), 3.75, 1.742 - k * 0.30],
                [s * (1.09 + k), 3.19, 1.76 - k * 0.27],
                [s * (0.823 + k), 2.57, 1.608 - k * 0.05],
            ]
            if s == 1:
                for z in range(2, 9):
                    path[z][0] += 0.02
                path = path[:8] + [
                    [1.01 + k, 5.65, 0.83 - k],
                    [1.19 + k, 5.37, 0.39 - k],
                    [1.26 + k, 5.2, -0.12 - k],
                    [1.36 + k, 4.95, -0.58 - k],
                    [1.31 + k, 4.25, -0.91],
                    [1.16 + k, 3.62, -0.97],
                ]
            else:
                path[-1][1] += 0.235 * i
                path[-2][1] += 0.145 * i
                path[-3][1] += 0.069 * i
            lock(
                path,
                [0.03, 0.127, 0.166, 0.173, 0.149, 0.121, 0.147, 0.176, 0.168, 0.136, 0.093, 0.009],
                ["a5411b", "963815", "b84b1c"][i],
                0.83,
                ref=(0.34 * s, 0, 1),
                n=18,
                tw=2.15 * s,
                tips=4,
            )
    for side in [-1, 1]:
        for j in range(8):
            r = rng.uniform(0, 0.15)
            path = np.array(
                [
                    [0.20, 7.68, 1.24],
                    [side * 0.41, 7.94 + r, 1.18 - r],
                    [side * 0.77, 7.6, 1.13 - r],
                    [side * (0.84 + r), 7.0, 0.96 - r],
                    [side * (1.05 + r), 6.61, 0.86 - r],
                    [side * (0.98 + r), 6.1, 0.9 - r],
                    [side * (1.12 + r), 5.53, 0.8 - r],
                ]
            )
            path[:, 2] -= 0.06 * j
            silks.tube(
                path,
                [0.001, 0.005, 0.005, 0.004, 0.001],
                rng.choice(["c46833", "883119", "6c2812"]),
                roots,
                n=4,
                steps=32,
            )
    curls.build(
        "Copper waves", mat("Auburn silk", "ffffff", here / "maps/fiber.png", rough=0.67, emit=0)
    )
    silks.build("Flyaways", mat("Individual strands", rough=0.77, emit=0))


def ears():
    ears = Geo()
    plumes = Geo()
    for q, side in [(1, "L"), (-1, "R")]:
        anchor = "Pinna_" + side
        theta = np.linspace(0, 2 * pi, 41)[None, :]
        h = np.linspace(0, 1, 22)[:, None]
        cx = 0.554 + 0.472 * h - 0.014 * np.sin(h * pi)
        radius = (0.458 * (1 - h) ** 0.80 + 0.009) * np.minimum(1, 0.57 + h * 2.4)
        xx = np.cos(theta) * radius
        yy = 7.386 + 1.12 * h + 0.17 * xx
        front = np.maximum(0, np.sin(theta))
        zz = 0.64 + 0.028 * h - 0.46 * xx + radius * (np.sin(theta) * 0.86 - 0.70 * front**4)
        points = np.stack([q * (cx + xx), yy, zz], -1)
        blend1 = np.clip((front - 0.43) / 0.48, 0, 1) * np.clip((0.942 - h) * 9, 0, 1)
        c = rgb("943715") * (1 - blend1[..., None]) + rgb("ffe2c2") * blend1[..., None]
        c *= 0.34 + 0.43 * h[..., None]
        if q == -1:
            points = points[:, ::-1]
            c = c[:, ::-1]
        ears.patch(points, c, anchor)
        for _ in range(88):
            a = rng.uniform(-0.77, 0.77)
            y = rng.uniform(0.30, 0.892)
            r = 0.458 * (1 - y) ** 0.80
            xx = a * r
            x = 0.554 + 0.472 * y + xx
            z = 0.62 + 0.028 * y - 0.46 * xx + 0.031 + 0.25 * r
            yy = 7.386 + 1.12 * y + 0.17 * xx
            shade = (
                rng.choice(["edb694", "ffdebb", "ea9870", "d78459"])
                if abs(a) < 0.63
                else rng.choice(["e99052", "c16135"])
            )
            plumes.tube(
                [
                    [q * x, yy, z],
                    [q * (x + 0.022), yy + 0.034, z + 0.027],
                    [q * (x + rng.uniform(0.026, 0.087)), yy + rng.uniform(0.05, 0.137), z + 0.029],
                ],
                [0.017, 0.010, 0.0008],
                shade,
                anchor,
                n=3,
                steps=4,
            )
    ears.build("Feline ears", mat("Copper velvet", rough=0.94, emit=0.045))
    plumes.build("Ear tufts", mat("Down", rough=1, emit=0))


def tail():
    t = Geo()

    def jointweights(p):
        from scipy.spatial import cKDTree

        curve = CubicSpline(np.arange(10), tailcurve)(np.linspace(0, 9, 501))
        u = cKDTree(curve).query(p)[1] * 9 / 500
        idx = np.floor(u).astype(int)
        w = np.zeros((len(u), J))
        w[np.arange(len(u)), names.index("Tail_00") + idx] = 1 - (u - idx)
        w[np.arange(len(u)), names.index("Tail_00") + np.minimum(9, idx + 1)] += u - idx
        return w

    t.tube(
        tailcurve,
        [0.118, 0.145, 0.178, 0.181, 0.20, 0.211, 0.22, 0.221, 0.173, 0.012],
        "a9461b",
        jointweights,
        n=22,
        steps=66,
        ref=(0, 0, 1),
        hair=True,
        twist=1.1,
    )
    t.build("Tail", mat("Fox red", "ffffff", here / "maps/fiber.png", rough=0.78, emit=0))


def faceacc():
    geo = Geo()
    geo.sphere([0, 6.18, 0.93], [0.379, 0.246, 0.259], "300c16", "head", 26, 22)
    geo.build("Oral cavity", mat("Inside mouth", rough=1, emit=0))
    gold = Geo()
    for s in (1, -1):
        a = np.linspace(0, 2 * pi, 18)
        gold.tube(
            np.stack(
                [s * (0.704 + 0.042 * np.cos(a)), 6.465 + 0.134 * np.sin(a), 0.641 + 0.096 * np.cos(a)],
                1,
            ),
            0.012,
            "efac58",
            "head",
            n=8,
            steps=26,
            ref=(1, 0, 0),
        )
    gold.build("Hoops", mat("Gold", rough=0.25, metal=0.48, emit=0.12))


def create():
    hair()
    ears()
    tail()
    faceacc()
    import details

    details.attach()
