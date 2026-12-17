# Roblox dragons: handoff

Read this first, then `dragons/forge4/` (the current best method). Everything here is on branch
`claude/laughing-goodall-ymt5ib`.

## Where things stand

- **Goal (the owner's words):** a workflow that beats Tripo and Meshy ("better than Meshy and Tripo
  together"). Target: chunky low-poly Roblox dragons that read instantly as the concept art, rigged,
  animated, under Roblox's 20k triangles, and openable in the owner's Blender.
- **Three dragons wanted:** fire first (`dragon_1_inferno.png`), then ice (`dragon_2_frost.png`) and
  obsidian/shadow (`dragon_4_shadow.png`).
- **Fire dragon, current best:** `forge4/fire/out/`, which has `FireDragon.glb` (Roblox),
  `FireDragon.fbx`, `FireDragon.blend` and renders.
  - **Independent blind review: 6/10**, "reads as the concept at a glance, ship it over the old
    method" (the old method scored 3/10).
  - Still not the owner's bar.

## The owner's rules (do not break these)

1. **Never use the `roblox-model-maker` / `picture-to-roblox-model` skill.** The owner rejected it
   hard ("pure dogshit", "don't even try again").
2. **Never spend the owner's credits.**
   - Meshy: the account has 1,565 credits. This session signed in, spent nothing, then signed out and
     deleted the stored login.
   - Do not sign in to Meshy, Tripo or any other paid service, or submit anything to one, unless the
     owner asks for it again in so many words.
3. **Free and local is the default.** The owner doesn't want to manage accounts or tokens ("do it
   yourself", "make sure I can't get hacked").
   - Never ask for a secret in chat. Use the secure credential form only if the owner agrees.
4. **Get an independent check before showing anything.**
   - Have a fresh agent compare renders with the concept and with a raw AI baseline, blind (A/B
     unlabelled).
   - Show the owner only after that, and report the score honestly.
5. **Talk plainly and keep the owner posted.**
   - The owner is not technical, writes casually, and gets frustrated by long silences and by results
     that "don't follow anything".
   - Give short status lines during long jobs.
6. **Git:**
   - Commit and push only to `claude/laughing-goodall-ymt5ib`. No pull request unless asked.
   - A stop hook requires untracked files to be committed and pushed.
   - Keep model names out of commits and files.

## History: what was tried, and what the owner thought

| Dir | Method | Result |
|---|---|---|
| `blockforge/` | dragon built by hand in code from blocks (kit: `blockforge/kit/blockkit.py`, `rigkit.py`) | "Dude cmonnn what is thissss" |
| `forge2/` | AI mesh (Tencent Hunyuan3D, local CPU) from turnaround views, then plates, projected paint, studs and rig | lumpy, melted; "you can't even tell what this shit is" |
| `forge3/` | AI mesh used only as a measuring guide; 10 agents each built one body part from clean blocks (`forge3/parts/*.py`, driver `forge3/forge.py`) | stopped by the owner mid-run ("not following depth, not analyzing the image"). The side view matched well; the guide was poor and the views contradicted each other |
| `forge4/` | **clean, consistent smooth views** (made with ChatGPT image gen), then local Hunyuan3D-2mv on 4 seeds, auto-scored, then the Roblox finish | **6/10, best so far** (details below) |

**Why forge2 and forge3 failed (lessons):**
- The concept views contradicted each other: the wings faced the camera in every view.
- Image-to-3D copied the little studs as lumps.

**What fixed it in forge4:**
- One clean three-quarter image of the exact dragon, posed so it makes sense in 3D: wings spread
  sideways, tail straight back.
- From that, a turnaround (front, side, back) in a **smooth clay style with no studs and no glyphs**,
  same pose and same scale. The AI then makes clean geometry, and studs and glyphs are added back
  afterwards.

The silhouette match went from 0.56 to 0.73.

## Forge4 pipeline: exact commands (fire dragon)

First, on a fresh machine: `bash dragons/env/setup.sh` (see Environment below).

**1. Clean inputs.** These use ChatGPT image gen through the Codex CLI on the owner's ChatGPT login.
The owner signs in with `codex login --device-auth`. The exact prompts are in `forge4/prompts/`.
- `meshy/fire/input/clean_3q.png`: the detailed three-quarter view, made from the original concept
  with `prompts/clean_3q.txt`.
- `forge4/fire/views/{front,side,back}.png`: the smooth turnaround, made from `clean_3q` with
  `prompts/smooth_views.txt`.
- `forge4/fire/views/threequarter.png`: a copy of `clean_3q`. It's used for the glyphs and for
  scoring.
- Command form:
  `codex exec --skip-git-repo-check -s workspace-write -C <dir> -i <ref.png> -- "<prompt>" < /dev/null`

**2. Generate shapes** (CPU, about 3.5 minutes per seed on 4 cores; Tencent's model runs locally, so
nothing is uploaded):
```
cd dragons/forge4
VIEWS=fire/views /root/hyvenv/bin/python hy_mv.py fire/gen 5 384 5 1234 7 42 2025
```

**3. Score and pick.** Pick the highest mean IoU. Ignore the `threequarter` score: that camera isn't
fitted.
```
VIEWS=fire/views /root/bvenv/bin/python tools/look.py fire/gen/hymv_s1234_st5_g5_oc384.glb out.png
```
Fire results: s1234 = **0.732** (front 0.78, side 0.79, back 0.82); s2025 = 0.711; s7 = 0.706;
s42 = 0.698.

**4. Roblox finish.** This chains `prep.py`, `project.py`, `paint2.py`, `glyphs.py`, `studs.py`,
`assemble.py` and `hero.py`.
```
SMOOTH=2 ./finish.sh fire/gen/hymv_s1234_st5_g5_oc384.glb fire/work/s1234f 500 9000 0.08
```
- Arguments: input, work stem, VSA facet regions, body triangles, stud spacing.
- Settings that can be changed through environment variables:

  | Variable | What it controls |
  |---|---|
  | `SMOOTH`, `PRE` | prep: smoothing passes and pre-decimation |
  | `STUD_NZ` | 0.3: studs only on faces whose normal points up at least this much |
  | `STUD_AREA_Q` | 0.55: studs only on faces in the top 45% by area, which keeps them off spikes |
  | `STUD_SINK` | 0.6: how far studs sink into the surface |
  | `GLOW` | 1.3: emission strength |
  | `HERO_DIST` | 1.8: hero camera distance |
  | `HERO_EXP` | -0.6: hero exposure |
  | `PAINT_VIEWS` | front,side,side_r,back: the views used for painting |

- What each step does:
  - `project.py`: paints texels from the best view. `side_r` is the mirrored side, for the right
    flank.
  - `paint2.py`: snaps colours to flat materials.
  - `glyphs.py`:
    - projects the glowing yellow lines that sit on red plates (not the membrane studs) from the
      detailed three-quarter view;
    - mirrors them to the other flank;
    - smooths their edges;
    - bakes three-shade toy lighting (lighter tops, darker undersides) into the flat colours.
  - `studs.py`: sparse tapered cube studs. Red on red; pale orange on the orange membranes and belly.

**5. Rig, animate, export:**
```
/root/bvenv/bin/python tools/rig2.py fire/work/s1234f.glb fire/out FireDragon
/root/bvenv/bin/python tools/clipview.py fire/out/FireDragon.blend fire/out/FireDragon_clips.png
```
- Skeleton: 31 bones with `HumanoidRootPart` as the root.
- Skin: region-aware, at most 2 bones per vertex. The wing region was widened so the lower membrane
  follows the wing.
- Clips: Idle, Walk, Roar, Fly.
- Exports: GLB, FBX and .blend.
- Fire result: body 8,605 triangles plus 630 stud triangles, 0 unweighted vertices.

**6. Renders:**
```
/root/bvenv/bin/python tools/hero.py fire/work/s1234f.glb fire/out/FireDragon_<name>.png AZ EL 1024
```
Angles used: front (0, 8), side (90, 8), back (215, 18), hero (32, 14). `FireDragon_4views.png`
puts them together.

**7. Independent review.**
- Use a general-purpose agent and have it Read:
  - the concept (`clean_3q` and the smooth views);
  - the renders: `4views`, `hero` and `clips`;
  - the baseline `forge3/baseline/ai_raw_hero.png` (the raw AI output with projected paint, a stand-in
    for what Tripo or Meshy give).
- Label them A and B. Ask for a 1–10 score, which one to ship, the top problems with concrete fixes,
  and anything broken.

## The reviewer's remaining problems with the fire dragon (worst first)

1. **No bevelled armour plates.** The torso, neck and limbs are faceted blobs; the concept is stacked
   chamfered blocks with seams. This is the main gap.
2. **Studs.** Too few and random, and some read as dirt. The concept has a loose regular grid in a
   slightly lighter shade of the host colour, about 4×5 per wing panel.
3. **Head frill and horns look shredded.** The concept has a clean fan of 5–6 graduated spikes and
   horns of 4–5 smooth segments curving back. The face is muddy: eyes blend into glyphs, there's no
   brow plate, and the feet are mushy with tiny claws.
4. **Animations are weak.**
   - Roar doesn't open the jaw.
   - The Fly flap is small and the legs turn to shards.
   - Walk frame 4: the front leg looks broken.
   - There's a gap across the lower belly in Fly.
5. **Wing-tip claws show red inside.** That's a paint or normal problem.

## Next steps (recommended order)

1. **Block-plates pass (forge3 + forge4).** This fixes problems 1 and 3. The block builder in
   `forge3/` failed because its guide was bad; the forge4 mesh is a good guide.
   - Point `forge3/guide_build.py` (line 14) and `forge3/guide.py` (line 19) at `forge4/fire/views`
     instead of `forge2/fire/views`.
   - Run `/root/bvenv/bin/python forge3/guide_build.py forge4/fire/gen/hymv_s1234_st5_g5_oc384.glb`.
     It writes `forge3/guide/`. Check the landmarks: the wings are now spread sideways, not swept back.
   - Rebuild the parts in `forge3/parts/*.py` against it.
     - The parts are built with the BlockForge kit; see the `forge.py` docstring.
     - Check with:
       `forge.py --parts NAME --overlay out/NAME_ov.png --turn out/NAME_turn.png`
     - The existing parts (torso, head, neck, belly, legs, tail, horns and crest, back spikes, wings)
       are a starting point, but the wings must be redone for the new pose.
   - Alternative: keep the forge4 body and replace only the parts the reviewer hated (head frill,
     horns, claws, shoulder and thigh plates) with kit blocks.
   - Re-run the independent review and compare with 6/10.
2. **Animation fixes** in `forge4/tools/rig2.py`:
   - jaw open in Roar;
   - bigger Fly flap with the legs tucked rigidly;
   - check the Walk front leg.
   - Use `clipview.py` to look.
3. **Package as a Claude skill** in `.claude/skills/roblox-creature-forge/`:
   - a `SKILL.md` with when to use it, the steps above, the owner's rules, and the review gate;
   - the scripts from `forge4/` (and `forge3` if the block pass lands).
   - The owner asked how to do this; it was agreed to do it once the method is at its best. The
     `skill-creator` skill can help.
4. **Ice and obsidian dragons** with the same pipeline:
   - new `clean_3q` and smooth views;
   - new palettes in `paint2.py` (the MATS hue rules are fire-specific) and in the `SH` table in
     `glyphs.py`, and stud colours in `studs.py` (HOST).

## Environment

- **Machine:** CPU only, 4 cores, no GPU. It has AMX/bf16, so Tencent's model runs at a usable speed
  in bf16.
- **What a fresh container loses** (all outside the repo):
  - the venvs: `/root/bvenv` (Blender 5.3.1 as a Python module), `/root/hyvenv` (torch CPU,
    `transformers<5`, `diffusers<0.36`), `/root/gvenv` (gradio_client);
  - Tencent's code (`/root/hy3d/space`, from the `tencent/Hunyuan3D-2mv` Space);
  - the weights (`/root/hy3d/w/hunyuan3d-dit-v2-mv-turbo`, about 4.9 GB, from the model repo of the
    same name).
- **`bash dragons/env/setup.sh` rebuilds all of it.**
  - It is safe to re-run.
  - Exact versions are in `dragons/env/freeze_*.txt`.
  - It was checked here by re-running it with everything present. It has not been run on an empty
    machine.
- **`dragons/env/flashvdm_cpu.patch`:** three fixes to Tencent's fast hierarchical decoder so it works
  on CPU.
  - `tuple()` slicing.
  - Float32 refined points: the integer cell-size truncation was collapsing every refined point into
    one corner.
  - A float NaN threshold.
  - Decoding then takes about 100 seconds instead of 22 minutes, with an identical mesh.
- **Free online GPU apps:** Hunyuan 2.1 and TRELLIS.2 on Hugging Face ZeroGPU (`forge4/gen.py`).
  - This container used up the no-login allowance, and the apps then refused.
  - They work with the owner's own free HF token, but the owner chose not to make an account.
  - Don't try to get around the limit (no proxies, no faking a different machine).
  - Tencent's Hunyuan 2.1 shape weights (7.4 GB) were downloaded to `/root/hy3d/w21` but are unused.
    The 2.1 code (`hy3dshape`) is not set up.
- **Logins:** none are left on this machine.
  - Meshy: signed out, credential file deleted.
  - Codex (ChatGPT): signed out at the end of this session. The next session needs the owner to run
    `codex login --device-auth` again for image generation.
