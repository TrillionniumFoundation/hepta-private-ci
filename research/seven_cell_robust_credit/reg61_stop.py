"""Finite-horizon cost of collecting more triples before seeing the query. No outcomes sampled."""
from hashlib import sha256
from math import comb
from pathlib import Path
import sys

from lineage_source import check,digest,wire
from reg59_trial import M,Q,load,model,nearest

END=64
PRICES=range(15,20)
NORM=56*Q**2
TOTAL=2*128**(END+1)*NORM
SCALE=10**15


def report(a,b=TOTAL):
    return nearest(a*SCALE,b)


def branch(n,i,j):
    k=n-i-j
    return 50**i*18**j*60**k,56**i*24**j*48**k


def children(i,j):
    return ((i+1,j),(i,j+1),(i,j))


def cost(n,d,s,table,step,read):
    prior=nearest(M*d,d+s)
    held=0
    flip=0
    for index,(fd,fs,yd,ys) in enumerate(table):
        p=read(step(prior,index),index)
        check(p<=Q)
        a=fd*((56-yd)*p*p+yd*(Q-p)**2)
        b=fs*((56-ys)*p*p+ys*(Q-p)**2)
        held+=d*a+s*b
        flip+=d*b+s*a
    return held*128**(END-n),flip*128**(END-n)


def solve(step,read):
    model_rows=model()
    future={}
    policy={}
    loss={}
    fixed={}
    total_rows=0
    for n in range(END,-1,-1):
        here={}
        fixed[n]=[0,0]
        for i in range(n+1):
            for j in range(n-i+1):
                d,s=branch(n,i,j)
                stop,swapped=cost(n,d,s,model_rows,step,read)
                loss[n,i,j]=(stop,swapped)
                total_rows+=1
                for h,t in enumerate((stop,swapped)):
                    fixed[n][h]+=comb(n,i)*comb(n-i,j)*t
                mass=(d+s)*128**(END+1-n)*NORM
                act=[]
                for ix,p in enumerate(PRICES):
                    if n<END:
                        child=sum(future[state][ix] for state in children(i,j))
                        buy=child+3*(mass>>p)
                        act.append(int(buy<stop))
                    else:
                        act.append(0)
                here[i,j]=[sum(future[state][ix] for state in children(i,j))+3*(mass>>p)
                           if act[ix] else stop for ix,p in enumerate(PRICES)]
                policy[n,i,j]=act
        future=here
    check(total_rows==comb(END+3,3))
    policies=[]
    for ix,p in enumerate(PRICES):
        reach={(0,0):1}
        by_depth=[]
        errors=other=paid=0
        mass_at_risk=0
        side_cost=[0,0]
        for n in range(END+1):
            upcoming={}
            leave=0
            for (i,j),freq in reach.items():
                if policy[n,i,j][ix]:
                    for next_key in children(i,j):
                        upcoming[next_key]=upcoming.get(next_key,0)+freq
                else:
                    d,s=branch(n,i,j)
                    unit=128**(END+1-n)*NORM
                    mass=(d+s)*unit*freq
                    err,flip=loss[n,i,j]
                    errors+=freq*err
                    other+=freq*flip
                    paid+=3*n*mass
                    side_cost[0]+=3*n*d*unit*freq
                    side_cost[1]+=3*n*s*unit*freq
                    leave+=mass
            by_depth.append(leave)
            mass_at_risk+=leave
            reach=upcoming
        check(not reach and mass_at_risk==TOTAL)
        check(paid==sum(side_cost) and paid%(1<<p)==0)
        value=errors+(paid>>p)
        check(value==future[0,0][ix])
        target,best=min((z[0]+3*n*(TOTAL>>p),n) for n,z in fixed.items())
        check(value<=target<=fixed[0][0])
        policies.append(dict(power=p,fixed_n=best,fixed_cost=report(target),reset=report(fixed[0][0]),
                             labels=report(paid),by_regime=[report(2*q) for q in side_cost],
                             cost=report(value),error=report(errors),opposite=report(other+(paid>>p)),
                             saving=report(target-value),common=report(3*(TOTAL>>p)),
                             tail=[max(t for t,v in enumerate(by_depth) if v),report(by_depth[-1])],
                             exits=[report(x) for x in by_depth],proof=digest([value,errors,other,paid,by_depth])))
    return dict(horizon=END,prices=policies,states=total_rows,scale=SCALE,
                flags=digest([[*k,v] for k,v in sorted(policy.items())]),
                curves=[[n,report(x),report(y)] for n,(x,y) in sorted(fixed.items())])


if __name__=="__main__":
    owned,step,read=load(Path(sys.argv[1]))
    check(owned)
    sys.stdout.buffer.write(wire(solve(step,read)))
