"""Sequential test: feed the previous inferred Q38 matrix back into the next child.
The finite environmental schedule is not an input to any policy.
"""
from hashlib import sha256
from pathlib import Path
import json,sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import local_eval as e
b=e.b
need=e.need
CYCLES=[(5,6),(1,4),(0,3,2),(2,6),(),(2,6),(0,2,3),(1,4),(5,6),()]


def updated(truth,cycle):
    child=list(truth)
    for i,j in zip(cycle,cycle[1:]+cycle[:1]):child[i]=truth[j]
    return tuple(child)


def parent_from_rows(rows):
    perm=[]
    for p in range(7):
        y=b.replay_integer(rows,p)
        need(y.count(b.Q)==1 and y.count(0)==19 and y.index(b.Q)<7,'Q38 permutation')
        perm.append(y.index(b.Q))
    need(len(set(perm))==7,'permutation')
    return tuple(perm)


def exercise(wrong):
    active=e.v1.rows_for(e.PARENT)
    truth=e.PARENT
    history=[]
    touched=kept=0
    totals=dict(inherit=0,frozen_parent=0,fresh=0)
    for n,cycle in enumerate(CYCLES):
        truth=updated(truth,cycle)
        parent=parent_from_rows(active)
        location=1+((n*3+2)%7) if wrong else 0
        inherited=e.execute(parent,truth,'guard',1,location)
        frozen=e.execute(e.PARENT,truth,'guard',1,location)
        fresh=e.execute(None,truth,'fresh',1,location)
        need(inherited.mapping()==frozen.mapping()==fresh.mapping()==truth,'recovery')
        need(parent_from_rows(inherited.hia_rows())==truth,'integer readback')
        old=active
        active=inherited.hia_rows()
        delta=[(j,row) for j,row in enumerate(active) if row!=old[j]]
        need(len(delta)==len(cycle),'minimal edits')
        touched+=len(delta)
        kept+=7-len(delta)
        counts=dict(inherit=inherited.calls,frozen_parent=frozen.calls,fresh=fresh.calls)
        for method,cost in counts.items():totals[method]+=cost
        history.append(dict(generation=n+1,cycle=cycle,flip=location,physical_queries=counts,
                 parent=parent,posterior=inherited.mapping(),delta=delta,answers=inherited.history,
                 fallback_after=inherited.fallback_at))
    need(truth==e.PARENT==parent_from_rows(active),'closed cycle')
    return dict(total=totals,kept=kept,replaced=touched,path=history)


def main():
    e.verify()
    return dict(program_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),service_actions=0,
        initial_rows=e.v1.rows_for(e.PARENT),honest=exercise(False),one_flip_per_generation=exercise(True))


if __name__=='__main__':
    print(json.dumps(main(),sort_keys=True,indent=1))
