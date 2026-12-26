"""Search over mixtures on projected laws, without accessing sampled observations."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import numpy as np
import scipy
from scipy.optimize import minimize

from ..student_teacher_joint import check as c
from ..student_teacher_separate.fit import rounded

HERE=Path(__file__).parent
check=c.check
W=1<<46
FILES=("PLAN.md","__init__.py","mixtures.py","test_mixtures.py",
       "../student_teacher_joint/check.py","../student_teacher_joint/check.json",
       "../student_teacher_ratio/fit.json","../student_teacher_separate/fit.py",
       "../student_teacher_duo/selection.json","../student_teacher_decide/laws.json")
KEYS=tuple(c.read("../student_teacher_ratio/fit")["labels"])
PAIRS=np.asarray([[c.SOURCES.index(z) for z in key.split("_")] for key in KEYS])
GOOD=((PAIRS[:,0]>=2)&(PAIRS[:,1]<2))
check(GOOD.tolist()==[True]*4+[False]*8)
EQUAL=np.zeros((4,24))
for r,(i,j) in enumerate(((0,4),(4,12),(12,16),(16,24))):
    EQUAL[r,i:j]=1
FLAT=np.array(([.25]*4+[.125]*8)*2)


def identity(names):
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in names}


def compress(block,resolution):
    p=np.array([[v/c.T for v in row] for row in block],dtype=np.float64)
    p=p[p.sum(axis=1)>0]
    # Exact probabilities are only needed by the following, separate verifier.
    markers=np.rint(resolution*np.sqrt(p/p.sum(axis=1,keepdims=True))).astype(np.int32)
    centers,assignment=np.unique(markers,axis=0,return_inverse=True)
    group=np.zeros((len(centers),4))
    np.add.at(group,assignment.reshape(-1),p)
    check(np.max(np.abs(group.sum(axis=0)-1))<1e-11)
    return group


def rows(x,y):
    return np.stack([np.outer(x[:,i],y[:,j]).reshape(-1) for i,j in PAIRS])


def search(states,s=0.5,start=None):
    check(states.shape[0]==12 and np.allclose(states.sum(axis=1),1))
    p=states*np.where(GOOD,.75,.25)[:,None]
    q=states*np.where(GOOD,.95,.05)[:,None]
    def value(z):
        left=z[:12]@p
        right=z[12:]@q
        ratio=np.maximum(right,1e-150)/np.maximum(left,1e-150)
        forward=ratio**s
        backward=ratio**(s-1)
        grad=np.concatenate(((1-s)*(p@forward),s*(q@backward)))
        return -float(forward@left),-grad
    x=FLAT if start is None else start
    best=minimize(value,x,method="SLSQP",jac=True,bounds=[(0.,1.)]*24,
                  constraints=[dict(type="eq",fun=lambda z:EQUAL@z-1,jac=lambda z:EQUAL)],
                  options=dict(ftol=2e-12,maxiter=500))
    z=best.x if np.isfinite(best.x).all() and min(EQUAL@best.x)>.1 else x
    coeff=[]
    for i in (0,12):
        coeff.append(rounded(z[i:i+4],W)+rounded(z[i+4:i+12],W))
    approx=np.asarray(coeff).reshape(-1)/W
    merit=-value(approx)[0]
    check(np.isfinite(merit) and 0<merit<=1.000001 and min(approx)>=0)
    return dict(choices=coeff,iterations=int(best.nit),status=int(best.status),
                affinity_units=int(merit*10**12))


def fit(raw,packet):
    start=c.tick()
    inputs=identity(FILES)
    tables=c.observations(raw,packet)
    results={}
    clocks={}
    for key in ("integer","histogram"):
        now=c.tick()
        compressed=compress(tables[key],14)
        profile=rows(compressed,compressed)
        attempts={}
        for j in (50,60):
            attempts[j]=search(profile,j/100)
            print(key,len(compressed),j,attempts[j]["affinity_units"],file=sys.stderr,flush=True)
        results[key]=dict(projected=len(compressed),profiles=attempts)
        clocks[key]=c.clock(now)
    check(inputs==identity(FILES))
    clocks["total"]=c.clock(start)
    return dict(files=inputs,scale=W,numpy=np.__version__,scipy=scipy.__version__,
                labels=KEYS,resolution=14,results=results),clocks


if __name__=="__main__":
    record,times=fit(*(Path(v).read_bytes() for v in sys.argv[2:4]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(times,indent=2,sort_keys=True),file=out)
    print(json.dumps(record,indent=2,sort_keys=True))
