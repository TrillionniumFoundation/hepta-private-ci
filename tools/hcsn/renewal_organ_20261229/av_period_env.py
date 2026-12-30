"""Fresh schedules. Each generator has its own deterministic RNG streams. No policy import."""
from hashlib import sha256
from itertools import permutations
from random import Random
import json

HORIZON=64
N=32
MODES=('truth','bandit')
FAMILIES=('blocks','cycle','motif','shift','iid','ambush')
CONTROLS=('restart','transfer','prior_local','local_majority','last_length','lag32','shortest')
SUBJECTS=('gate_observed','period','point')
P=tuple(permutations(range(7)))
GROUP=tuple(tuple(p for p in P if int(sum(i!=j for i,j in enumerate(p))<=2)==y) for y in (0,1))


def serial(v):
    return json.dumps(v,sort_keys=True,separators=(',',':')).encode()


def stream(z,fam,part):
    return Random(int.from_bytes(sha256(f'av-vspace-1/{fam}/{z}/{part}'.encode()).digest(),'big'))


def pattern(fam,z):
    r=stream(z,fam,'schedule')
    def motif(n):
        p=r.randint(2,32)
        b=[r.randrange(2) for _ in range(p)]
        if min(b)==max(b):b[-1]^=1
        return [b[i%p] for i in range(n)]
    if fam=='blocks':
        return [1-(k//16)%2 for k in range(HORIZON)]
    if fam=='cycle':
        p=r.randint(2,32)
        a=r.randrange(1,p)
        phase=r.randrange(p)
        return [int((k+phase)%p<a) for k in range(HORIZON)]
    if fam=='motif':return motif(HORIZON)
    if fam=='shift':return motif(44)+motif(20)
    if fam=='iid':return [r.randrange(2) for _ in range(HORIZON)]
    if fam=='ambush':return [1]*16+[0]*48
    raise ValueError('family')


def case(fam,z,mode):
    assert fam in FAMILIES and 0<=z<N and mode in MODES
    task=stream(z,fam,'task')
    clock=stream(z,fam,'noise')
    current=initial=task.choice(P)
    out=[]
    for y in pattern(fam,z):
        p=task.choice(GROUP[y])
        current=tuple(current[j] for j in p)
        errors=(0,0) if mode=='truth' else (clock.randrange(29),clock.randrange(29))
        out.append((current,errors))
    return initial,out


def schedule_digest():
    summary={}
    for fam in FAMILIES:
        summary[fam]={}
        for mode in MODES:
            d=sha256()
            for z in range(N):
                d.update(serial(case(fam,z,mode))+b'\n')
            summary[fam][mode]=d.hexdigest()
    return summary
