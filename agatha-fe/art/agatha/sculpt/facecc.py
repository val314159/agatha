import numpy as np
from export import normal
from scipy.sparse import csr_matrix, diags, identity, vstack


def refinequads(points, head, faceflag, w, uv, color, targets):
    # Subdivide the shared quad cage once, before splitting UV and neck materials.
    ids, Q = np.unique(head.ravel(), return_inverse=True)
    Q = Q.reshape(-1, 4)
    n = len(ids)
    m = len(Q)
    edges = np.stack([Q, np.roll(Q, -1, axis=1)], axis=2).reshape(-1, 2)
    E, e, count = np.unique(np.sort(edges, axis=-1), axis=0, return_inverse=True, return_counts=True)
    k = len(E)
    idx = np.arange(m)
    e = e.reshape(m, 4)
    I = identity(n, format="csr")
    F = csr_matrix((np.ones(m * 4) * 0.25, (np.repeat(idx, 4), Q.ravel())), shape=(m, n))
    H = csr_matrix((np.ones(k * 2) * 0.5, (np.arange(k).repeat(2), E.ravel())), shape=(k, n))
    A = csr_matrix((np.ones(4 * m), (e.ravel(), idx.repeat(4))), shape=(k, m))
    G = csr_matrix((np.ones(4 * m), (Q.ravel(), idx.repeat(4))), shape=(n, m))
    val = np.asarray(G.sum(1)).ravel()
    border = np.unique(E[count != 2])
    medge = H + diags(np.where(count == 2, 0.25, 0)) @ (A @ F - 2 * H)
    frac = 1 / np.maximum(val, 1)
    vv = I + diags(frac) @ (diags(frac) @ (G @ F + 4 * H.T @ H) - 3 * I)
    mod = np.ones(n)
    mod[border] = 0
    # Preserve the join at the neck exactly.
    S = vstack((I + diags(mod) @ (vv - I), medge, F), format="csr")

    def sub(a):
        return S @ a[ids]

    P = sub(points)
    W = sub(w)
    quads = np.stack(
        [Q, e + n, np.broadcast_to((idx + n + k)[:, None], Q.shape), np.roll(e, 1, axis=1) + n], axis=2
    ).reshape(-1, 4)
    N = normal(P, quads[:, [0, 1, 2, 0, 2, 3]].reshape(-1, 3))
    return (
        P,
        quads,
        np.repeat(faceflag, 4),
        W,
        sub(uv),
        sub(color),
        {k: sub(v) for k, v in targets.items()},
        N,
    )
