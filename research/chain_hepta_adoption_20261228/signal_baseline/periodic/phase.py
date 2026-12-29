"""Exact componentwise lower envelopes over all independent per-person phase choices."""
from pathlib import Path
import json
from fractions import Fraction as F
from statistics import mean

R=Path(__file__).resolve().parent


def inspect(name):
    trials=json.loads((R/(name+'_positions.json')).read_bytes())
    people=range(1,2*len(trials)+1)
    classes=range(1,(19 if name=='sports'else 12)+1)
    success={(i,c):[0]*5 for i in people for c in classes}
    n={(i,c):0 for i in people for c in classes}
    for t in trials:
        for i,c,slot,*counts in t['counts']:
            n[i,c]+=sum(counts)
            for phase,bit in enumerate([1 if slot==j else 2 for j in range(4)]+[4]):
                success[i,c][phase]+=sum(k for j,k in enumerate(counts) if j&bit)
    pcs=[]
    for i in people:
        scores=[F(sum(success[i,c][d] for c in classes),sum(n[i,c]for c in classes)) for d in range(5)]
        pcs.append((min(scores[:4]),scores[4]))
    # Within a fixed class each summand may be minimized by a separate person's phase.
    cls=[]
    for c in classes:
        total=sum(n[i,c]for i in people)
        cls.append((F(sum(min(success[i,c][:4])for i in people),total),
                    F(sum(success[i,c][4] for i in people),total)))
    averages=[mean(t)for t in zip(*pcs)]
    weak=[min(t)for t in zip(*pcs)]
    recall=[min(t)for t in zip(*cls)]
    return dict(configurations=4**len(pcs),macro=list(map(str,averages)),weakest=list(map(str,weak)),
                minimum_recall=list(map(str,recall)),pass_all=averages[0]>averages[1] and weak[0]>=weak[1] and recall[0]>=recall[1],
                any_person_down=[i for i,(a,b) in enumerate(pcs,1)if a<b],
                any_class_down=[i for i,(a,b) in enumerate(cls,1)if a<b])


if __name__=='__main__':
    print(json.dumps({name:inspect(name)for name in ('motion','sports')},sort_keys=True,indent=1))
