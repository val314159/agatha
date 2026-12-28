import numpy as np
from export import mat, mesh
from rig import J
from scipy.sparse import coo_matrix


def tank(P, F, W, N, visible):
    x, y, z = P.T
    X = abs(x)
    scoop = 4.14 + 1.03 * (X / 0.8) ** 3 + 0.90 * np.clip((0.6 - z) / 0.80, 0, 1)
    arm = 1.24 + 0.45 * np.clip((4.38 - y) / 0.77, 0, 1) ** 2
    field = np.maximum(y - scoop, np.minimum(1.3 * (X - arm), y - 3.61))
    field = np.maximum(field, y - 5.56)
    field[X > 2.1] = 1
    tris = F[visible][:, [0, 1, 2, 0, 2, 3]].reshape(-1, 3)
    tags = field[tris] > 0
    keep = tags.all(1)
    cloth = (~tags).all(1)
    areas = [tris[keep].tolist(), tris[cloth].tolist()]
    points = P.tolist()
    ws = W.tolist()
    ns = N.tolist()
    cut = {}
    seam = []
    for tri in tris[~(keep | cloth)]:
        rims = []
        for side in (0, 1):
            poly = []
            for i, j in zip(tri, np.roll(tri, -1)):
                if (field[i] > 0) == (side == 0):
                    poly.append(i)
                if (field[i] > 0) == (field[j] > 0):
                    continue
                key = tuple(sorted([i, j]))
                if key not in cut:
                    k = field[i] / (field[i] - field[j])
                    cut[key] = len(points)
                    for arr, L in [(P, points), (W, ws), (N, ns)]:
                        L.append((arr[i] + k * (arr[j] - arr[i])).tolist())
                poly.append(cut[key])
                if side == 0:
                    rims.append(cut[key])
            for j in range(1, len(poly) - 1):
                areas[side].append([poly[0], poly[j], poly[j + 1]])
        if len(rims) == 2:
            seam.append(rims)
    points = np.array(points)
    ws = np.array(ws)
    ns = np.array(ns)
    ns /= np.linalg.norm(ns, axis=1)[:, None]
    x, y, z = points.T
    X = abs(x)
    skinmat = mat("Almond skin", "ce896a", rough=0.80, emit=0.235)
    colors = np.ones_like(points)
    colors *= 1 - 0.39 * np.exp(-(((y[:, None] - 5.79) / 0.36) ** 2)) * (z[:, None] > 0.07)
    colors *= 1 - 0.14 * np.exp(-(((y[:, None] - 4.7) / 0.24) ** 2)) * (X[:, None] < 1.4)
    mesh("Agatha body", points, areas[0], ws, skinmat, colors=colors, normals=ns)
    tri = np.array(areas[1])
    i = tri.flatten()
    j = np.roll(tri, 1, axis=1).flatten()
    A = coo_matrix((np.ones(len(i)), (i, j)), shape=(len(points),) * 2).tocsr()
    count = np.maximum(A.sum(axis=1).A, 1)
    new = points.copy()
    mask = np.unique(i)
    for _ in range(4):
        new[mask] += ((A @ new / count - new) * 0.39)[mask]
    fade = np.clip((y - 0.67) / 0.28, 0, 1)
    new[:, 2] += (
        np.maximum(0.0, 1.53 - new[:, 2]) * 0.4 * np.exp(-(((y - 3.52) / 0.55) ** 2)) * np.clip(z, 0, 1)
    )
    new += ns * (fade * 0.043 - 0.018 * (1 - fade))[:, None]
    for idx in cut.values():
        new[idx] = points[idx] + ns[idx] * 0.007
    hem = mat("Piping", "363339", rough=0.86, emit=0.15)
    fill = mat("Black cotton", "24222a", rough=0.84, emit=0.21)
    knit = np.tile((0.88 + 0.11 * np.sin(42 * x))[:, None], (1, 3))
    mesh("Tank top", new, tri, ws, fill, colors=knit)
    ed = np.array(seam)
    dirs = new[ed[:, 1]] - new[ed[:, 0]]
    axis = np.cross(ns[ed[:, 0]], dirs)
    axis /= np.maximum(np.linalg.norm(axis, axis=1)[:, None], 1e-10)
    pts = []
    wt = []
    stack = []
    for k in range(6):
        rad = k * np.pi / 3
        pp = new[ed] + 0.021 * (np.cos(rad) * axis[:, None] + np.sin(rad) * ns[ed])
        pts.append(pp.reshape(-1, 3))
        wt.append(ws[ed].reshape(-1, J))
        s = np.arange(0, len(ed) * 2, 2)
        a = k * 2 * len(ed) + s
        c = ((k + 1) % 6) * 2 * len(ed) + s
        stack.append(np.c_[a, a + 1, c + 1, c])
    mesh("Bound edges", np.vstack(pts), np.vstack(stack), np.vstack(wt), hem)
