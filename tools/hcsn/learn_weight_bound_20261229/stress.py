"""Data-independent HIA tests at simplex corners, sign reversals and rounding boundaries."""
from fractions import Fraction as R
import argparse
import json
from pathlib import Path
import random
import sys
from tempfile import TemporaryDirectory
from certificate import HERE,tables,check,sha,np,Q,S,PINS
from packer import LANES,Native,state_masses

REPORT=HERE.parents[2]/'research/hcsn_learn_weight_bound_20261229/RESULT.json'


def samples():
    rng=random.Random(481762)
    mass=np.ones((LANES,12),dtype='<u8')
    b=np.zeros((3,LANES,8))
    for lane in range(LANES):
        if lane<12:
            mass[lane,lane]=Q-11
        elif lane<36:
            i=lane%12
            j=(i+1+lane//12)%12
            mass[lane,i]=Q//2
            mass[lane,j]=Q//2-10
        else:
            cuts=[0,*sorted(rng.sample(range(1,Q),11)),Q]
            mass[lane]=np.diff(cuts)
        b[1,lane,lane%8]=.25 if lane//8%2==0 else -.25
        cuts=[0,*sorted(rng.sample(range(1,Q//2),7)),Q//2]
        b[2,lane]=np.diff(cuts)/(2*Q)*[rng.choice([-1,1]) for _ in range(8)]
    b[2,0]=np.array([(-1.)**i*2**-60 for i in range(8)])
    check(np.min(mass)>0 and np.all(mass.sum(axis=1)==Q),'mass')
    for v in b.reshape(-1,8):
        check(sum(abs(R(float(x))) for x in v)<=R(1,4),'exact state domain')
    return mass,b


def stress(repo):
    sys.path.insert(0,str(repo.resolve()))
    fixed=json.loads(REPORT.read_bytes())
    q,beta=samples()
    extra,signs=state_masses(beta)
    evidence={}
    with TemporaryDirectory() as d:
        program=Native(repo,Path(d))
        for name,(n,pin) in PINS.items():
            u,D,a,b=tables(repo,n)
            check(sha(u.tobytes())==pin,'projection')
            issued=fixed['cases'][name]
            check(sha(D.tobytes())==issued['state'] and sha(a.tobytes())==issued['fixed_base'] and
                  sha(b.tobytes())==issued['fixed_state'],'tables')
            v=np.zeros((n,12),dtype='<i8')
            v[:,:8]=b
            words,grid=program.materialize(a,v,q,extra,signs)
            reference=(q.astype(np.longdouble)/Q@u[:,4:16].T)*(np.longdouble(32)/n)
            reference=reference+(beta.astype(np.longdouble)@D.T)*(8/np.sqrt(np.longdouble(n)))
            delta=np.max(abs(grid.astype(np.longdouble)/S-reference))
            error=np.max(abs(words[:,:,:-1].astype(np.longdouble)-reference))
            objective=np.zeros((3,LANES,32))
            objective[:,:,4:16]=q.astype(float)/(2*Q)
            measured=words[:,:,:-1].astype(float)@u.astype(float)
            leakage=np.max(abs(measured-objective).sum(axis=-1))
            limits=issued['bound']
            passed=bool(delta<=limits['quantization']['upper'] and error<=limits['weight']['upper'] and
                        leakage<=limits['all_input_directions']['upper'])
            evidence[name]=dict(count=int(grid.size),words=sha(words.tobytes()),q62_error=float(delta),
                               weight_error=float(error),input_l1=float(leakage),passed=passed)
        return dict(rows_per_width=3*LANES,rows=len(evidence)*3*LANES,weights=sum(v['count'] for v in evidence.values()),q48=sha(q.tobytes()),
                    beta=sha(beta.tobytes()),native=program.artifact,cases=evidence,
                    certificate=sha(REPORT.read_bytes()),observational_data=False,
                    proof_by_sampling=False,network_evaluated=False)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('repo',type=Path)
    v=cli.parse_args()
    print(json.dumps(stress(v.repo),indent=2,sort_keys=True,allow_nan=False))
