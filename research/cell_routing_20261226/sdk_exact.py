"""Independent exact minimizers for a stream with four output tools and an eight-column basis."""
from fractions import Fraction as F
from hashlib import sha256
import random
import sys

import numpy as np

from sdk_student import body,demos,direct,need,points,setup,tasks
from sdk_cost import edit


def solve(lhs,rhs):
    # Fraction-free elimination with positive leading minors of the regularized Gram.
    width = len(lhs)
    k = len(rhs[0])
    aug = [list(map(int,a))+list(map(int,b)) for a,b in zip(lhs,rhs)]
    old = 1
    for j in range(width):
        pivot = aug[j][j]
        need(pivot>0,"positive minor")
        for i in range(j+1,width):
            scale = aug[i][j]
            for t in range(j+1,width+k):
                value = pivot*aug[i][t]-scale*aug[j][t]
                aug[i][t],r = divmod(value,old)
                need(r==0,"exact elimination")
            aug[i][j] = 0
        old = pivot
    theta = [[F(0)]*k for _ in range(width)]
    for j in range(width-1,-1,-1):
        for t in range(k):
            theta[j][t] = (F(aug[j][width+t])-
                           sum(aug[j][a]*theta[a][t] for a in range(j+1,width)))/aug[j][j]
    for j in range(width):
        for t in range(k):
            need(sum(int(lhs[j][a])*theta[a][t] for a in range(width))==int(rhs[j][t]),"exact fit")
    return theta

def exact(prefix):
    x,y = points(prefix,demos([0,1]))
    a,_ = points(prefix,list(tasks("familiar"))+list(tasks("compose")))
    live = np.flatnonzero(x.any(axis=0))
    need(len(live)==8,"support")
    targets = [np.flatnonzero(row[live]).tolist() for row in a]
    order = list(range(80))
    shuffle = order.copy()
    random.Random(626).shuffle(shuffle)
    states = [(1,order),(-1,order[::2]),(-1,order[1::2]),(1,order[::-1]),(-1,shuffle)]
    active = [False]*80
    p,w = .25*np.eye(x.shape[1]),np.zeros((x.shape[1],4))
    steps = comparisons = 0
    minimum = F(1)
    ties = []
    stats = {"direct":0,"rank_one":0}
    trace = sha256()
    for sign,seq in states:
        for idx in seq:
            steps += 1
            need(active[idx]==(sign==-1),"state")
            active[idx] = sign==1
            p,w,_ = edit(p,w,x[idx],y[idx],sign)
            reduced = x[active][:,live].astype(np.int64)
            lhs = reduced.T@reduced+4*np.eye(len(live),dtype=np.int64)
            rhs = reduced.T@y[active].astype(np.int64)
            gold = solve(lhs,rhs)
            predictions = {"rank_one":a@w,"direct":a@direct(x[active],y[active])}
            choices = []
            for i,row in enumerate(targets):
                out = []
                for j in range(4):
                    score = sum(gold[k][j] for k in row)
                    margin = abs(score-F(1,2))
                    comparisons += 1
                    if not margin:
                        ties.append([steps,sign,idx,i,j])
                    else:
                        minimum = min(minimum,margin)
                    label = score>=F(1,2)
                    for kind,z in predictions.items():
                        actual = z[i,j]
                        mismatch = bool(actual>=.5)!=label
                        stats[kind] += int(mismatch)
                        need(not mismatch or not margin,"off-boundary error")
                        need((np.rint(2**24*actual)>=2**23)==label,"Q24 rounding")
                    out.append(2 if not margin else int(label))
                choices.append(out)
            trace.update(body([idx,sign,choices]))
    need(not any(active),"empty")
    return dict(steps=steps,comparisons=comparisons,margin=str(minimum),ties=ties,flips=stats,
                q24_errors=0,digest=trace.hexdigest())


if __name__=="__main__":
    print(body(exact(setup(sys.argv[1])[1])).decode())
