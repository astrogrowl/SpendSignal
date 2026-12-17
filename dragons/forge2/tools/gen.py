"""Run one image-to-3D job on a Hugging Face Space and copy the GLB out.
usage: gen.py JOB OUTDIR   (JOB names below)"""
import sys, os, shutil, time, json
from gradio_client import Client, handle_file
V = os.path.join(os.path.dirname(__file__), '..', 'fire', 'views')
v = lambda n: os.path.abspath(os.path.join(V, n))
job, out = sys.argv[1], sys.argv[2]
seed = int(sys.argv[3]) if len(sys.argv) > 3 else 1234
os.makedirs(out, exist_ok=True)
tok = os.environ.get('HF_TOKEN') or None

def client(sp):
    for i in range(6):
        try:
            return Client(sp, verbose=False, token=tok)
        except Exception as e:
            print('connect retry', repr(e)[:120], flush=True); time.sleep(20)
    raise SystemExit('no connect')

t0 = time.time()
if job.startswith('hy2mv'):
    swap = job.endswith('swap')
    L, R = ('side_mirror.png', 'side.png') if swap else ('side.png', 'side_mirror.png')
    c = client('tencent/Hunyuan3D-2mv')
    r = c.predict(None, None, handle_file(v('front.png')), handle_file(v('back.png')),
                  handle_file(v(L)), handle_file(v(R)), 30, 5.0, seed, 384, True, 8000, False,
                  api_name='/shape_generation')
    src = r[0]; print(r[2])
elif job == 'hy21':
    c = client('tencent/Hunyuan3D-2.1')
    r = c.predict(handle_file(v('threequarter.png')), None, None, None, None, 30, 5.0, seed, 384, True, 8000, False,
                  api_name='/shape_generation')
    src = r[0]; print(r[2])
elif job.startswith('trellis2'):
    img = 'front.png' if job.endswith('front') else 'threequarter.png'
    c = client('microsoft/TRELLIS.2')
    try: c.predict(api_name='/start_session')
    except Exception as e: print('start_session', repr(e)[:100])
    pre = c.predict(handle_file(v(img)), api_name='/preprocess_image')
    src = c.predict(handle_file(pre if isinstance(pre, str) else pre['path']), seed, '1024',
                    7.5, 0.7, 12, 5.0, 7.5, 0.5, 12, 3.0, 1.0, 0.0, 12, 3.0, 200000, 2048,
                    api_name='/generate_glb')
elif job == 'triposg':
    c = client('VAST-AI/TripoSG')
    src = c.predict(handle_file(v('threequarter.png')), seed, 50, 7.0, False, 200000, api_name='/image_to_3d')
else:
    raise SystemExit('unknown job')
if isinstance(src, dict): src = src.get('path') or src.get('value')
dst = os.path.join(out, f'{job}_{seed}' + os.path.splitext(src)[1])
shutil.copy(src, dst)
print('OK', job, dst, os.path.getsize(dst), f'{time.time()-t0:.0f}s', flush=True)
