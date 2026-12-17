#!/bin/bash
# AI mesh -> plates -> paint from the concept views -> studs -> GLB -> stage render
# usage: finish.sh IN.glb WORK_STEM [FACET=700] [TRIS=9000] [STUD_SPACING=0.034]
set -e
cd "$(dirname "$0")/.."
IN=$1; W=$2; FACET=${3:-700}; TRIS=${4:-9000}; SP=${5:-0.034}
PY=/root/bvenv/bin/python
SMOOTH=${SMOOTH:-8} PRE=${PRE:-40000} FACET=$FACET $PY tools/prep.py "$IN" "$W" "$TRIS" 2>&1 | grep -E "^tris|^facet|Error|Traceback"
rm -f "${W}_cams.json"
$PY tools/project.py "$W.npz" "$W" 2048 2>&1 | grep -E "^front |^side |^back |^threequarter |painted|Error|Traceback"
$PY tools/paint2.py "${W}_raw.png" "$W"
$PY tools/studs.py "$W.blend" "${W}_tex2.png" "${W}_studs.npz" "$SP" 0.016 600 2>&1 | grep -E "^studs|Error|Traceback"
$PY tools/assemble.py "$W.blend" "${W}_tex2.png" "${W}.glb" "${W}_glow.png" "${W}_studs.npz" 2>&1 | grep -E "^OK|studs mesh|Error|Traceback"
$PY tools/hero.py "${W}.glb" "${W}_hero.png" 32 14 ${RES:-1024} 2>&1 | grep -E "^OK|Error:|Traceback"
