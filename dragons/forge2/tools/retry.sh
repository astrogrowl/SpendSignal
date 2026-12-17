#!/bin/bash
# retry the multi-view and TRELLIS.2 jobs every 10 min until each succeeds (max ~2h)
cd "$(dirname "$0")/.."
for i in $(seq 1 12); do
  for j in hy2mv trellis2; do
    ls fire/gen/${j}_*.glb >/dev/null 2>&1 && continue
    timeout 600 /root/gvenv/bin/python tools/gen.py $j fire/gen > fire/gen/$j.log 2>&1
    echo "try $i $j exit=$? $(tail -c 200 fire/gen/$j.log | tr '\n' ' ')" >> fire/gen/retry.log
  done
  ls fire/gen/hy2mv_*.glb fire/gen/trellis2_*.glb >/dev/null 2>&1 && break
  sleep 600
done
