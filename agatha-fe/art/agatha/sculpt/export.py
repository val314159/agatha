import json
import struct
from pathlib import Path

import numpy as np
from rig import J, assets, bones, fixweights, human, names, origin, parent, unit

VERSION = "3.1-preview"

g = dict(
    asset=dict(version="2.0", generator="Agatha | Redhead 3.1 preview"),
    nodes=[],
    meshes=[],
    materials=[],
    images=[],
    textures=[],
    accessors=[],
    bufferViews=[],
    scene=0,
    scenes=[dict(nodes=[0])],
    extensionsUsed=["VRMC_vrm"],
)
buf = bytearray()


def put(k, v):
    i = len(g[k])
    g[k].append(v)
    return i


def view(a, target=None):
    while len(buf) % 4:
        buf.append(0)
    d = dict(buffer=0, byteOffset=len(buf), byteLength=len(a))
    if target:
        d["target"] = target
    buf.extend(a)
    return put("bufferViews", d)


def acc(a, tp="f", bounds=False, shape=None):
    a = np.ascontiguousarray(a, dtype=tp)
    desc = dict(
        componentType={"f": 5126, "H": 5123, "B": 5121, "I": 5125}[tp],
        count=len(a),
        type=shape or ("SCALAR" if a.ndim == 1 else "VEC" + str(a.shape[1])),
    )
    if bounds:
        desc.update(min=a.min(0).tolist(), max=a.max(0).tolist())
    if shape == "VEC3" and bounds and (a != 0).any(1).mean() < 0.56:
        idx = np.where((a != 0).any(1))[0]
        if not len(idx):
            idx = np.array([0])
        desc.update(
            sparse=dict(
                count=len(idx),
                indices=dict(bufferView=view(idx.astype("H").tobytes()), componentType=5123),
                values=dict(bufferView=view(a[idx].tobytes())),
            )
        )
    else:
        desc.update(
            bufferView=view(a.tobytes(), None if shape == "MAT4" else (34963 if a.ndim == 1 else 34962))
        )
    return put("accessors", desc)


textures = {}


def texture(fn):
    if fn not in textures:
        f = Path(fn)
        if not f.exists():
            f = assets / "textures" / f
        src = put(
            "images",
            dict(
                name=f.stem,
                bufferView=view(f.read_bytes()),
                mimeType="image/png" if f.suffix.lower() == ".png" else "image/jpeg",
            ),
        )
        textures[fn] = put("textures", dict(source=src))
    return dict(index=textures[fn])


def rgb(s):
    if not isinstance(s, str):
        return np.array(s, dtype=float)
    return (np.array(list(bytes.fromhex(s.lstrip("#")))) / 255) ** 2.2


def mat(name, color="ffffff", tex=None, rough=0.65, metal=0, emit=0.07, cut=False):
    c = rgb(color)
    p = dict(baseColorFactor=[*np.minimum(1, c), 1.0], roughnessFactor=rough, metallicFactor=metal)
    obj = dict(
        name=name,
        doubleSided=True,
        pbrMetallicRoughness=p,
        emissiveFactor=np.minimum(1, c * emit).tolist(),
    )
    if tex:
        p["baseColorTexture"] = texture(tex)
        if emit:
            obj.update(emissiveTexture=texture(tex))
    if cut:
        obj.update(alphaMode="MASK", alphaCutoff=0.42)
    return put("materials", obj)


for i, n in enumerate(names):
    basepoint = bones[parent[i]] if parent[i] >= 0 else origin
    node = dict(name=n, translation=((bones[i] - basepoint) * unit).tolist())
    if parent[i] >= 0:
        g["nodes"][parent[i]].setdefault("children", []).append(i)
    put("nodes", node)
inv = np.tile(np.eye(4), (J, 1, 1))
inv[:, 3, :3] = -(bones - origin) * unit
g["skins"] = [
    dict(
        joints=list(range(J)),
        inverseBindMatrices=acc(inv.reshape(J, 16), shape="MAT4"),
        skeleton=0,
        name="Agatha",
    )
]


def normal(p, tri):
    a, b, c = p[tri].transpose(1, 0, 2)
    t = np.cross(b - a, c - a)
    ns = np.zeros_like(p)
    for col in tri.T:
        np.add.at(ns, col, t)
    ns[np.linalg.norm(ns, axis=1) < 1e-10] = [0, 0, 1]
    return ns / np.linalg.norm(ns, axis=1)[:, None]


expressions = {}


