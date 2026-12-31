"""Start the offline receipt and content trial with recovered weight files only."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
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
        folder=Path(tmp)
        stage(folder,Path(main),Path(hia),arch)
        put(folder,'controller.bin',control)
        for name in ('probe.py','binding.py'):
            put(folder,name,(HERE/name).read_bytes())
        env=dict(PATH=os.environ['PATH'],OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',
                 OMP_NUM_THREADS='1',HEPTA_REPO_ROOT=str(folder),TMPDIR=str(folder))
        job=subprocess.run([sys.executable,'-IB','probe.py',str(Path(compiler).resolve())],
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
