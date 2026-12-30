"""New independent domain for the second, posterior-based selector."""
from hashlib import sha256
from random import Random
from pathlib import Path
import json,sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from av_period_env import P,GROUP,serial,MODES,N,HORIZON
FAMILIES=('blocks','cycle','motif','mixture','iid','ambush','rare_local')


def stream(z,fam,part):
    return Random(int.from_bytes(sha256(f'av-vspace-2/{fam}/{z}/{part}'.encode()).digest(),'big'))


def pattern(fam,z):
    r=stream(z,fam,'schedule')
    if fam=='blocks':return [1-(k//16)%2 for k in range(HORIZON)]
    if fam=='ambush':return [1]*16+[0]*48
    if fam=='iid':return [r.randrange(2) for _ in range(HORIZON)]
    if fam=='rare_local':return [int(r.randrange(10)==0) for _ in range(HORIZON)]
    cycle=fam=='cycle' or (fam=='mixture' and r.randrange(2)==1)
    n=r.randint(2,32)
    if cycle:
        a=r.randrange(1,n)
        phase=r.randrange(n)
        return [int((k+phase)%n<a) for k in range(HORIZON)]
    b=[r.randrange(2) for _ in range(n)]
    if fam=='motif' and len(set(b))==1:b[-1]^=1
    return [b[k%n] for k in range(HORIZON)]


def case(fam,z,mode):
    assert fam in FAMILIES and 0<=z<N and mode in MODES
    task=stream(z,fam,'task')
    clock=stream(z,fam,'noise')
    parent=initial=task.choice(P)
    out=[]
    for y in pattern(fam,z):
        step=task.choice(GROUP[y])
        parent=tuple(parent[j] for j in step)
        errors=(0,0) if mode=='truth' else (clock.randrange(29),clock.randrange(29))
        out.append((parent,errors))
    return initial,out


def schedules():
    return {family:{m:sha256(b''.join(serial(case(family,i,m))+b'\n' for i in range(N))).hexdigest()
                    for m in MODES} for family in FAMILIES}
