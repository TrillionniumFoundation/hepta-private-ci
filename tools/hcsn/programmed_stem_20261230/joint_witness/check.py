"""Repeat publication, then independent blind inference and capture, then scoring."""
from pathlib import Path
from hashlib import sha256
import subprocess
import sys

HERE=Path(__file__).resolve().parent
ORDER=(('provider','_SOURCE'),('infer','_PREDICTIONS'),('capture','_CAPTURE'),
       ('grade',''),('score_ui','_UI'))


def check(tag):
    if tag not in ('dev','held'):
        raise ValueError('choose dev or held')
    for name in ('LOCK.sha256','FREEZE.sha256','PREDICT.sha256'):
        for line in (HERE/name).read_text().splitlines():
            digest,file=line.split()
            if sha256((HERE/file).read_bytes()).hexdigest()!=digest:
                raise ValueError('sealed manifest mismatch')
    for module,out in ORDER:
        dest=HERE/(tag.upper()+out+'.json')
        # Only the isolated project dependency if it is present. No home directory imports.
        dep=HERE.parents[1]/'work'/'np'
        paths=[str(HERE)]+([str(dep)] if dep.is_dir() else [])
        code='import sys,runpy;sys.path[:0]='+repr(paths)+';runpy.run_module('+repr(module)+",run_name='__main__')"
        body=subprocess.check_output([sys.executable,'-IB','-c',code,tag],cwd=HERE,timeout=180,
                                     stdin=subprocess.DEVNULL)
        if body!=dest.read_bytes():
            raise ValueError('reproduction mismatch '+module)
        print(dest.name,sha256(body).hexdigest(),flush=True)


if __name__=='__main__':
    check(sys.argv[1])
