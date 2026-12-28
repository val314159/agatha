from pathlib import Path

import numpy as np
from export import mat, mesh, normal, write
from profile_eye import shape
from refineface import chinUV, refine
from rig import J, b, bindProxy, delta, fixweights, here, names, proxy, skin, v, weights
from scipy.interpolate import PchipInterpolator

faceref = here.parent / "references/studio-face.png"


def smooth(x):
    return np.clip(x, 0, 1) ** 2 * (3 - 2 * np.clip(x, 0, 1))


def basefaces(d):
    return d["faceVerts"].reshape(-1, 4)


def UV(d):
    return d["uvs"].reshape(-1, 2) * [1, -1] + [0, 1]


def UFace(d):
    return d["faceUVs"].reshape(-1, 4)


def action(name):
    return delta("expression/units/caucasian/" + name)


def both(base, ext):
    return sum(action(base + "-" + s + "-" + ext) for s in ["left", "right"])


jaw = action("mouth-open")
happy = action("mouth-corner-puller")
purse = action("mouth-pursing")
smirk = happy * (0.15 + 0.85 * smooth((v[:, 0] + 0.12) / 0.25))[:, None]
squint = both("eye", "slit")
eyebrow = both("eyebrows", "up")
morph = {
    "aa": 0.45 * jaw + 0.1 * action("mouth-elevation"),
    "ih": 0.14 * jaw + 0.43 * action("mouth-retraction") + 0.11 * happy,
    "ou": 0.085 * jaw + 0.68 * purse + 0.14 * action("mouth-protusion"),
    "ee": 0.19 * jaw + 0.46 * happy + 0.28 * action("mouth-retraction"),
    "oh": 0.40 * jaw + 0.58 * purse,
    "blinkLeft": action("eye-left-closure"),
    "blinkRight": action("eye-right-closure"),
    "happy": 0.93 * happy + 0.20 * squint + 0.23 * eyebrow + 0.06 * jaw,
    "angry": 1.35 * both("eyebrows", "down") + 0.38 * squint + 0.17 * action("mouth-depression"),
    "sad": 0.54 * action("mouth-depression") + 1.75 * both("eyebrows", "inner-up"),
    "relaxed": 0.26 * happy + 0.31 * squint,
    "surprised": 1.75 * eyebrow + 0.94 * both("eye", "opened-up") + 0.28 * jaw + 0.23 * purse,
    "skeptical": 0.85 * smirk
    + action("eyebrows-left-up") * 1.8
    + 0.82 * action("eyebrows-right-down")
    + 0.44 * action("eye-right-slit"),
    "wide": 0.25 * action("mouth-retraction"),
    "laugh": 0.85 * happy + 0.46 * jaw + 0.94 * squint + 0.44 * eyebrow,
}


def on_proxy(p, tags):
    r = p["refs"].reshape(-1, 3)
    w = p["weights"].reshape(-1, 3, 1)
    return {k: (morph[k][r] * w).sum(1) for k in tags}


