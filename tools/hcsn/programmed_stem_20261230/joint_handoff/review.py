"""Rebuild a temporary local-only deployment from the pinned 1B response."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'joint_consumers'))
from replay import stage,put
from archive import Archive,check

CONTROL='fa88dcdb934e14462fc646a6de57d605d1e4e14d5d917a360159271fe65fbd00'


def review(image,main,compiler,hia):
    raw=Path(image).read_bytes()
    arch=Archive(raw)
    control=raw[23*2560*28:(23*2560+1024)*28]
    check(sha256(control).hexdigest()==CONTROL)
    (HERE/'.scratch').mkdir(exist_ok=True)
    with TemporaryDirectory(dir=HERE/'.scratch') as tmp:
        base=Path(tmp)/'template'
        stage(base,Path(main),Path(hia),arch)
        put(base,'controller.bin',control)
        for name in ('probe.py','binding.py'):
            put(base,name,(HERE.parent/'joint_binding'/name).read_bytes())
        for name in ('study.py','ledger.py'):
            put(base,name,(HERE/name).read_bytes())
        folder=Path(shutil.copytree(base,Path(tmp)/'driver'))
        env=dict(PATH=os.environ['PATH'],OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',
                 OMP_NUM_THREADS='1',HEPTA_REPO_ROOT=str(folder),TMPDIR=str(folder))
        job=subprocess.run([sys.executable,'-IB','study.py',str(Path(compiler).resolve())],
                           cwd=folder,env=env,capture_output=True)
        if job.returncode:
            raise RuntimeError(job.stderr.decode())
        results=json.loads(job.stdout)
        check(results['controller']==CONTROL)
    return dict(image=arch.image,packed=arch.packed,**results)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('assertions required')
    p=argparse.ArgumentParser()
    for key in ('image','main','compiler','hia'):
        p.add_argument(key,type=Path)
    print(json.dumps(review(**vars(p.parse_args())),sort_keys=True,ensure_ascii=False,indent=2))
