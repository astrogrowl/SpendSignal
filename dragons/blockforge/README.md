# BlockForge: concept image → rigged Roblox model

The workflow:

1. **Concept.** ChatGPT image generation (through the Codex CLI) makes the hero image, style-locked to a reference picture.
2. **Turnaround.** The same tool draws side, front and top views of that concept (`fire/ref/`).
3. **Build.** A Python spec drives Blender to build the model from real parts (`kit/blockkit.py`):
   - bevelled plates and chevron belly plates;
   - raised cube studs, with occlusion checks so none sit inside another part;
   - blade spikes;
   - glowing Greek-key inlays;
   - faceted wing membranes, with stud grids on both faces.
4. **Check.**
   - Orthographic overlays against the turnaround (`kit/compare.py`).
   - A six-angle turntable.
   - The hero render placed next to the concept.
   - An independent reviewer pass that sees only the images.
5. **Rig.** A 31-bone armature (`kit/rigkit.py`).
   - Every part follows exactly one bone, so nothing stretches or tears.
   - Four clips: Idle, Walk, Roar (plays once) and Fly.
6. **Export.**
   - Game files: GLB and FBX with three meshes (Body, Wings, Glow), sharing one 16×16 px palette texture.
   - Design file: `.blend` with the full-material model, rig, clips and the render stage.

## How it compares with Tripo (by construction; no Tripo output has been compared side by side yet)

| | Tripo-style image-to-3D | BlockForge |
|---|---|---|
| Studs, plates, inlays | painted into a texture or melted into one blobby mesh | separate real geometry, crisp facets |
| Topology | one fused, auto-retopologised mesh | clean bevelled blocks, about 20k triangles, split under Roblox's per-mesh limit |
| Texture | 1–2K baked texture, often with baked lighting | one tiny flat palette; glow on its own mesh (set it to Neon in Roblox) |
| Rig | auto-rig on a fused mesh, which smears at joints | rigid one-bone skin, so joints cannot smear |
| Editing | re-generate and hope | change a number, rebuild in about 15 s, same result every time |
| Back and sides | hallucinated | built on purpose, symmetric |

The cost: each new creature needs a written spec. The kit is reusable, and the fire dragon's spec is the template.

## Fire dragon numbers

- Body 14,288, Wings 3,920 and Glow 1,648 triangles: 19,856 in total, so the whole rig is under 20k.
- 31 bones; the root is `HumanoidRootPart`; one bone per vertex.
- About 16 studs long, 19 studs across the wings, and 11 studs tall (1 unit = 1 stud).

## Run it

```bash
python3 -m venv /root/bvenv && /root/bvenv/bin/pip install bpy==5.3.1 pillow numpy
# headless Blender rendering needs: apt-get install -y libegl1 libegl-mesa0 libgl1-mesa-dri libxi6 libxxf86vm1 libxkbcommon0 libsm6
cd fire
/root/bvenv/bin/python build.py none turn     # model only + out/turn.png (six angles)
/root/bvenv/bin/python build.py all preview   # hero + orthographic side/front renders
python3 ../kit/compare.py ref/side.png out/side_raw.png out/cmp_side.png
/root/bvenv/bin/python rig.py                 # rig, clips, exports, posed hero, clip sheet, FireDragon.blend
```

`rig.py` must run last, because it writes the final `FireDragon.blend`.

## Roblox import (not yet tested in Studio)

1. Avatar or Home tab → **Import 3D** → `FireDragon.fbx` or `FireDragon.glb`, imported as a rig. It arrives as a Model with Bones and three MeshParts.
2. Select `FireDragon_Glow` and set **Material = Neon**.
3. Animations: in the Animation Editor, choose Import → From FBX Animation, using `FireDragon.fbx`. The file holds Idle, Walk, Roar and Fly.
