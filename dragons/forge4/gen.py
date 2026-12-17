"""Image-to-3D on free Hugging Face GPU apps (no account needed; HF_TOKEN env is used if present).

usage: /root/gvenv/bin/python gen.py JOB IMAGE OUTDIR [SEED]
JOB:
  hy21     Tencent Hunyuan3D-2.1, shape + PBR texture  (tencent/Hunyuan3D-2.1 /generation_all)
  hy21s    Tencent Hunyuan3D-2.1, shape only
  trellis2 Microsoft TRELLIS.2, shape + texture          (microsoft/TRELLIS.2 /generate_glb)
  hy2mv    Tencent Hunyuan3D-2mv, shape from views: IMAGE is a folder with front.png back.png side.png [side_mirror.png]
Writes OUTDIR/<JOB>_<SEED>.glb (+ _shape.glb for hy21) and prints OK ... or the error.
"""
import sys, os, shutil, time
from gradio_client import Client, handle_file

job, img, out = sys.argv[1], os.path.abspath(sys.argv[2]), sys.argv[3]
seed = int(sys.argv[4]) if len(sys.argv) > 4 else 1234
os.makedirs(out, exist_ok=True)
tok = os.environ.get('HF_TOKEN') or None


def client(sp):
    for i in range(4):
        try:
            return Client(sp, verbose=False, token=tok)
        except Exception as e:
            print('connect retry', repr(e)[:160], flush=True); time.sleep(15)
    raise SystemExit('no connect ' + sp)


def path(x):
    if isinstance(x, (list, tuple)): x = x[0]
    if isinstance(x, dict): x = x.get('path') or x.get('value')
    return x


t0 = time.time(); outs = []
if job in ('hy21', 'hy21s'):
    c = client('tencent/Hunyuan3D-2.1')
    args = (handle_file(img), None, None, None, None, 30, 5.0, seed, 384, True, 8000, False)
    if job == 'hy21':
        r = c.predict(*args, api_name='/generation_all')
        outs = [(path(r[1]), ''), (path(r[0]), '_shape')]
    else:
        r = c.predict(*args, api_name='/shape_generation'); outs = [(path(r[0]), '')]
elif job == 'trellis2':
    c = client('microsoft/TRELLIS.2')
    try: c.predict(api_name='/start_session')
    except Exception as e: print('start_session', repr(e)[:100])
    pre = c.predict(handle_file(img), api_name='/preprocess_image')
    src = c.predict(handle_file(path(pre)), seed, '1024', 7.5, 0.7, 12, 5.0, 7.5, 0.5, 12, 3.0, 1.0, 0.0, 12, 3.0,
                    200000, 2048, api_name='/generate_glb')
    outs = [(path(src), '')]
elif job == 'hy2mv':
    v = lambda n: handle_file(os.path.join(img, n))
    c = client('tencent/Hunyuan3D-2mv')
    r = c.predict(None, None, v('front.png'), v('back.png'), v('side.png'), v('side_mirror.png'), 30, 5.0, seed, 384,
                  True, 8000, False, api_name='/shape_generation')
    outs = [(path(r[0]), '')]
else:
    raise SystemExit('unknown job ' + job)
for src, suf in outs:
    if not src: continue
    dst = os.path.join(out, f'{job}_{seed}{suf}' + os.path.splitext(src)[1])
    shutil.copy(src, dst)
    print('OK', job, dst, os.path.getsize(dst), f'{time.time() - t0:.0f}s', flush=True)
