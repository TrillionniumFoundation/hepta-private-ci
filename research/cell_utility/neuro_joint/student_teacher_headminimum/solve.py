"""Cut generation and integer reconstruction. No model quality inference from solver status."""
import json
from pathlib import Path
import sys

from . import core as c

m,b,x,check=c.m,c.b,c.x,c.check
LIMIT=512


def analyze(cases,mode):
    keys,blocks,matrix=c.task(cases,mode)
    known=json.loads((b.HERE/"linear.json").read_bytes())[mode]["hidden"]
    upper=[0]*c.N
    for i,w in known["head"]:
        upper[i]=w
    check(x.accepts(upper,keys))
    cuts=c.initial(matrix)
    start=len(cuts)
    solved=False
    steps=[]
    for _ in range(LIMIT):
        support=c.cover(cuts)
        steps.append([support.bit_count(),len(cuts)])
        if support.bit_count()==sum(bool(t) for t in upper):
            solved=True
            break
        evidence=c.witness(matrix,support)
        if evidence is None:
            candidate=c.fit(keys,blocks,matrix,support,mode)
            if candidate is not None:
                upper=candidate
                solved=True
            break
        mask,proof=evidence
        check(mask not in cuts)
        cuts[mask]=proof
        cuts=c.compact(cuts)
    support=c.cover(cuts)
    check(x.accepts(upper,keys))
    head=[[i,w] for i,w in enumerate(upper) if w]
    check(len(head)>=support.bit_count())
    return dict(keys=len(keys),mandatory=len(matrix),start=start,iterations=len(steps),
                trace=m.root(steps),solved=solved and len(head)==support.bit_count(),
                lower=support.bit_count(),candidate=list(c.indices(support)),head=head,
                cuts=[[list(c.indices(mask)),certificate] for mask,certificate in cuts.items()])


def run(repo):
    start=m.a.tick()
    data=b.groups(repo)
    prepare=m.a.elapsed(start)
    tick=m.a.tick()
    reports={mode:analyze(data,mode) for mode in m.MODES}
    return reports,dict(setup=prepare,solve=m.a.elapsed(tick),total=m.a.elapsed(start))


if __name__=="__main__":
    check(len(sys.argv)==3)
    m.p.emit(*run(Path(sys.argv[2])),Path(sys.argv[1]))
