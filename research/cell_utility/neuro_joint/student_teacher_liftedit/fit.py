"""Fit the public finite-law edits only. No sampled trial or hidden target is read."""
from pathlib import Path
import sys

from . import sparse
from ..student_teacher_liftfresh import public as p
from prefix import root

s=sparse.s
a,check=s.a,s.check
HERE=Path(__file__).parent


def edits(heads):
    start=a.tick()
    examples,system,proof=s.build()
    caps={k:v["available_hits"] for k,v in proof["counts"].items()}
    times=dict(constraints=a.elapsed(start))
    rows={}
    for name in s.NAMES:
        prior=heads[name]
        initial=s.measure(examples,prior)
        stamp=a.tick()
        patch,search=sparse.search(system,prior)
        times[name]=a.elapsed(stamp)
        new=s.changed(prior,patch)
        outcome=s.measure(examples,new)
        check(outcome["hits"]==caps)
        rows[name]=dict(before=root(prior),after=root(new),delta=sorted(patch.items()),search=search,
                        baseline=initial,rescored=outcome)
    times["solve_and_verify"]=a.elapsed(start)
    return dict(width=s.WIDTH,limit=s.BOUND,scale=s.Q,proof=proof,edits=rows),times


def run(repo):
    begin=a.tick()
    heads,*_=p.build(repo)
    restore=a.elapsed(begin)
    receipt,times=edits(heads)
    times.update(restore=restore,total=a.elapsed(begin))
    return receipt,times


if __name__=="__main__":
    p.emit(*run(Path(sys.argv[2])),Path(sys.argv[1]))
