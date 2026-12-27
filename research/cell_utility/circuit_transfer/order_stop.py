"""Unmasked tool streams with a real terminal target. No gold length at prediction time."""
from collections import Counter,defaultdict
from itertools import product
from pathlib import Path
import sys
import order_prompt as u

check = u.check
STOP = ""
ARMS = tuple(product((0,1,2,4),(0,1),(1,4)))
MAIN = "4/1/1"


def key(history,depth):
    if not depth:
        return ()
    return ((None,) if len(history)<depth else ())+history[-depth:]


def lessons(r,lag):
    check(len(r.previous)==len(r.target)>=2 and STOP not in r.target)
    for i,y in enumerate((*r.target,STOP)):
        yield (r.target[:i],r.previous[i-1] if lag and i else r.cues,y)


def fit(rows,lag):
    count = Counter()
    for r in rows:
        for prev,cue,y in lessons(r,lag):
            for k in range(5):
                part = key(prev,k)
                for x in (cue,None):
                    count[k,part,x,y] += 1
    return count


def reader(c):
    stats = defaultdict(Counter)
    for (d,h,q,y),n in c.items():
        stats[d,h,q][y] += n
    table = {k:(u.most(v),sum(v.values())) for k,v in stats.items()}

    def choose(prev,cue,arm):
        depth,features,limit = arm
        for k in range(depth,-1,-1):
            h = key(prev,k)
            for x in ((cue,None) if features else (None,)):
                v = table.get((k,h,x))
                if v and (v[1]>=limit or k==0 and x is None):
                    return v[0]
        raise ValueError("untrained")
    return choose


def generate(predict,cue,arm,limit):
    prev = ()
    for i in range(limit+1):
        y = predict(prev,cue,arm)
        if y==STOP:
            return prev,True
        if i<limit:
            prev += (y,)
    return prev,False


def open_loop(test,predict,arm,limit):
    v = [0]*9
    for r in test:
        seq,ended = generate(predict,r.cues,arm,limit)
        scores = u.hits(r.target,seq)
        # A forced truncation never receives exact sequence, bag or length credit.
        if not ended:
            scores[1] = scores[2] = scores[7] = 0
        v = u.tc.reduce_rows((v,[*scores,int(ended)]))
    return v


def observed(test,predict,arm,lag):
    row = [0]*5
    for r in test:
        for prev,cue,y in lessons(r,lag):
            value = predict(prev,cue,arm)
            for i,n in enumerate((y!=STOP,y!=STOP and value==y,y==STOP,y==STOP and value==STOP,
                                  y!=STOP and value==STOP)):
                row[i] += n
    return row


def run(rows,split,h):
    a,b = set(split[0]),set(split[2])
    train = [r for r in rows if r.group in a and r.owner!=h]
    test = [r for r in rows if r.group in b and r.owner==h]
    limit = max(len(r.target) for r in train)
    versions = []
    for lag in (False,True):
        parts = [fit([r for r in train if r.owner==j],lag) for j in range(4) if j!=h]
        all_counts = sum(parts,Counter())
        check(all_counts==fit(train,lag))
        for i,part in enumerate(parts):
            q = all_counts.copy()
            q.subtract(part)
            check(min(q.values(),default=0)>=0 and +q==sum(parts[:i]+parts[i+1:],Counter()))
        versions.append(reader(all_counts))
    scores = {}
    for arm in ARMS:
        v = open_loop(test,versions[0],arm,limit)
        frozen = observed(test,versions[0],arm,False)
        updated = observed(test,versions[1],arm,True)
        check(frozen[0]==v[5] and updated[0]==v[5] and frozen[2]==updated[2]==v[0])
        if not arm[1]:
            check(frozen==updated)
        scores["/".join(map(str,arm))] = dict(autonomous=v,first=frozen,lag=updated)
    return dict(limit=limit,scores=scores)


def aggregate(folds):
    result = {}
    for d in ("airline","retail",*u.tc.td.TOPICS,"combined"):
        panels = [v["scores"] for k,v in folds.items() if d=="combined" or k.split("/")[0]==d]
        result[d] = {a:{k:u.tc.reduce_rows(p[a][k] for p in panels) for k in panels[0][a]}
                     for a in panels[0]}
    return result


def report(archive,tele):
    out = {}
    for tag,rows,split in u.recordset(archive,tele):
        for h,name in enumerate(u.NAMES):
            out[tag+"/"+name] = run(rows,split,h)
    return dict(folds=out,summary=aggregate(out),live=False)


if __name__=="__main__":
    print(u.tc.wire(report(*map(Path,sys.argv[1:]))),end="")
