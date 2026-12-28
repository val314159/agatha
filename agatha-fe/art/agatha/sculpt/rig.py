import gzip
import json
import os
import struct
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation

here = Path(__file__).resolve().parent
assets = Path(os.environ.get("AGATHA_ASSETS", here / "node_modules/ara3d-data/assets"))


def pack(n):
    d = gzip.decompress((assets / (n + ".pack")).read_bytes())
    z = struct.unpack("<I", d[4:8])[0]
    j = json.loads(d[8 : 8 + z])
    a = {
        x["name"]: np.frombuffer(
            d,
            {
                "Uint32Array": "<u4",
                "Uint16Array": "<u2",
                "Float32Array": "<f4",
                "Int16Array": "<i2",
                "Uint8Array": "u1",
                "Int8Array": "i1",
            }[x["type"]],
            offset=8 + z + x["offset"],
            count=x["length"],
        )
        for x in j["arrays"]
    }
    return j["meta"], a


m, b = pack("base")
t, tg = pack("targets")


def delta(n):
    o, l, k = t["targets"][n]
    s = slice(o, o + l)
    d = np.zeros((19158, 3))
    d[np.cumsum(tg["idx"][s])] = (
        np.stack(
            [(tg[i + "hi"][s].astype(np.uint16) * 256 + tg[i + "lo"][s]).view("i2") for i in "xyz"],
            axis=1,
        ).cumsum(0)
        * k
    )
    return d


v = b["positions"].reshape(-1, 3).astype(float) + delta("macrodetails/caucasian-female-young")
for mu, w in [("average", 0.79), ("max", 0.21)]:
    v += w * delta("macrodetails/universal-female-young-" + mu + "muscle-averageweight")
    v += (
        0.58
        * w
        * delta("macrodetails/proportions/female-young-" + mu + "muscle-averageweight-idealproportions")
    )


def proxy(name, v):
    meta, p = pack("proxies/" + name)
    r = p["refs"].reshape(-1, 3)
    w = p["weights"].reshape(-1, 3)
    scale = [abs(v[i, a] - v[j, a]) / c for a, (i, j, c) in enumerate(meta.get("scale", []))] or [1] * 3
    return (v[r] * w[:, :, None]).sum(1) + p["offsets"].reshape(-1, 3) * scale, meta, p


names = []
bind = []
parent = []
human = {}
aliases = {}


def add(name, up, pos, alias=(), bone=True):
    i = len(names)
    names.append(name)
    bind.append(np.array(pos))
    parent.append(names.index(up) if up else -1)
    if bone:
        human[name] = {"node": i}
    for a in alias:
        aliases[a] = i
    return i


def joint(name):
    return v[m["joints"][name + "____head"]].mean(axis=0)


def cent(name):
    return joint(name) * [0, 1, 1]


add("hips", None, cent("spine05"), ["root", "pelvis.L", "pelvis.R", "spine05"])
add("spine", "hips", cent("spine04"), ["spine04", "spine03"])
add("chest", "spine", cent("spine02"), ["spine02", "breast.L", "breast.R"])
add("upperChest", "chest", cent("spine01"), ["spine01"])
add("neck", "upperChest", cent("neck01"), ["neck01", "neck02", "neck03"])
add("head", "neck", cent("head"), ["head"])
add("jaw", "head", cent("jaw"), ["jaw"])
for side, s in [("left", ".L"), ("right", ".R")]:

    def limb(suffix, up, mh, *others):
        return add(side + suffix, up, joint(mh + s), [a + s for a in (mh, *others)])

    limb("Eye", "head", "eye")
    limb("Shoulder", "upperChest", "clavicle", "shoulder01")
    limb("UpperArm", side + "Shoulder", "upperarm01", "upperarm02")
    limb("LowerArm", side + "UpperArm", "lowerarm01", "lowerarm02")
    limb("Hand", side + "LowerArm", "wrist", "metacarpal1", "metacarpal2", "metacarpal3", "metacarpal4")
    for k, finger in enumerate(["Thumb", "Index", "Middle", "Ring", "Little"]):
        par = side + "Hand"
        for j, seg in enumerate(
            ["Metacarpal", "Proximal", "Distal"] if k == 0 else ["Proximal", "Intermediate", "Distal"]
        ):
            limb(finger + seg, par, "finger%d-%d" % (k + 1, j + 1))
            par = side + finger + seg
    limb("UpperLeg", "hips", "upperleg01", "upperleg02")
    limb("LowerLeg", side + "UpperLeg", "lowerleg01", "lowerleg02")
    limb("Foot", side + "LowerLeg", "foot")
    limb(
        "Toes",
        side + "Foot",
        "toe2-1",
        *[a["name"][:-2] for a in m["bones"] if a["name"].startswith("toe") and a["name"].endswith(s)],
    )
