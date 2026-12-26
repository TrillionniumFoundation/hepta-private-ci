"""Closed counting formula and nonanticipation checks, including extra paired observations."""
from collections import Counter
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys

from agentd_hia import PIN
from withheld_supervise import expected


def solve(y):
    a,b,c,*fresh,d,e = y
    k = len(fresh)
    h = sum(fresh)
    first = a*b
    plus = a+first+first*c+h
    minus = 1-a+(1-a)*(1-b)+1-b+(1-first)*(1-c)+k-h
    read_count = 1+a+first+k
    abstain_count = 4-a-first+k
    proposal = int(plus*abstain_count>minus*read_count)
    change = int(proposal!=first and proposal==d)
    last = proposal if change else first
    actions = [1,0,a,0,first]+[1,0]*k+[proposal,first,last]
    answers = [a,a,b,b,c]+[x for z in fresh for x in (z,z)]+[d,d,e]
    values = [int(u==v) for u,v in zip(actions,answers,strict=True)]
    decisions = [[a,0,values[2],values[3],first,first,values[4]],
                 [proposal,first,values[-3],values[-2],change,last,values[-1]]]
    totals = dict(commit=5+k,scored=8+2*k,acknowledged=8+2*k,reopened=1,evaluate=2,
                  predict=2+2*first+change)
    if first+change:
        totals["recover"] = first+change
    return dict(adopted=[first,change],rounds=decisions,recovered=[first,last],scores=values,
                actions=actions,counts=totals)


def verify(data,labels):
    content = json.loads(data)
    if content["package"]!=PIN:
        raise ValueError("package")
    cases = Counter()
    totals = Counter()
    prefix = {}
    comparisons = 0
    score = [0,0]
    uses = Counter()
    for y,row in zip(labels,content["records"],strict=True):
        k = len(y)-5
        if row!=solve(y):
            raise ValueError("counting formula")
        trace,design = expected(y)
        if any(row[n]!=v for n,v in design.items()):
            raise ValueError("expected path")
        for j,i in enumerate([0,2,4]+[8+2*w for w in range(k)]+[5,7]):
            cut = next(m for m,(a,f,_) in enumerate(trace) if a=="case" and f[:2]==(2,i))
            sent = (trace[:cut],trace[cut][:2])
            key = k,tuple(y[:j])
            if key in prefix:
                earlier = prefix[key]
                if earlier!=sent:
                    raise ValueError("premature output")
                comparisons += 1
            else:
                prefix[key] = sent
        cases["".join(map(str,row["adopted"]))] += 1
        uses["".join(map(str,row["recovered"]))] += 1
        totals.update(row["counts"])
        for j in range(2):
            score[j] += row["rounds"][j][-1]
    return dict(n=sum(cases.values()),history=cases,actions=uses,correct=score,totals=totals,
                comparisons=comparisons,sha256=sha256(data).hexdigest())


def sequence(index):
    if index=="limits":
        return [[1,1,r]+[0]*k+[0,0] for r in range(2) for k in range(4)]
    if index not in ("0","1","2","3"):
        raise ValueError("length")
    return list(product(range(2),repeat=5+int(index)))


if __name__=="__main__":
    results = {}
    for i in sys.argv[1:]:
        f = Path("withheld_grid"+("" if i=="0" else i)+".json")
        results[i] = verify(f.read_bytes(),sequence(i))
    print(json.dumps(results,sort_keys=True,indent=2))
