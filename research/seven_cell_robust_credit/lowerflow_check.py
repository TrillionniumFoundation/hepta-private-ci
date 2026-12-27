"""Replay every accepted bound using directed dyadic intervals and no floating evaluation of accepted C and R."""
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from splitrisk_offer import G,GRID,N,S,ZERO,check,inputs,packed,panel
from lowerflow_offer import FRESH,box,certify,choose,observe
from splitrisk_support import witnesses

BITS = 160
W = 1<<BITS
ONE = 1<<42
STEP = W>>17
HERE = Path(__file__).resolve().parent


def div(n,d,upper):
    return -((-n)//d) if upper else n//d


def mix(v,t,upper):
    return div(t*v[0]+(ONE-t)*v[1],ONE,upper)


def rounded(z):
    q,r = divmod(z,STEP)
    return q+int(2*r>STEP or (2*r==STEP and q%2))


def exact(row,x):
    r,p,q,d,v,prior,gamma = row
    prob = [a*S+b*c for a,b,c in zip(q,d,x,strict=True)]
    reward = [(a*S+b*c)*(W//ONE) for a,b,c in zip(r,p,x,strict=True)]
    check(0<=min(prob)<=max(prob)<=ONE and gamma in (-1,1))
    def bound(upper):
        state = [i*(W//1024) for i in v]
        for _ in range(10):
            z = [mix(state,t,upper) for t in prob]
            check(max(map(abs,z))<=W)
            state = [value+div(y*(5*W+gamma*y),8*W,upper)
                     for y,value in zip(z,reward,strict=True)]
        return mix(state,prior*S,upper)
    lo,hi = bound(False),bound(True)
    check(lo<=hi and rounded(lo)==rounded(hi))
    return rounded(lo),hi-lo


def extract(data,i,j):
    vectors = [tuple(int(z*1024) for z in v[i,0,j]) for v in data[:5]]
    return (*vectors,int(data[5][i,0,j,0]*1024),int(data[6][i,0,0,0]*8))


def replay():
    original = json.loads((HERE/"lowerflow_cpu.json").read_bytes())["result"]
    check(original["seed"]==FRESH and original["n"]==N)
    records = []
    old = inputs(N,FRESH,0,3)
    seen = []
    names = ("history","current","present_only","empirical_protected")
    unique = {k:set() for k in names}
    changed = set()
    total = 0
    widest = 0
    identity = sha256()
    old_losses,_ = witnesses(N,FRESH,0)
    for g in range(G):
        visible = [inputs(N,FRESH,g,s) for s in (0,1)]
        seen.append(observe(*visible))
        fresh = inputs(N,FRESH,g,2)
        limits = [certify(box(seen,0)),certify(box(seen[-1:],-1 if g else 0)),certify(box(seen,None))]
        out = {}
        actions = [choose(v) for v in limits]
        scores = [panel(v,False).sum(2) for v in visible]
        x,y = [v-v[:,ZERO:ZERO+1] for v in scores]
        actions.append(choose(np.where(limits[0]>0,np.minimum(x,y),0)))
        limits.append(limits[0])
        identity.update(packed(np.stack(actions)))
        changed.update(int(i) for i in np.where((actions[0]!=ZERO)&(actions[1]==ZERO))[0])
        for name,lower,action in zip(names,limits,actions,strict=True):
            active = [int(i) for i in np.flatnonzero(action!=ZERO)]
            unique[name].update(active)
            prev = original["rows"][g]["arms"][name]
            floor = sum(int(lower[i,action[i]]) for i in active)
            check(len(active)==prev["changed"] and floor==prev["bound"])
            record = dict(actions=len(active),minimum_bound=min((int(lower[i,action[i]]) for i in active),default=None))
            for label,data in (("fresh",fresh),("retention",old)):
                values = []
                slack = []
                for i in active:
                    point = action[i]
                    x = tuple(map(int,GRID[point]))
                    for j in range(32):
                        row = extract(data,i,j)
                        actual,w0 = exact(row,x)
                        ref,w1 = exact(row,(0,0))
                        total += 2
                        widest = max(widest,w0,w1)
                        values.append(actual-ref)
                        slack.append(actual-ref-int(lower[i,point]))
                check(sum(values)==prev[label]["gain"])
                check(sum(x<0 for x in values)==prev[label]["sample_losses"])
                if label=="fresh" or name!="present_only":
                    check(all(x>0 for x in values) and all(y>=0 for y in slack))
                record[label] = dict(count=len(values),minimum=min(values,default=None),
                                     minimum_slack=min(slack,default=None),gain=sum(values))
            record["possible_retention_loss"] = sum(int(old_losses[i,action[i]]>0) for i in active)
            check(not record["possible_retention_loss"] or name=="present_only")
            out[name] = record
        records.append(out)
    return dict(bits=BITS,width=widest,evaluations=total,unique={k:len(v) for k,v in unique.items()},
                new_access=len(changed),decision_digest=identity.hexdigest(),rows=records)


if __name__=="__main__":
    print(json.dumps(replay(),sort_keys=True))
