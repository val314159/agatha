"""Export neutral geometry with the same coordinate system and indexing as the VRM."""

import json

import numpy as np
from export import VERSION, buf, g
from rig import origin, unit


def save(path, **data):
    path.write_text(
        json.dumps(
            {
                "version": VERSION,
                "units": "m",
                "up": "+Y",
                "forward": "+Z",
                "pose": "neutral",
                "indexBase": 0,
                **data,
            },
            allow_nan=False,
            separators=(",", ":"),
        )
        + "\n"
    )


def flat(arr):
    return arr.astype(np.float64).round(8).ravel().tolist()


def save_cage(folder, base, shaped, quads, is_face):
    ids, inds = np.unique(quads.ravel(), return_inverse=True)
    save(
        folder / "head-cage.json",
        basePositions=flat((base[ids] - origin) * unit),
        positions=flat((shaped[ids] - origin) * unit),
        quads=inds.ravel().tolist(),
        faceQuads=np.flatnonzero(is_face).tolist(),
        sourceVertexIndices=ids.tolist(),
    )


def values(i):
    # The builder emits one packed buffer view per neutral attribute.
    acc = g["accessors"][i]
    view = g["bufferViews"][acc["bufferView"]]
    dtype = {5126: "<f4", 5123: "<u2"}[acc["componentType"]]
    return np.frombuffer(
        buf, dtype=dtype, offset=view["byteOffset"], count=view["byteLength"] // np.dtype(dtype).itemsize
    )


def save_head(folder):
    names = {
        "Agatha face": "face",
        "Head and jaw": "headAndJaw",
        "Hazel eyes": "eyes",
        "Teeth": "teeth",
        "Eyelashes": "lashes",
        "Oral cavity": "mouth",
    }
    meshes = {}
    for m in g["meshes"]:
        if m["name"] not in names:
            continue
        p = m["primitives"][0]
        a = p["attributes"]
        mesh = dict(
            positions=flat(values(a["POSITION"])),
            normals=flat(values(a["NORMAL"])),
            triangles=values(p["indices"]).tolist(),
        )
        if "TEXCOORD_0" in a:
            mesh["uv"] = flat(values(a["TEXCOORD_0"]))
        meshes[names[m["name"]]] = mesh
    assert set(meshes) == set(names.values())
    save(folder / "head.json", source="preview.vrm", meshes=meshes)
