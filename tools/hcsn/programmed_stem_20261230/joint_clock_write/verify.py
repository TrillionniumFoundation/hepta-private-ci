"""Run three isolated Python processes. Optionally retain artifacts only under .local."""
from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile

D = Path(__file__).resolve().parent


def verify(work,dest):
    result = {}
    for name in ('feedback','physical','activate'):
        script = D/(name+'.py')
        env = dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1')
        data = subprocess.check_output([sys.executable,'-IB',str(script),str(work),str(dest)],env=env)
        result[name] = json.loads(data)
    print(json.dumps(result,sort_keys=True,indent=1))


if __name__=='__main__':
    if len(sys.argv) not in (2,3) or len(sys.argv)==3 and sys.argv[2]!='--keep':
        raise SystemExit('verify.py WORK [--keep]')
    work = Path(sys.argv[1]).resolve()
    if len(sys.argv)==3:
        verify(work,D/'.local')
    else:
        with tempfile.TemporaryDirectory(prefix='.check-',dir=D) as tmp:
            verify(work,Path(tmp))
