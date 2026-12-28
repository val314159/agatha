# Agatha face study

Voice chat (`/a/`) and the standalone viewer (`/`) load **v3.0** from
[`/models/agatha-redhead.vrm`](../../html/models/agatha-redhead.vrm).
For the **v3.1 eye preview**, open `/a/?vrm=v3.1` or select **Agatha · v3.1 preview** in the viewer. Return to `/a/` for v3.0.

![Studio concept, v3.0 and v3.1 with aligned eye details](renders/v3.1-comparison.png)

The v3.1 sculpt rounds the upper lids, lifts the lower lids near the tear ducts and tapers the lashes at the outer corners. The catchlights sit higher on the iris. Both models use the same camera and lighting here. The lid texture still stretches a little during a full blink.

[Front](renders/v3.1-front.png) · [Eyes](renders/v3.1-eyes.png) · [Three-quarter](renders/v3.1-three-quarter.png) · [Blink](renders/v3.1-blink.png)

### Earlier profile study

The default is identical to the archived v3.0 preview. The labels below reflect the defaults when the study was made.

![Concept, v2 and v3.0 with eye detail and side profiles](renders/v3-comparison.png)

The front views align at the eyes. The teal line traces the [turnaround](references/turnaround.png) over each side view. A plain material and hidden hair expose the profile for inspection. The concept has a slight smile, so the lip contours will differ from the neutral model.

### Artwork and renders

- [Hero portrait](references/hero.png) · [Studio face](references/studio-face.png) · [Expressions](references/expressions.png) · [Turnaround](references/turnaround.png) · [All ten reference PNGs](references/)
- [Front](renders/v3-front.png) · [Eyes](renders/v3-eyes.png) · [Three-quarter](renders/v3-three-quarter.png) · [Profile](renders/v3-profile.png) · [Smirk](renders/v3-smirk.png) · [Upper body](renders/v3-upper-body.png)
- [Original lighting test](renders/v1-lighting.png) · [v2 comparison](renders/v2-comparison.png)

The [study index](studies/views.tsv) lists 197 additional views and crops with their pixel dimensions. The archives hold full-resolution WebP files at quality 94, grouped by [v1](studies/v1.zip), [v2](studies/v2.zip), [v3](studies/v3.zip), [lighting and framing](studies/lighting-and-framing.zip) and [details](studies/details.zip). Identical artwork is stored once. This directory stays outside the web build.

### Geometry

The v3.1 preview only loads the [VRM](../../html/models/agatha-v3.1/preview.vrm). Two optional inspection files live beside it under `/models/agatha-v3.1/`. Both use the neutral pose in meters with +Y up, +Z forward and zero-based indices. Arrays are flat. The [v3.0 files](../../html/models/agatha-v3/) and [v3.0 builder](https://github.com/val314159/agatha/tree/f29abd017b50477b7f25882337fb011047cb083f/agatha-fe/art/agatha/sculpt) remain available for comparison.

- [head.json](../../html/models/agatha-v3.1/head.json) contains `meshes.face`, `headAndJaw`, `eyes`, `lashes`, `teeth` and `mouth`. Each mesh has its own XYZ `positions`, XYZ `normals`, index triples in `triangles` and optional `uv` pairs. The face alone has 11,346 vertices and 22,464 triangles. The VRM contains the hair, textures, skeleton and expressions.
- [head-cage.json](../../html/models/agatha-v3.1/head-cage.json) holds the 4,350 control points and 4,324 quads before subdivision. Compare `basePositions` with `positions` to see the effect of the face and profile passes. Each group of four indices in `quads` defines one quad. `faceQuads` lists the quad numbers for the face. `sourceVertexIndices` maps each point to the base mesh.

For the face alone, run this in the browser console on the same origin.

```js
const head = await fetch('/models/agatha-v3.1/head.json').then(r => r.json())
const { positions, normals, triangles, uv } = head.meshes.face
```

### How to change the sculpt

[Face proportions](sculpt/refineface.py) and [profile and eye adjustments](sculpt/profile_eye.py) move vertices with smooth local falloffs and interpolated curves. [Subdivision](sculpt/facecc.py) applies one Catmull–Clark pass to the shared head and face, holding the neck boundary fixed. [Fine contours](sculpt/features_fine.py) refine the nose and lips. The builder recomputes normals and expression displacements and attaches [lashes](sculpt/lashgen.py) to the lids. The face uses the studio portrait as a texture.

These operations run at build time. Edit the scripts and rebuild to change the avatar. The JSON files are snapshots of the geometry.

From `agatha-fe/art/agatha/sculpt` in a Python 3.12 virtual environment, fetch the MakeHuman assets from the CC0 `ara3d-data` package and run the builder.

```sh
python3 -m pip install numpy==2.3.5 scipy==1.17.0
data=$(mktemp -d)
npm install --prefix "$data" --ignore-scripts --no-save ara3d-data@1.4.0
export AGATHA_ASSETS="$data/node_modules/ara3d-data/assets"
python3 build.py
```

By default this writes the preview and both JSON files to `agatha-fe/html/models/agatha-v3.1/`. Use `python3 build.py --out /tmp/agatha-study` to try a change separately.
