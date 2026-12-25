"""Bind numerical packages in this task directory without global changes."""
import hashlib
import importlib.metadata
from pathlib import Path
import resource
import subprocess
import sys
import time


def setup():
    wanted={'numpy':'2.3.5','threadpoolctl':'3.6.0'}
    before={}
    for name in wanted:
        try:before[name]=importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:before[name]=None
    start=time.monotonic();cpu=time.process_time();children=resource.getrusage(resource.RUSAGE_CHILDREN)
    receipt=dict(wanted=wanted,before=before,installed=False,completed=False,
                 installation_scope='exclusive task cwd/.wsp_deps only',global_environment_changed=False)
    if before!=wanted:
        target=Path.cwd()/'.wsp_deps'
        assert not target.exists(),'fresh task dependency directory required'
        assert 'numpy' not in sys.modules,'cannot replace an already imported numerical image'
        command=[sys.executable,'-m','pip','install','--disable-pip-version-check','--no-input',
                 '--no-deps','--only-binary=:all:','--target',str(target)]+[k+'=='+v for k,v in wanted.items()]
        try:run=subprocess.run(command,capture_output=True,timeout=120,check=False)
        except subprocess.TimeoutExpired:
            receipt.update(installed=True,error='isolated installation timeout120',wall_seconds=time.monotonic()-start)
            return receipt
        receipt.update(installed=True,returncode=run.returncode,
            stdout_sha256=hashlib.sha256(run.stdout).hexdigest(),stderr_sha256=hashlib.sha256(run.stderr).hexdigest(),
            stdout_bytes=len(run.stdout),stderr_bytes=len(run.stderr))
        if run.returncode!=0:
            receipt.update(error='isolated installation failed',wall_seconds=time.monotonic()-start)
            return receipt
        sys.path.insert(0,str(target))
    after={name:importlib.metadata.version(name) for name in wanted}
    assert after==wanted
    current=resource.getrusage(resource.RUSAGE_CHILDREN)
    receipt.update(completed=True,after=after,wall_seconds=time.monotonic()-start,
        CPU_seconds=time.process_time()-cpu+current.ru_utime+current.ru_stime-children.ru_utime-children.ru_stime)
    return receipt
