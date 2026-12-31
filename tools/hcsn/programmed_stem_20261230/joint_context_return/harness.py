"""Build the locked previous state machine and the new causal readout in a scratch directory."""
import hashlib,json,sys,subprocess,os
from pathlib import Path
D=Path(__file__).resolve().parent
OLD=D.parent/'joint_context_owner'
sys.path.insert(0,str(D))
sys.path.insert(0,str(OLD))
import inputs,run,editions
from inputs import sha,check
PLAN=check(D/'PLAN_ZH.md','153dda23f7e731c79c1dfb87cea412349e22ebfc427ebf3700345a8f15dde8f9')
check(D/'editions.py','fbaad705643777e8f491a7a0a81449633e0842c3474aa829eb6390ba0bf9d772')
REG=json.loads(check(D/'REGISTER.json','9c4f845523f0081ee833bd8cf57347c1ea01db566b6504350b6aae79e4f03ad3'))

def seal():
    for file,ref in [(D/'SOURCE.sha256',None),(OLD/'SHA256SUMS','ddfd616e3630526b966700ef3c642e4c6da31d315a03105cf5a156ef77464250')]:
        raw=check(file,ref) if ref else file.read_bytes()
        for line in raw.decode().splitlines():
            h,name=line.split()
            assert name==Path(name).name
            check(file.parent/name,h)
    return sha((D/'SOURCE.sha256').read_bytes())

def build(work,temp):
    model=inputs.setup(work,temp)
    run.np=inputs.np
    measurement=inputs.build(work,temp,model)
    base=(OLD/'main.rs').read_text()
    prefix,rest=base.split('    fn fork(')
    prefix=prefix.replace('const STOPS: [usize; 2] = [32768, 98304];','')
    prefix=prefix.replace('Choice, M, Route, Weights, metric, mix, update','Choice, M, Route, metric')
    (temp/'main.rs').write_text(prefix+'}\n'+(D/'patch.rs').read_text())
    (temp/'kn.rs').write_text((OLD/'kn.rs').read_text()+(D/'membership.rs').read_text())
    (temp/'route.rs').write_bytes((OLD/'route.rs').read_bytes())
    flags=['rustc','--edition','2024','-C','opt-level=3','-C','overflow-checks=on']
    subprocess.run([*flags,'main.rs','-o','edit'],cwd=temp,check=True)
    subprocess.run([*flags,str(OLD/'main.rs'),'-o','predictor'],cwd=temp,check=True)
    return measurement

def stream(work,plan):
    seq=bytearray()
    for piece in plan['pieces']:
        item=piece['title']
        raw=check(work/'context_return/new'/(str(item)+'.txt'),REG['books'][str(item)]['sha256'])
        b=editions.book(raw)[piece['lo']:piece['hi']]
        assert sha(b)==piece['digest'] and len(seq)==piece['t']
        seq.extend(b)
    assert len(seq)==196608 and sha(seq)==plan['stream_sha256']
    return bytes(seq)

def execute(temp,seq,mode):
    result=subprocess.run([temp/'edit',mode],input=seq,stdout=subprocess.PIPE,cwd=temp,check=True,timeout=450)
    assert len(result.stdout)==len(seq)*48*8
    return inputs.np.frombuffer(result.stdout,'<f8').reshape(-1,48)
