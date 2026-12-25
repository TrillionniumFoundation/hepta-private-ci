"""Independent integer event-tree enumeration. No floats in the optimality witness."""
from fractions import Fraction
import json
from math import log

P = (64,36)
SENSOR = ((91,9),(9,91))
SERVICE = ((95,90,55,50),(55,50,95,90))
DENOMINATOR = 1000*100**6


def terminal(x,c,y):
    return max(140,350+210*(c!=y)-sum(a*b for a,b in zip(x,(79,7,9,30))))


def oracle(epoch=None, locked=False, initial=0, prior=P, sensor=SENSOR, cost=terminal, first_branches=None):
    """epoch in 0,1,2,None for no, fixed-after-one/two or adaptive review."""
    calls = 0
    def solve(py,pr,x,c,h,read,change):
        nonlocal calls
        calls += 1
        candidates = []
        if read or epoch in (None,0):
            commit = sum(py[y]*cost(x,c,y) for y in (0,1))*sum(pr)*100**h
            candidates.append((commit,["commit"]))
        due = not read and epoch in (1,2) and 4-h==epoch
        if h and not due:
            for m,d in enumerate(x):
                if d == 2:
                    continue
                outcomes = []
                for ok in (False,True):
                    r = [a*(q[m] if ok else 100-q[m]) for a,q in zip(pr,SERVICE)]
                    nxt = [v+int(ok and j==m) for j,v in enumerate(x)]
                    outcomes.append(solve(py,r,nxt,c,h-1,read,False))
                if h==4 and first_branches is not None:
                    first_branches[m] = [q[0] for q in outcomes]
                candidates.append((sum(q[0] for q in outcomes),["packet",m,*[q[1] for q in outcomes]]))
        if (not read and h in (2,3)) and (epoch is None or due):
            branches = []
            for s in (0,1):
                y = [a*f[s] for a,f in zip(py,sensor)]
                branches.append(solve(y,pr,x,c,h-1,True,True))
            candidates.append((sum(q[0] for q in branches),["read",*[q[1] for q in branches]]))
        if change and h>0 and not locked:
            v,tree = solve(py,pr,[0]*4,1-c,h-1,True,False)
            candidates.append((100*v,["reset",1-c,tree]))
        return min(candidates,key=lambda q:q[0])
    value,policy = solve(prior,[50,50],[0]*4,initial,4,False,False)
    return dict(numerator=value,denominator=DENOMINATOR,
                moment=str(Fraction(value,DENOMINATOR)),
                ce=-.5*log(value/DENOMINATOR),visited=calls,policy=policy)


def report():
    values = {name:oracle(epoch) for name,epoch in
              [("pure",0),("always_1",1),("always_2",2),("adaptive",None)]}
    values["locked"] = oracle(locked=True)
    values["alternative_initial"] = oracle(initial=1)
    return values


if __name__ == "__main__":
    print(json.dumps(report(),separators=(",",":")))
