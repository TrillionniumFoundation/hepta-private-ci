"""Use a new private tmpfs tree when /tmp has ancestor markers."""
from pathlib import Path
from hashlib import sha256
import sys
import update
import refine_probe
import localrun
from update import once,HERE,KEYS

def adjust(src):
    a=once(src,"'/tmp/.codex','/.codex','/tmp/.git','/.git'","'/dev/.codex','/dev/shm/.codex','/.codex','/dev/.git','/dev/shm/.git','/.git'")
    # This is the runtime and the probe only. Build transients stay in the isolated Cargo target.
    a=a.replace("TemporaryDirectory(dir='/tmp',prefix='')", "TemporaryDirectory(dir='/dev/shm',prefix='')")
    if 'def local_trial(' in a:
        a=once(a,"env=isolated_env(tmp)","env=isolated_env(tmp)\n            env.update(GIT_CEILING_DIRECTORIES=tmp,XDG_DATA_HOME=tmp,XDG_RUNTIME_DIR=tmp)")
    compile(a,'shm','exec')
    return a.encode()

def build(roots):return adjust(localrun.build(roots).decode())
def probe():return adjust(refine_probe.build().decode())

if __name__=='__main__':
    p=update.arguments()
    p.add_argument('--job',type=Path)
    p.add_argument('--probe',type=Path)
    a=p.parse_args()
    roots={k:getattr(a,k) for k in KEYS}
    for path,body in [(a.job,build(roots)),(a.probe,probe())]:
        if path:
            with path.open('xb') as f:f.write(body)
            print(len(body),sha256(body).hexdigest())
