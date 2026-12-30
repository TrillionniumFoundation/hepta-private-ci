"""Offline, read-only reproduction and optional upstream native round-trip."""
from pathlib import Path
import subprocess,sys,json,hashlib,os
ROOT=Path(__file__).resolve().parent


def main():
    checks={}
    env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',OPENBLAS_NUM_THREADS='1',
             MKL_NUM_THREADS='1',OMP_NUM_THREADS='1',CUDA_VISIBLE_DEVICES='')
    inputs=json.loads((ROOT/'transfer_protocol.json').read_bytes())
    for name,h in {**inputs['original_sha'],**inputs['data']}.items():
        if not (ROOT/name).is_file() or hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=h:
            raise ValueError('source or local data changed: '+name)
    jobs=[('protocol','transfer','--freeze'),('weights','transfer','--fit'),
          ('bounds','bounds',None),('score','transfer','--score'),
          ('repair','repair',None),('assembly','native_check',None)]
    if '--native' in sys.argv:jobs.append(('native','native_check','--native'))
    for tag,program,flag in jobs:
        args=[sys.executable,'-I','-B','phase_'+program+'.py']
        raw=subprocess.check_output(args+([flag] if flag else []),cwd=ROOT,env=env,timeout=240)
        if raw!=(ROOT/('transfer_'+tag+'.json')).read_bytes():
            raise ValueError('receipt mismatch: '+tag+' (check CPU and NumPy)')
        checks[tag]=hashlib.sha256(raw).hexdigest()
    return checks


if __name__=='__main__':print(json.dumps(main(),sort_keys=True,indent=1))
