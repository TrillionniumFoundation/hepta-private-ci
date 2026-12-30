"""Stage a new offline source tree. Do not change the inputs."""
from pathlib import Path
import sys,json,hashlib,os
HERE=Path(__file__).resolve().parent
def stage(base,target,negative=False):
    os.umask(0o077)
    if target.exists():raise ValueError('new destination required')
    pins=json.loads((HERE/'life_pins.json').read_bytes())
    work={}
    base=base.resolve()
    for key,want in pins['base'].items():
        path=base/key
        if path.is_symlink() or not path.resolve().is_relative_to(base):raise ValueError('scope')
        work[key]=path.read_bytes()
        if hashlib.sha256(work[key]).hexdigest()!=want:raise ValueError(key)
    legacy=json.loads((HERE/'life_negative_sources.json').read_bytes())if negative else {}
    for key,real in [('av_life.py','av_life.py'),('av_life_trial.py','av_life_trial.py'),
                     ('av_life.rs','hepta-neuron/examples/av_life.rs')]+([('loss_probe.py','loss_probe.py')]if negative else []):
        if key in legacy:
            data=legacy[key].encode()
            want=pins['negative'][key]
        else:
            data=(HERE/key).read_bytes()
            want=pins['overlay'][key]
        if hashlib.sha256(data).hexdigest()!=want or real in work:raise ValueError(key)
        work[real]=data
    target.mkdir()
    for name,data in work.items():
        path=target/name
        if not path.resolve().is_relative_to(target.resolve()):raise ValueError('scope')
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open('xb')as f:f.write(data)
    print('staged',len(work),'files','negative-only'if negative else 'repaired')
if __name__=='__main__':
    if len(sys.argv)not in (3,4)or len(sys.argv)==4 and sys.argv[3]!='--old-synthetic-counterexample':
        raise SystemExit('usage: life_stage.py BASE NEW [--old-synthetic-counterexample]')
    stage(Path(sys.argv[1]),Path(sys.argv[2]),len(sys.argv)==4)