for sign, side in [(1, "L"), (-1, "R")]:
    add("Pinna_" + side, "head", [sign * 0.64, 7.62, 0.48], bone=False)
tailcurve = np.array(
    [
        [0, 0.75, -0.75],
        [0.13, 0.17, -1.55],
        [0.33, -0.68, -1.93],
        [0.75, -1.55, -2.1],
        [1.32, -2.35, -2.2],
        [2.04, -3.05, -2.24],
        [2.77, -3.39, -2.22],
        [3.36, -3.28, -2.12],
        [3.66, -2.85, -1.96],
        [3.59, -2.39, -1.84],
    ]
)
for i, p in enumerate(tailcurve):
    add("Tail_%02d" % i, "hips" if i == 0 else names[-1], p, bone=False)
bind = np.array(bind)
J = len(names)
weights = np.zeros((len(v), J))
ind = np.array([aliases.get(i["name"], names.index("head")) for i in m["bones"]])
np.add.at(weights, (np.repeat(np.arange(len(v)), np.diff(b["wOff"])), ind[b["wBone"]]), b["wVal"])
lowjaw = (
    np.clip(-delta("expression/units/caucasian/mouth-open")[:, 1] / 0.26, 0, 1)
    * weights[:, names.index("head")]
)
weights[:, names.index("head")] -= lowjaw
weights[:, names.index("jaw")] += lowjaw
weights[weights.sum(1) == 0, 0] = 1
weights /= weights.sum(1)[:, None]
R = np.tile(np.eye(3), (J, 1, 1))
offset = np.zeros_like(bind)


def align(f, t):
    f = f / np.linalg.norm(f)
    t = t / np.linalg.norm(t)
    c = np.cross(f, t)
    return Rotation.from_rotvec(
        c / max(1e-8, np.linalg.norm(c)) * np.arccos(np.clip(f @ t, -1, 1))
    ).as_matrix()


def pos(n):
    return bind[names.index(n)]


for s, q in [("left", 1), ("right", -1)]:
    ua, la, wr, mi, ri = [
        pos(s + n) for n in ["UpperArm", "LowerArm", "Hand", "MiddleProximal", "RingProximal"]
    ]
    rot = align(la - ua, [q, 0, 0])
    fore = align(rot @ (wr - la), [q, 0, 0]) @ rot
    palm = align(fore @ (mi - wr), [q, 0, 0]) @ fore
    palm = align([0, *(palm @ (ri - mi))[1:]], [0, 0, -1]) @ palm
    hip, knee, foot = [pos(s + n) for n in ["UpperLeg", "LowerLeg", "Foot"]]
    upper = align(knee - hip, [0, -1, 0.045])
    lower = align(foot - knee, [0, -1, -0.045])
    for i, n in enumerate(names):
        if not n.startswith(s):
            continue
        suffix = n[len(s) :]
        mat = {
            "UpperArm": rot,
            "LowerArm": fore,
            "Hand": palm,
            "UpperLeg": upper,
            "LowerLeg": lower,
        }.get(suffix)
        if mat is not None:
            R[i] = mat
        elif suffix not in ["Shoulder", "Eye", "Foot", "Toes"]:
            R[i] = palm
for i, p in enumerate(parent):
    if p != -1:
        offset[i] = R[p] @ bind[i] + offset[p] - R[i] @ bind[i]
bones = (R @ bind[:, :, None])[:, :, 0] + offset


def fixweights(w):
    if isinstance(w, str):
        out = np.zeros((1, J))
        out[:, names.index(w)] = 1
        return out
    return w


def skin(v, w):
    a = np.zeros_like(v, dtype=float)
    for i in np.where(w.any(axis=0))[0]:
        mask = w[:, i] > 0
        a[mask] += ((v[mask] @ R[i].T) + offset[i]) * w[mask, i, None]
    return a


def bindProxy(d):
    w = (weights[d["refs"].reshape(-1, 3)] * d["weights"].reshape(-1, 3, 1)).sum(1)
    w = np.maximum(w, 0)
    return w / w.sum(1)[:, None]


origin = np.array([0, -8.515, 0.18])
unit = 0.103