def body(output):
    x, y, z = v.T
    X = abs(x)
    face = v.copy()
    brow = np.exp(-(((X - 0.325) / 0.24) ** 4) - ((y - 6.845) / 0.19) ** 4) * smooth((z - 0.86) / 0.3)
    face[:, 1] += (X - 0.25) * 0.087 * brow - 0.004 * brow * smooth((y - 6.84) / 0.038)
    face[:, 0] += (X - 0.29) * 0.135 * brow * np.sign(x)
    face[:, 0] *= 1 - 0.070 * np.exp(-(((y - 6.04) / 0.29) ** 2)) * smooth((X - 0.1) / 0.33) * smooth(
        (z - 0.28) / 0.32
    )
    face[:, 2] -= (
        0.032 * np.exp(-(((y - 6.58) / 0.23) ** 2) - (x / 0.137) ** 2) * smooth((z - 1.32) / 0.16)
    )
    face[:, 1] += (
        0.027
        * np.exp(-(((y - 6.22) / 0.11) ** 2) - ((X - 0.226) / 0.133) ** 2)
        * smooth((z - 1.05) / 0.19)
    )
    face[:, 1] -= (
        0.013
        * np.exp(-(((y - 6.25) / 0.07) ** 2) - ((X - 0.123) / 0.118) ** 4)
        * smooth((z - 1.10) / 0.14)
        * (jaw[:, 1] > -0.09)
    )
    face[:, 1] -= (
        0.036 * np.exp(-(((y - 6.55) / 0.19) ** 2) - (x / 0.198) ** 2) * smooth((z - 1.21) / 0.23)
    )
    xf, yf, zf = face.T
    my = PchipInterpolator(
        [5.80, 5.87, 6.14, 6.24, 6.33, 6.435, 6.537, 6.82, 6.888, 7.05, 7.55, 7.98],
        [1310, 1289, 1132, 1059, 1019, 942, 873, 642, 596, 480, 136, 22],
    )
    u = 564 + xf * 661
    t = my(np.clip(yf, 5.80, 7.98))
    eye = (
        smooth((0.245 - abs(X - 0.30)) / 0.085)
        * smooth((0.126 - abs(y - 6.84)) / 0.052)
        * smooth((z - 0.94) / 0.12)
    )
    top = np.interp(
        X,
        [0, 0.151, 0.183, 0.21, 0.246, 0.287, 0.32, 0.36, 0.384, 0.414, 0.5],
        [6.828, 6.83, 6.852, 6.867, 6.881, 6.888, 6.887, 6.882, 6.874, 6.848, 6.85],
    )
    bot = np.interp(
        X,
        [0, 0.15, 0.18, 0.21, 0.245, 0.285, 0.32, 0.36, 0.384, 0.414, 0.5],
        [6.824, 6.822, 6.807, 6.8, 6.795, 6.795, 6.798, 6.807, 6.815, 6.84, 6.84],
    )
    screenX = np.interp(
        X, [0, 0.149, 0.209, 0.284, 0.36, 0.413, 0.50], [0, 101, 145, 193, 248, 285, 330]
    )
    topY = np.interp(
        X,
        [0, 0.15, 0.18, 0.21, 0.245, 0.285, 0.32, 0.36, 0.384, 0.414, 0.5],
        [660, 640, 595, 582, 573, 566, 562, 559, 556, 552, 556],
    )
    botY = np.interp(
        X,
        [0, 0.15, 0.18, 0.21, 0.245, 0.285, 0.32, 0.36, 0.384, 0.414, 0.5],
        [660, 658, 650, 651, 653, 654, 654, 650, 641, 625, 624],
    )
    # Sample clear skin above the painted fringe. The lashes move with the lid.
    ey = np.where(y > 0.5 * (top + bot), topY - (y - top) * 205, botY - (y - bot) * 610)
    u = u * (1 - eye) + (563 + screenX * np.sign(x)) * eye
    t = t * (1 - eye) + ey * eye
    brow_height = 10 * np.exp(-(((X - 0.19) / 0.12) ** 2)) - 7 * smooth((X - 0.28) / 0.12)
    t += brow_height * smooth((y - 6.93) / 0.06) * smooth((7.2 - y) / 0.1) * smooth((z - 1.0) / 0.15)
    u += 7 * smooth((0.34 - X) / 0.095) * smooth((0.16 - abs(y - 6.24)) / 0.07)
    u, t = chinUV(face, u, t)
    u -= 2 * np.sign(x) * smooth((abs(x) - 0.132) / 0.070) * np.exp(-(((y - 6.23) / 0.132) ** 4))
    uv = np.c_[u / 1122, t / 1402]
    original = face.copy()
    face = shape(refine(original))

    def transformed(ds):
        out = ds.copy()
        hot = np.abs(ds).sum(1) > 0
        if hot.any():
            # Preserve blink and mouth closure under non-uniform contour changes.
            out[hot] = shape(refine(original[hot] + ds[hot])) - face[hot]
        return out

    m2 = {key: transformed(a) for key, a in morph.items()}

    F = basefaces(b)
    facepart = (b["regions"][F] == 0).any(1) & (z[F].mean(1) > 0.857) & (y[F].mean(1) > 5.84)
    oral = (y > 6.143) & (y < 6.37) & (X < 0.236) & (z < 1.353 - 2.2 * x * x) & (z > 0.775)
    col = np.ones(v.shape)
    col[oral] = [0.18, 0.061, 0.055]
    # Darken the lid rims from the inside of the socket.
    edge = smooth((0.17 - abs(X - 0.29)) / 0.038) * smooth((z - 1.055) / 0.13)
    lid = np.exp(-(((y - top) / 0.014) ** 2)) * 0.75 + np.exp(-(((y - bot) / 0.012) ** 2)) * 0.22
    col *= np.maximum(0.15, 1 - edge * lid)[:, None]
    col *= 1 - 0.14 * np.exp(-(((y[:, None] - 5.83) / 0.066) ** 2))
    P = skin(face, weights)
    N = normal(skin(original, weights), F[:, [0, 1, 2, 0, 2, 3]].reshape(-1, 3))
    from facecc import refinequads

    otherhead = ((b["regions"][F] == 0).any(1) | (y[F].mean(1) > 5.39)) & (~facepart)
    inc = facepart | otherhead
    from geometry import save_cage

    save_cage(output, skin(original, weights), P, F[inc], facepart[inc])
    P2, Q, mask2, W2, uv2, col2, t2, N2 = refinequads(P, F[inc], facepart[inc], weights, uv, col, m2)
    from features_fine import refine_contours

    old = P2
    P2 = refine_contours(old)
    for key, displacement in t2.items():
        idx = displacement.any(1)
        t2[key][idx] = refine_contours(old[idx] + displacement[idx]) - P2[idx]
    N2 = normal(P2, Q[:, [0, 1, 2, 0, 2, 3]].reshape(-1, 3))
    X2, Y2, Z2 = P2.T
    # Place the portrait's crease above the mobile upper lid. Sample on the
    # subdivided surface to keep the arc smooth at the corners.
    arch = 6.933 - 3.42 * (abs(X2) - 0.304) ** 2
    dist = abs(Y2 - arch)
    fold = smooth((0.138 - abs(abs(X2) - 0.301)) / 0.036) * smooth((Z2 - 1.12) / 0.07)
    crease_y = np.interp(
        abs(uv2[:, 0] * 1122 - 563),
        [100, 120, 140, 160, 185, 212, 242, 260, 278, 310],
        [627, 607, 592, 581, 574, 573, 573, 574, 575, 587],
    )
    crease = fold * np.exp(-((dist / 0.015) ** 2))
    uv2[:, 1] += crease * (crease_y / 1402 - uv2[:, 1])
    col2 *= (1 - 0.74 * crease)[:, None]
    # Occlusion inside the nostril cavity.
    shade = np.exp(
        -(((abs(X2) - 0.087) / 0.039) ** 4) - ((Y2 - 6.449) / 0.035) ** 4 - ((Z2 - 1.451) / 0.053) ** 4
    )
    col2 *= 1 - 0.94 * shade[:, None]
    mesh(
        "Agatha face",
        P2,
        Q[mask2],
        W2,
        mat("Freckles", "ffffff", faceref, rough=0.81, emit=0.30),
        uv2,
        colors=col2,
        targets=t2,
        normals=N2,
    )
    cloth, h, d = proxy("outfit_female_casualsuit01", v)
    cf = basefaces(d)
    cu = UFace(d)
    uvs = UV(d)
    cw = bindProxy(d)
    jeans = (cf >= 1311).all(1)
    cloth[:, 0] *= 1.009
    cloth[:, 2] += 0.021 * np.sign(cloth[:, 2] - 0.25)
    mesh(
        "Jeans",
        skin(cloth, cw),
        cf[jeans],
        cw,
        mat("Washed black denim", "565259", "outfit_female_casualsuit01_dye.jpg", rough=0.89, emit=0.12),
        uvs,
        cu[jeans],
    )
    p, h, s = proxy("shoes_shoes03", v)
    w = bindProxy(s)
    boots = p[basefaces(s), 1].max(1) < -6.91
    mesh(
        "Leather boots",
        skin(p, w),
        basefaces(s)[boots],
        w,
        mat("Leather", "ffffff", "outfit_shoes03.jpg", rough=0.55, emit=0.17),
        UV(s),
        UFace(s)[boots],
    )
    hide = (y < 0.715) & (b["regions"] != 6)
    otherhead = ((b["regions"][F] == 0).any(1) | (y[F].mean(1) > 5.39)) & (~facepart)
    neckcolor = 1 - 0.39 * np.exp(-(((P2[:, 1] - 5.79) / 0.36) ** 2)) * (P2[:, 2] > 0.07)
    neckcolor *= 1 - 0.19 * smooth((P2[:, 2] - 0.61) / 0.235) * smooth(
        (P2[:, 1] - 5.78) / 0.24
    ) * smooth((np.abs(P2[:, 0]) - 0.26) / 0.19)
    mesh(
        "Head and jaw",
        P2,
        Q[~mask2],
        W2,
        mat("Skin shadow", "ce896a", rough=0.80, emit=0.235),
        colors=np.tile(neckcolor[:, None], (1, 3)),
        targets={k: a for k, a in t2.items() if np.any(a[Q[~mask2]])},
        normals=N2,
    )
    from outfit import tank

    tank(P, F, weights, N, ~(hide[F].all(1) | facepart | otherhead))
    return face, m2


