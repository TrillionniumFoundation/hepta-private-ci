"""Finite-support exact checks, with separate transport and risk oracles."""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import time
from replay import distances, tail_loss

HERE = Path(__file__).resolve().parent


def quantile_transport(a, b):
    left = [[x,p] for x,p in sorted(a.items())]
    right = [[x,p] for x,p in sorted(b.items())]
    i=j=0
    total=F(0)
    while i<len(left) and j<len(right):
        mass=min(left[i][1],right[j][1])
        total+=mass*abs(left[i][0]-right[j][0])
        left[i][1]-=mass
        right[j][1]-=mass
        i+=left[i][1]==0
        j+=right[j][1]==0
    assert i==len(left) and j==len(right)
    return total


def hinge_cvar(pmf, alpha):
    return min(eta+sum((p*max(F(0),-x-eta) for x,p in pmf.items()),F(0))/(1-alpha)
               for eta in [-x for x in pmf])


def main():
    start=time.process_time()
    distributions=[]
    for a in range(5):
        for b in range(5-a):
            masses=[a,b,4-a-b]
            distributions.append({x:F(n,4) for x,n in zip([-3,-1,1],masses) if n})
    pairs=risks=0
    for a in distributions:
        for b in distributions:
            tv,w1=distances(a,b)
            assert w1==quantile_transport(a,b)
            mean_delta=sum((x*p for x,p in b.items()),F(0))-sum((x*p for x,p in a.items()),F(0))
            assert abs(mean_delta)<=w1<=4*tv
            pairs+=1
            for alpha in [F(0),F(1,2),F(19,20)]:
                ra,rb=tail_loss(a,alpha),tail_loss(b,alpha)
                assert ra==hinge_cvar(a,alpha) and rb==hinge_cvar(b,alpha)
                assert abs(rb-ra)<=min(F(4),w1/(1-alpha))
                risks+=1
    result={'schema':'hepta-distribution-reuse-synthetic-qualification-v1','completed':True,
        'source_sha256':hashlib.sha256((HERE/'replay.py').read_bytes()).hexdigest(),
        'qualification_source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'exact_distribution_pairs':pairs,'alpha_comparisons':risks,
        'independent_oracles':['quantile mass matching','minimum hinge over loss atoms'],
        'new_checkpoint_reads':0,'new_Actor_calls':0,'new_worlds':0,'CPU_seconds':time.process_time()-start}
    with (HERE/'SYNTHETIC_QUALIFICATION.json').open('x') as stream:
        json.dump(result,stream,indent=2)
        stream.write('\n')
    print(json.dumps(result))


if __name__=='__main__':main()
