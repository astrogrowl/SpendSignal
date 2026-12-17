#!/bin/bash
# Rebuild the dragon tool environment on a fresh machine (Linux, CPU only). Safe to re-run: each step
# is skipped when its result already exists. Needs pip/PyPI, download.pytorch.org and huggingface.co
# (public downloads, no account). About 6 GB of downloads the first time.
#   bash dragons/env/setup.sh
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
PY=${PYTHON:-python3.13}

# 1) Blender as a Python module (renders, mesh work, rig, export)
if [ ! -x /root/bvenv/bin/python ]; then
  $PY -m venv /root/bvenv
  /root/bvenv/bin/pip install -q bpy==5.3.1 numpy pillow scipy opencv-python-headless
fi
# bpy and pymeshlab want libOpenGL even headless
dpkg -s libopengl0 >/dev/null 2>&1 || (apt-get update -q && apt-get install -y -q libopengl0)

# 2) Tencent Hunyuan3D-2mv on CPU (shape generation)
if [ ! -x /root/hyvenv/bin/python ]; then
  $PY -m venv /root/hyvenv
  /root/hyvenv/bin/pip install -q torch --index-url https://download.pytorch.org/whl/cpu
  /root/hyvenv/bin/pip install -q "transformers<5" "diffusers<0.36" accelerate einops omegaconf safetensors \
      trimesh pymeshlab pygltflib scikit-image opencv-python-headless pillow scipy tqdm huggingface_hub
fi
if [ ! -d /root/hy3d/space/hy3dgen ]; then
  mkdir -p /root/hy3d/space
  /root/hyvenv/bin/python -c "
from huggingface_hub import snapshot_download
snapshot_download('tencent/Hunyuan3D-2mv', repo_type='space', allow_patterns=['hy3dgen/**'], local_dir='/root/hy3d/space', token=False)"
  # CPU fixes for the fast hierarchical decoder (see HANDOFF.md)
  (cd /root/hy3d/space && patch -p1 < "$HERE/flashvdm_cpu.patch")
fi
if [ ! -f /root/hy3d/w/hunyuan3d-dit-v2-mv-turbo/model.fp16.safetensors ]; then
  /root/hyvenv/bin/python -c "
from huggingface_hub import snapshot_download
snapshot_download('tencent/Hunyuan3D-2mv', allow_patterns=['hunyuan3d-dit-v2-mv-turbo/config.yaml', 'hunyuan3d-dit-v2-mv-turbo/model.fp16.safetensors'], local_dir='/root/hy3d/w', token=False)"
fi

# 3) Optional: client for the free Hugging Face GPU apps (needs the owner's own free HF token to have quota)
if [ ! -x /root/gvenv/bin/python ]; then
  $PY -m venv /root/gvenv
  /root/gvenv/bin/pip install -q gradio_client
fi

# 4) Image generation goes through the Codex CLI on the owner's ChatGPT login (the owner signs in with:
#    codex login --device-auth). Installed globally with npm if missing.
command -v codex >/dev/null 2>&1 || npm install -g @openai/codex

echo "setup OK"
/root/bvenv/bin/python -c "import bpy; print('bpy', bpy.app.version_string)"
/root/hyvenv/bin/python -c "import torch, transformers, diffusers; print('torch', torch.__version__, 'transformers', transformers.__version__, 'diffusers', diffusers.__version__)"
