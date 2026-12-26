"""Fit a positive likelihood multiplier. Only rational inequalities certify the choice."""
from fractions import Fraction as Q
from hashlib import sha256
from math import isqrt,log,log1p
from pathlib import Path
import json
import struct
import sys

import numpy as np
from scipy import __version__
from scipy.optimize import minimize

from ..student_teacher_separate import audit as a
from ..student_teacher_separate import fit as previous

HERE=Path(__file__).parent
t,check,T,E,D=previous.t,a.check,a.T,a.E,a.D
MAX=4095
B=Q(1025,1024)
GRID=10**18
R=a.R
FILES=("PLAN.md","__init__.py","fit.py","test_fit.py","../student_teacher_separate/fit.py",
       "../student_teacher_separate/fit.json","../student_teacher_separate/audit.py",
       "../student_teacher_separate/audit.json","../student_teacher_separate/price.json",
       "../student_teacher_survey/verified.json","../student_teacher_pilot/price.json")


def identity():
    return {key:sha256((HERE/key).read_bytes()).hexdigest() for key in FILES}


def projection(raw,packet):
    table=a.read("fit")
    _,weights,_,_=a.old.read(raw,packet)
    _,classes=a.project(table,weights)
    states=a.populations(classes)
    return states,bytes.fromhex(table["packet"])[:14]


def arrays(states):
    result=[]
    for good in (True,False):
        rows=[v for out,v in states.values() if out==good]
        result.append(np.array([[x/sum(row) for x in row] for row in rows],dtype=np.float64))
    return result


def propose(states):
    g,o=arrays(states)
    check(g.shape==(4,64) and o.shape==(8,64))
    p=np.vstack((g*.75,o*.25))
    q=np.vstack((g*.95,o*.05))
    constraints=np.zeros((4,24))
    for j,(start,end) in enumerate(((0,4),(4,12),(12,16),(16,24))):
        constraints[j,start:end]=1
    x=np.array(([.25]*4+[.125]*8)*2)
    def affinity(z):
        u,v=z[:12]@p,z[12:]@q
        r=np.sqrt(np.maximum(u,1e-250))
        s=np.sqrt(np.maximum(v,1e-250))
        gradient=np.concatenate((p@(s/r),q@(r/s)))
        return -float(r@s),-.5*gradient
    raw=minimize(affinity,x,method="SLSQP",jac=True,bounds=[(0.,1.)]*24,
                 constraints=[dict(type="eq",fun=lambda z:constraints@z-1,jac=lambda z:constraints)],
                 options=dict(ftol=2e-14,maxiter=2000))
    z=raw.x if np.isfinite(raw.x).all() and min(constraints@raw.x)>.1 else x
    chosen=[]
    for k in (0,12):
        chosen.append(previous.rounded(z[k:k+4],D)+previous.rounded(z[k+4:k+12],D))
    return chosen,dict(status=int(raw.status),steps=int(raw.nit),success=bool(raw.success),version=__version__)


def mixture(states,p,choice):
    check(len(choice)==12 and sum(choice[:4])==sum(choice[4:])==D and min(choice)>=0)
    terms=[(x,v) for x,(out,v) in zip(choice[:4],(w for w in states.values() if w[0]),strict=True)]
    terms.extend((x,v) for x,(out,v) in zip(choice[4:],(w for w in states.values() if not w[0]),strict=True))
    result=[sum((p if z<4 else 100-p)*weight*row[j] for z,(weight,row) in enumerate(terms)) for j in range(64)]
    check(sum(result)==T**2*100*D)
    return result


def lattice(x,y):
    if x==y:
        return 0
    if x==0:
        return MAX
    if y==0:
        return -MAX
    # Find the nearest power with exact geometric-midpoint corrections.
    z=max(-MAX,min(MAX,round(.5*log(y/x)/log1p(1/1024))))
    while z<MAX and B**(2*z+1)*x<y:
        z+=1
    while z>-MAX and B**(2*z-1)*x>y:
        z-=1
    return z


def expectation(values,st):
    unique={z:B**z for z in sorted(set(values))}
    gap=(max(unique.values())-min(unique.values()))*2*E
    high=[]
    for event in (False,True):
        signals=[sum(x*unique[q] for x,q in zip(row,values,strict=True))/T**2
                 for good,row in st.values() if good==event]
        maximum=min(max(unique.values()),max(signals)+gap)
        high.append(-((-maximum*GRID)//1))
    return high


def maximum(weights,p,flip):
    x,y=weights
    edge=Q(p*y+(100-p)*x,100*GRID)
    boundary=Q(y if flip else x,GRID)
    return max(edge,boundary)


def root_up(z):
    val=isqrt((z*R**2)//1)
    return val+int(val**2<z*R**2)


def run(raw,packet):
    now=t.start()
    files=identity()
    states,cuts=projection(raw,packet)
    primal,metadata=propose(states)
    p,q=[mixture(states,z,x) for z,x in zip((75,95),primal,strict=True)]
    lower=a.affinity(p,q)
    actions=list(map(lattice,p,q))
    positive=expectation(actions,states)
    negative=expectation([-z for z in actions],states)
    u,v=maximum(positive,75,False),maximum(negative,95,True)
    high=min(R,root_up(u*v))
    check(lower<=high)
    body=cuts+struct.pack("<64h",*actions)
    check(len(body)==142 and files==identity())
    labels=[name for outcome in (True,False) for name,(hit,_) in states.items() if hit==outcome]
    record=dict(files=files,choices=primal,labels=labels,solver=metadata,grid=GRID,unit=R,score=actions,
                upper=positive,inverse=negative,affinity=[lower,high],packet=body.hex(),
                digest=sha256(body).hexdigest(),probability=[str(u),str(v)])
    return record,dict(total=t.elapsed(now))


if __name__=="__main__":
    result,clock=run(*(Path(z).read_bytes() for z in sys.argv[2:4]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,indent=2,sort_keys=True),file=out)
    print(json.dumps(result,indent=2,sort_keys=True))
