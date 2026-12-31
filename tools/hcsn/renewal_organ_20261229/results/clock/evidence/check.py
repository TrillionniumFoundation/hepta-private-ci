"""Recompute all three result files. Requires the frozen source/release tree."""
from pathlib import Path
import hashlib
import os
import subprocess
import sys


def main():
    os.umask(0o077)
    root=Path(__file__).resolve().parent
    src=Path(sys.argv[1]).resolve()
    for line in (root/'SHA256SUMS').read_text().splitlines():
        expected,name=line.split()
        if hashlib.sha256((root/name).read_bytes()).hexdigest()!=expected:
            raise ValueError(name)
    env=dict(os.environ,CUDA_VISIBLE_DEVICES='',OPENBLAS_NUM_THREADS='1')
    for name in ['past.py','transport.py','jump.py']:
        cmd=[sys.executable,'-I','-B','-c','import runpy,sys;runpy.run_path(sys.argv.pop(1),run_name="__main__")',
             str(root/name),str(src),'--check']
        subprocess.run(cmd,check=True,cwd=root,env=env,stdin=subprocess.DEVNULL)
    print('aggregate bytes matched')


if __name__=='__main__':
    main()
