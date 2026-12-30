"""Finite process-interruption model. No Office calls or external data."""
import json
from itertools import product


def require(ok,msg):
    if not ok:
        raise ValueError(msg)


# A: 0 active, 1 delete requested with file, 2 file removed but unacknowledged, 3 closed.
# B: 0 active, 1 withdrawal requested, 2 closed.
def next_write(pair):
    a,b=pair
    if pair in ((0,0),(3,2)):
        return pair
    if b==0:
        return a,1
    if a<3:
        return a+1,b
    return a,2


def recover(pair):
    trace=[pair]
    while True:
        current=trace[-1]
        new=next_write(current)
        if new==current:
            break
        require(sum(new)==sum(current)+1 and all(m<=n for m,n in zip(current,new)),'nonmonotone')
        trace.append(new)
    return trace


def main():
    paths={}
    suffixes=0
    unilateral=[]
    hidden=[]
    for x in product(range(4),range(3)):
        seq=recover(x)
        require(seq[-1]==((0,0) if x==(0,0) else (3,2)),'bad endpoint')
        for i,state in enumerate(seq):
            require(recover(state)==seq[i:],'not restartable')
            suffixes+=1
        paths['%d,%d'%x]=seq
        if (x[0]==3)!=(x[1]==2):
            unilateral.append(x)
            require(seq[-1]==(3,2),'post-commit unilateral rollback')
        if x!=(0,0):
            for rollback in ((0,x[1]),(x[0],0)):
                if rollback!=x and recover(rollback)[-1]==(0,0):
                    hidden.append([x,rollback])
    require(len(unilateral)==5 and len(hidden)==5,'state space')
    require(next_write((0,1))==(1,1) and recover((0,0))==[(0,0)],'counterexample')
    print(json.dumps(dict(abstract=True,states=len(paths),paths=paths,stable_suffixes=suffixes,
        max_writes=max(len(x)-1 for x in paths.values()),unilateral_from_closed=unilateral,
        last_remaining_signal_lost=hidden,dual_rollback_detected=False),sort_keys=True,separators=(',',':')))


if __name__=='__main__':
    main()
