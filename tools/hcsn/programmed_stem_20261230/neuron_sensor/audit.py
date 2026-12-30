"""Post-lock exhaustive scalar domain control. No test rows, labels or new runtime ticks."""
from pathlib import Path
import math,hashlib,struct
import reader as H
import sensor as S
from neuron_consumer import qvi as q
from calendar_form.contract import envelope,require


def advance(state,code):
    low,high,prior=state
    seq=[]
    for j in range(12):
        high=q.evolve(high,30*(low[0]+.25))
        low=q.evolve(low,2*code/1000+.02*q.sign(j,0))
        seq.append(5*(high[0]+.25))
    return low,high,prior+seq


def experiment():
    lock=H.lock()
    levels=[v for v in range(-999,1000) if abs(v)>=900]
    root=(-.25,q.deposit(-.25),[0.]*8,0.)
    digest=hashlib.sha256()
    weakest=None
    count=bad_code=bad_clip=0
    for old in [0]+levels:
        carry=advance((root,root,[]),old)
        for new in levels:
            low,high,seq=advance(carry,new)
            high=q.evolve(high,30*(low[0]+.25))
            last=5*(high[0]+.25)
            avg=math.fsum(seq+[last])/25
            z=math.trunc((4*q.quant(last)-9*q.quant(avg))/2)
            signed=(z+2048)//4096
            margin=(1 if new>0 else -1)*48*signed
            bad_code+=int(margin<=0)
            bad_clip+=int(margin<4096)
            candidate=(margin,old,new,z)
            weakest=candidate if weakest is None else min(weakest,candidate)
            digest.update(struct.pack('<3i',old,new,z))
            count+=1
    require(count==40200)
    def drive(k,s):
        return (1-2*(k^s).bit_count())*q.Q
    nonzero=[max(abs(drive(j,a)-drive(j,b)) for j in range(10))
                for a in range(10) for b in range(10) if a!=b]
    return envelope(external_actions=0,source=lock,program=S.h(Path(__file__).read_bytes()),
        steps=0,scalar_pairs=count,low_margin=bad_clip,wrong_sign=bad_code,
        weakest_preclip=weakest[0],witness=list(weakest[1:]),
        distinct_min_delta=min(nonzero),distinct_max_delta=max(nonzero),
        pair_sha256=digest.hexdigest())


if __name__=='__main__':
    H.save('DOMAIN',experiment())
