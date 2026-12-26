"""Independent formulas for the eight ordinary tasks and an information-order check."""
from collections import Counter
from hashlib import sha256
from itertools import product
from pathlib import Path
import json
import sys

from agentd_hia import PIN
from withheld_supervise import expected


def pure(y):
    a,b,c,d,e = y
    first = int(a==b==1)
    proposal = int(a and (b or c))
    last = int(first or (proposal and d))
    actions = [1,0,a,0,first,proposal,first,last]
    scores = [int(x==z) for x,z in zip(actions,(a,a,b,b,c,d,d,e),strict=True)]
    pair = [[a,0,scores[2],scores[3],first,first,scores[4]],
            [proposal,first,scores[5],scores[6],last-first,last,scores[7]]]
    return dict(adopted=[first,last-first],rounds=pair,recovered=[first,last],
                counts=dict(commit=5,scored=8,acknowledged=8,reopened=1,evaluate=2,
                            predict=2+2*first+last-first,recover=last),
                scores=scores,actions=actions)


def validate(p):
    data = p.read_bytes()
    audit = json.loads(data)
    if audit["package"]!=PIN:
        raise ValueError("module package")
    labels = list(product(range(2),repeat=5))
    summary = Counter()
    decisions = Counter()
    paths = []
    for y,row in zip(labels,audit["records"],strict=True):
        truth = pure(y)
        if truth["counts"]["recover"]==0:
            del truth["counts"]["recover"]
        if row!=truth:
            raise ValueError("closed form")
        summary.update(row["counts"])
        decisions["".join(map(str,row["adopted"]))] += 1
        path,_ = expected(y)
        paths.append(path)
    tests = 0
    slots = [0,2,4,5,7]
    for i,y in enumerate(labels):
        for j,z in enumerate(labels[:i]):
            t = next(x for x in range(5) if y[x]!=z[x])
            def prefix(k):
                rows = paths[k]
                cut = next(m for m,(a,f,_) in enumerate(rows) if a=="case" and f[:2]==(2,slots[t]))
                return rows[:cut],rows[cut][:2]
            if prefix(i)!=prefix(j):
                raise ValueError("premature response")
            tests += 1
    return dict(files=len(paths),pairs=tests,counts=summary,decisions=decisions,
                digest=sha256(data).hexdigest(),code=sha256(Path(__file__).read_bytes()).hexdigest())


if __name__=="__main__":
    print(json.dumps(validate(Path(sys.argv[1])),sort_keys=True,indent=2))
