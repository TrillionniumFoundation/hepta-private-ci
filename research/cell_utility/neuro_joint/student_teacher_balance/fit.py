"""Search for a valid integer rounding with linear tangent inequalities, then certify it."""
from hashlib import sha256
from math import log,log1p,exp
from pathlib import Path
import json
import struct
import sys

import numpy as np
from scipy import __version__
from scipy.optimize import milp,Bounds,LinearConstraint

from . import bounds as b
from ..student_teacher_ratio import fit as previous

HERE=Path(__file__).parent
check,p,t=b.check,b.p,previous.t
FILES=("PLAN.md","__init__.py","bounds.py","fit.py","test_fit.py","../student_teacher_ratio/fit.py",
       "../student_teacher_ratio/fit.json","../student_teacher_ratio/power.py",
       "../student_teacher_ratio/power.json","../student_teacher_separate/fit.json",
       "../student_teacher_pilot/price.json")


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def identity():
    return {s:sha256((HERE/s).read_bytes()).hexdigest() for s in FILES}


def inputs(raw,packet):
    states,cuts=previous.projection(raw,packet)
    seed=read("../student_teacher_ratio/fit")
    proof=read("../student_teacher_ratio/power")
    check(proof["files"]["fit.json"]==sha256((HERE/"../student_teacher_ratio/fit.json").read_bytes()).hexdigest())
    p0,p1=[previous.mixture(states,level,choice) for level,choice in zip((75,95),seed["choices"],strict=True)]
    rho=previous.a.affinity(p0,p1)
    check(rho==proof["general"]["affinity"]==seed["affinity"][0])
    check(min(p0)>0 and min(p1)>0)
    return states,cuts,rho,[.5*log(y/x) for x,y in zip(p0,p1,strict=True)]


def options(angles,step,radius):
    limit=b.STEPS[step]
    levels=np.array(angles)/log1p(1/step)
    lo=np.floor(levels).astype(np.int64) if radius==1 else np.rint(levels).astype(np.int64)-radius
    width=1 if radius==1 else radius*2
    answer=lo[:,None]+np.arange(width+1,dtype=np.int64)
    return np.clip(answer,-limit,limit)


def arrays(states,setting):
    bases=previous.arrays(states)
    high,low=bases
    if setting==0:
        return np.concatenate((low,np.array([.75*x+.25*y for x in high for y in low])))
    return np.concatenate((high,np.array([.95*x+.05*y for x in high for y in low])))


def tangent(states,angles,step,radius,n):
    levels=options(angles,step,radius)
    width=levels.shape[1]-1
    length=1+64*width
    arrays_=[]
    edges=[]
    logarithm=log1p(1/step)
    c0=(log(1024/20)+logarithm)/(2*logarithm)
    center=exp((logarithm-log(20480))/(2*n))
    # exp is convex. Replace the two right sides by their tangent at c0.
    for inv,sign in enumerate((1,-1)):
        reports=arrays(states,inv)
        terms=np.exp(sign*levels*logarithm)
        const=terms[:,0]
        gain=terms[:,1:]-const[:,None]
        slope=sign*center*logarithm/n
        a=np.empty((len(reports),length))
        a[:,0]=-slope
        a[:,1:]=(reports[:,:,None]*gain[None,:,:]).reshape(len(reports),-1)
        reserve=float(2*b.E)*(terms.max()-terms.min())+1e-11
        edges.append((center-slope*c0-reserve)-reports@const)
        arrays_.append(a)
    A=np.concatenate(arrays_,axis=0)
    rhs=np.concatenate(edges)
    constraints=[LinearConstraint(A*1e8,-np.inf,rhs*1e8)]
    if width>1:
        one=np.zeros((64,length))
        for j in range(64):
            one[j,1+width*j:1+width*(j+1)]=1
        constraints.append(LinearConstraint(one,-np.inf,1))
    bounds=Bounds([round(c0)-n,*([0]*(length-1))],[round(c0)+n,*([1]*(length-1))])
    result=milp(np.zeros(length),integrality=np.ones(length),bounds=bounds,constraints=constraints,
                options=dict(node_limit=4096,presolve=True))
    note=dict(n=n,radius=radius,status=int(result.status),nodes=result.mip_node_count)
    if result.x is None:
        return None,note
    values=np.rint(result.x[1:]).astype(np.int64).reshape(64,width)
    check(values.min()>=0 and values.max()<=1 and (values.sum(axis=1)<=1).all())
    chosen=levels[:,0]+((levels[:,1:]-levels[:,:1])*values).sum(axis=1)
    note["count"]=int(values.sum())
    return chosen.tolist(),note


def fit(step,states,angles,rho,cuts):
    target=b.necessary(step,rho)
    check(1649<=target<=1650)
    least=np.rint(np.array(angles)/log1p(1/step)).astype(np.int64)
    limit=b.STEPS[step]
    nearest=np.clip(least,-limit,limit).tolist()
    original=b.header(states,nearest,step)
    if step==1024:
        parent=read("../student_teacher_ratio/fit")
        check(all(parent[z]==original[z] for z in ("score","upper","inverse")))
    first=b.audit(original,rho)
    best=first["first"]
    model=original
    attempts=[]
    for n in range(target,min(best,1653)):
        if n>=best:
            break
        for radius in (1,2):
            candidate,note=tangent(states,angles,step,radius,n)
            attempts.append(note)
            print(step,n,note,file=sys.stderr,flush=True)
            if candidate is not None:
                plan=b.header(states,candidate,step)
                note["test"]=b.inspect(n,plan)
                if note["test"][-1]:
                    best=n
                    model=plan
                    break
    revised=b.audit(model,rho) if model!=original else first
    check(target<=revised["first"]<=best)
    packet=cuts+struct.pack("<64h",*model["score"])
    actions=p.stress(states,model["score"],revised["first"],revised["rows"][revised["first"]][0])
    return dict(before=first,after=revised,attempts=attempts,model=model,
                changes=sum(x!=y for x,y in zip(nearest,model["score"],strict=True)),
                packet=packet.hex(),repeated=actions)


def run(raw,packet):
    stamp=t.start()
    files=identity()
    states,cuts,rho,angles=inputs(raw,packet)
    results={}
    clocks={}
    for step in (16384,1024):
        start=t.start()
        results[step]=fit(step,states,angles,rho,cuts)
        clocks[step]=t.elapsed(start)
        print(step,results[step]["after"]["first"],file=sys.stderr,flush=True)
    check(files==identity())
    return dict(files=files,solver=__version__,floor=rho,unit=b.R,results=results),dict(steps=clocks,total=t.elapsed(stamp))


if __name__=="__main__":
    record,clock=run(*(Path(z).read_bytes() for z in sys.argv[2:4]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,indent=2,sort_keys=True),file=out)
    print(json.dumps(record,sort_keys=True,indent=2))