def features(face_cage, shifts):
    p, h, d = proxy("eyes_high-poly", v)
    x, y, z = p.T
    w = np.zeros((len(p), J))
    w[x > 0, names.index("leftEye")] = 1
    w[x <= 0, names.index("rightEye")] = 1
    f = basefaces(d)
    f = f[(f[:, 0] % 532) < 256]
    p[:, 1] += np.sign(x) * (x - 0.29 * np.sign(x)) * 0.088
    p[:, 0] += (x - 0.29 * np.sign(x)) * 0.135
    p[:, 2] -= 0.047 + 0.012 * smooth((abs(x) - 0.35) / 0.066)
    eye = np.c_[0.5 + (x - 0.297 * np.sign(x)) * 0.178 / 0.058, 0.5 - (y - 6.86) * 0.178 / 0.058]
    # Compress the reflection inside the pupil. Keep it on the rotating eye.
    glint = eye - [0.526, 0.484]
    eye += glint * [0.59, 0.93] * np.exp(-((glint / 0.063) ** 2).sum(1))[:, None]
    # Extend the lighter sclera on either side without widening the iris.
    eye[:, 0] -= np.sign(eye[:, 0] - 0.5) * 0.48 * np.maximum(abs(eye[:, 0] - 0.5) - 0.20, 0)
    eye = np.clip(eye, 0.006, 0.994)
    rim = smooth((abs(abs(x) - 0.286) - 0.062) / 0.083)
    shade = (1.0 - 0.78 * smooth((y - 6.843) / 0.052)) * (1 - 0.83 * rim)
    shade *= 1 - 0.59 * np.exp(-(((abs(x) - 0.297) / 0.054) ** 4) - ((y - 6.86) / 0.056) ** 4)
    mesh(
        "Hazel eyes",
        p,
        f,
        w,
        mat("Hazel", "fff9f5", here / "maps/hazel.png", rough=0.83, emit=0.30),
        eye,
        colors=np.tile(shade[:, None], (1, 3)),
    )
    p, h, d = proxy("teeth_teeth_base", v)
    tgs = on_proxy(d, ["aa", "oh", "ou", "ee", "ih", "surprised", "laugh", "happy"])
    low = tgs["aa"][:, 1] < -0.048
    p[~low, 1] -= 0.058
    p[low, 1] -= 0.047
    p[:, 2] += 0.020
    for name, ds in tgs.items():
        ds[:] = np.where(
            low[:, None],
            np.array([0, -0.292, -0.122])
            * {
                "aa": 0.45,
                "ee": 0.19,
                "oh": 0.4,
                "ou": 0.085,
                "ih": 0.14,
                "surprised": 0.28,
                "laugh": 0.46,
                "happy": 0.06,
            }[name],
            0,
        )
    p[:, 1] -= 0.064
    p[:, 2] -= 0.014
    p[:, 1] += 0.005
    mesh(
        "Teeth",
        p,
        basefaces(d),
        np.where(low[:, None], fixweights("jaw"), fixweights("head")),
        mat("Enamel", "efded9", "teeth_teeth_base.png", rough=0.47, emit=0.03),
        UV(d),
        UFace(d),
        targets=tgs,
    )
    from lashgen import attach

    attach(face_cage, shifts)


if __name__ == "__main__":
    import argparse

    import groom
    from geometry import save_head

    parser = argparse.ArgumentParser(description="Build the Agatha v3 preview and neutral head geometry")
    parser.add_argument("--out", type=Path, default=here.parents[2] / "html/models/agatha-v3.1")
    output = parser.parse_args().out
    output.mkdir(parents=True, exist_ok=True)
    features(*body(output))
    groom.create()
    write(output / "preview.vrm")
    save_head(output)
