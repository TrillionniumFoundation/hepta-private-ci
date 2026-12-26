"""Reduce the moment constraints, retaining all twelve laws for both directions."""
from hashlib import sha256
from math import exp,log,log1p
from pathlib import Path
import json
import struct
import sys

import numpy as np
from scipy import __version__
from scipy.optimize import milp,LinearConstraint,Bounds

from ..student_teacher_balance import fit as prior

HERE=Path(__file__).parent
check,t,b,p=prior.check,prior.t,prior.b,prior.p
STEP=1024
COUNT=1649
SCALE=10**7
RATIO=log1p(1/STEP)
CENTER=(RATIO+log(1024/20))/(2*RATIO)
TARGET=exp((RATIO-log(20480))/(2*COUNT))
FILES=("PLAN.md","__init__.py","search.py","test_search.py","../student_teacher_balance/fit.py",
       "../student_teacher_balance/bounds.py","../student_teacher_balance/fit.json",
       "../student_teacher_balance/verified.json","../student_teacher_ratio/fit.json",
       "../student_teacher_pilot/price.json")


def identity():
    return {name:sha256((HERE/name).read_bytes()).hexdigest() for name in FILES}


def prepare(states,angles,radius):
    # Use ratios close to the relaxed optimizer to center the four epigraph variables.
    levels=prior.options(angles,STEP,radius)
    width=levels.shape[1]-1
    variables=64*width+6
    check(width in (1,4) and min(levels[:,0])>=-4095 and max(levels[:,-1])<=4095)
    good,bad=prior.previous.arrays(states)
    laws=np.concatenate((bad,good))
    flag=np.array([0]*8+[1]*4)
    rows=[]
    limits=[]
    for j,direction in enumerate((1,-1)):
        factor=np.exp(direction*levels*RATIO)
        origin=laws@factor[:,0]
        change=factor[:,1:]-factor[:,:1]
        cost=(laws[:,:,None]*change[None,:,:]).reshape(12,-1)*SCALE
        base=laws@np.exp(direction*np.asarray(angles))
        centers=np.array([max(base[flag==i]) for i in (0,1)])
        for i,ref in enumerate(origin):
            row=np.zeros(variables)
            row[6:]=cost[i]
            row[2+2*j+flag[i]]=-1
            pad=float(2*b.E)*(factor.max()-factor.min())+2e-13
            rows.append(row)
            limits.append((centers[flag[i]]-ref-pad)*SCALE)
        slope=direction*TARGET*RATIO/COUNT
        for share in ((0,.75) if j==0 else (.95,1)):
            row=np.zeros(variables)
            row[0]=-1
            row[1]=-slope*SCALE
            row[2+2*j:4+2*j]=[1-share,share]
            anchor=(1-share)*centers[0]+share*centers[1]
            rows.append(row)
            limits.append((TARGET-anchor-slope*CENTER)*SCALE)
    check(len(rows)==28)
    if width>1:
        for i in range(64):
            row=np.zeros(variables)
            row[6+width*i:6+width*(i+1)]=1
            rows.append(row)
            limits.append(1.)
    A=np.asarray(rows)
    rhs=np.asarray(limits)
    objective=np.zeros(variables)
    objective[0]=1
    discrete=np.ones(variables,dtype=np.uint8)
    discrete[[0,2,3,4,5]]=0
    low=np.array([-1e5,round(CENTER)-COUNT,*([-1e5]*4),*([0.]*(variables-6))])
    high=np.array([1e5,round(CENTER)+COUNT,*([1e5]*4),*([1.]*(variables-6))])
    return objective,discrete,Bounds(low,high),LinearConstraint(A,-np.inf,rhs),levels


def decode(point,levels):
    w=np.rint(point[6:]).astype(np.int64).reshape(64,-1)
    check(min(w.flat)>=0 and max(w.flat)<=1 and max(w.sum(axis=1))<=1)
    return (levels[:,0]+(w*(levels[:,1:]-levels[:,:1])).sum(axis=1)).tolist()


def summarize(states,scores):
    model=b.header(states,scores,STEP)
    test=b.inspect(COUNT,model)
    u,v=b.expansion(model)
    # Certify the largest integer with V^n r^(c-1) <= 1/20.
    right=p.times(-1,p.combine(p.INV_BETA,p.times(COUNT,p.ln(v))))
    edge=1-p.round_up(p.times(-1,right),p.UNIT)
    check(p.combine(p.INV_BETA,p.exponent(v,COUNT,edge,True))[1]<=0)
    check(p.combine(p.INV_BETA,p.exponent(v,COUNT,edge+1,True))[0]>0)
    check(test[-1]==(edge>=test[0]))
    return dict(gap=test[0]-edge,threshold=test,model=model)


def trial(states,angles,radius):
    c,integer,bounds,rows,levels=prepare(states,angles,radius)
    out=milp(c,integrality=integer,bounds=bounds,constraints=rows,
             options=dict(node_limit=2048,presolve=True))
    record=dict(radius=radius,status=int(out.status),message=str(out.message),nodes=out.mip_node_count)
    if out.x is not None:
        record["solution"]=summarize(states,decode(out.x,levels))
        record["objective"]=float(out.fun)
    return record


def run(raw,packet):
    start=t.start()
    files=identity()
    states,cuts,rho,angles=prior.inputs(raw,packet)
    prior_fit=prior.read("fit")["results"]["1024"]
    check(prior.read("verified")["source"]==files["../student_teacher_balance/fit.json"])
    check(COUNT==b.necessary(STEP,rho)==prior_fit["after"]["needed"])
    baseline=summarize(states,prior_fit["model"]["score"])
    best=baseline
    trials=[]
    times=[]
    for radius in (1,2):
        tick=t.start()
        candidate=trial(states,angles,radius)
        times.append(t.elapsed(tick))
        trials.append(candidate)
        if "solution" in candidate:
            pick=candidate["solution"]
            if (pick["gap"],pick["threshold"][2])<(best["gap"],best["threshold"][2]):
                best=pick
        print(radius,candidate["message"],best["gap"],file=sys.stderr,flush=True)
        if best["threshold"][-1]:
            break
    if not best["threshold"][-1]:
        best=baseline
    audit=b.audit(best["model"],rho)
    check(audit["first"] in (1649,1650))
    ready=cuts+struct.pack("<64h",*best["model"]["score"])
    check(files==identity())
    return dict(files=files,floor=rho,unit=b.R,version=__version__,control=baseline,trials=trials,
                chosen=best,packet=ready.hex(),audit=audit),dict(trials=times,total=t.elapsed(start))


if __name__=="__main__":
    output,clock=run(*(Path(z).read_bytes() for z in sys.argv[2:4]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,indent=2,sort_keys=True),file=out)
    print(json.dumps(output,sort_keys=True,indent=2))