def mesh(name, P, faces, W, material, uv=None, uvface=None, colors=None, targets=None, normals=None):
    p = np.array(P, dtype=float)
    w = fixweights(W)
    if len(w) == 1:
        w = np.broadcast_to(w, (len(p), J))
    f = np.asarray(faces, dtype=int)
    if f.shape[1] == 4:
        idx = [0, 1, 2, 0, 2, 3]
        f = f[:, idx].reshape(-1, 3)
        if uvface is not None:
            uvface = uvface[:, idx].reshape(-1, 3)
    if normals is None:
        normals = normal(p, f)
    if uvface is not None:
        (vi, ti), tri = np.unique(np.stack([f.flatten(), uvface.flatten()]), axis=1, return_inverse=True)
        uv = uv[ti]
    else:
        vi, tri = np.unique(f.flatten(), return_inverse=True)
        if uv is not None:
            uv = uv[vi]
    assert len(vi) < 65536 and np.isfinite(p[vi]).all()
    w = np.maximum(w[vi], 0)
    joints = np.argsort(-w, axis=1)[:, :4]
    w = np.take_along_axis(w, joints, axis=1)
    w[w < 0.0001] = 0
    joints[w == 0] = 0
    assert w.sum(1).min() > 0
    att = dict(
        POSITION=acc((p[vi] - origin) * unit, bounds=True),
        NORMAL=acc(normals[vi]),
        JOINTS_0=acc(joints, "B"),
        WEIGHTS_0=acc(w / w.sum(1)[:, None]),
    )
    if uv is not None:
        att["TEXCOORD_0"] = acc(uv)
    if colors is not None:
        att["COLOR_0"] = acc(np.clip(np.array(colors)[vi], 0, 1))
    prim = dict(attributes=att, indices=acc(tri.flatten(), "H"), material=material)
    me = dict(name=name, primitives=[prim])
    mi = put("meshes", me)
    node = put("nodes", dict(name=name, mesh=mi, skin=0))
    g["scenes"][0]["nodes"].append(node)
    if targets:
        me["extras"] = dict(targetNames=list(targets))
        me["weights"] = [0.0] * len(targets)
        prim["targets"] = []
        for i, (tag, dist) in enumerate(targets.items()):
            prim["targets"].append(dict(POSITION=acc(dist[vi] * unit, bounds=True, shape="VEC3")))
            expressions.setdefault(tag, []).append(dict(node=node, index=i, weight=1.0))


def write(path):
    preset = {"neutral": {}}
    custom = {}
    for tag, binds in expressions.items():
        d = dict(morphTargetBinds=binds)
        if tag in [
            "happy",
            "angry",
            "sad",
            "relaxed",
            "surprised",
            "aa",
            "ih",
            "ou",
            "ee",
            "oh",
            "blinkLeft",
            "blinkRight",
        ]:
            preset[tag] = d
        else:
            custom[tag] = d
    preset["blink"] = dict(morphTargetBinds=expressions["blinkLeft"] + expressions["blinkRight"])
    vrm = dict(
        specVersion="1.0",
        meta=dict(
            name="Agatha Redhead",
            version=VERSION,
            authors=["Val"],
            references=["MakeHuman CC0 body and motion targets via ara3d-data 1.4.0"],
            licenseUrl="https://vrm.dev/licenses/1.0/",
            avatarPermission="onlyAuthor",
            commercialUsage="personalProfit",
            allowRedistribution=False,
            modification="allowModification",
        ),
        humanoid=dict(humanBones=human),
        expressions=dict(preset=preset, custom=custom),
        lookAt=dict(
            type="bone",
            offsetFromHeadBone=[0, 0.029, 0.073],
            rangeMapHorizontalInner=dict(inputMaxValue=90, outputScale=9),
            rangeMapHorizontalOuter=dict(inputMaxValue=90, outputScale=11),
            rangeMapVerticalUp=dict(inputMaxValue=90, outputScale=7),
            rangeMapVerticalDown=dict(inputMaxValue=90, outputScale=9),
        ),
    )
    g["extensions"] = dict(VRMC_vrm=vrm)
    while len(buf) % 4:
        buf.append(0)
    g["buffers"] = [dict(byteLength=len(buf))]
    j = json.dumps(g, separators=(",", ":"), allow_nan=False).encode()
    j += b" " * (-len(j) % 4)
    path.write_bytes(
        struct.pack("<4sIII4s", b"glTF", 2, 28 + len(buf) + len(j), len(j), b"JSON")
        + j
        + struct.pack("<I4s", len(buf), b"BIN\x00")
        + buf
    )
    print(
        path.stat().st_size,
        len(g["meshes"]),
        sum(g["accessors"][a["primitives"][0]["indices"]]["count"] // 3 for a in g["meshes"]),
    )
