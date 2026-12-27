"""Replace the task-root lookup with a local, identity-blind opening-word memory."""
from collections import Counter,defaultdict
from pathlib import Path
import json
import sys

import order_feedback as f

u,check = f.u,f.check
THRESHOLDS = ((1,1),(3,4),(2,3),(1,2),(0,1))


def retrieve(q,items):
    # items have only the normalized first user word set and a completed demonstration
    if not q:
        return (),(),0,1
    labels = Counter()
    ties = []
    num,den = 0,1
    for i,(x,y) in enumerate(items):
        a,b = len(x&q),len(x|q)
        if a==0 or a*den<num*b:
            continue
        if a*den>num*b:
            num,den = a,b
            labels.clear()
            ties.clear()
        labels[y] += 1
        ties.append(i)
    return u.most(labels),tuple(ties),num,den


def slot():
    return {str(a)+"/"+str(b):[0]*12 for a,b in THRESHOLDS}


def score(train,test):
    rows = defaultdict(list)
    for r in test:
        rows[r.number].append(r)
    history = []
    data = {"new":slot(),"repeat":slot()}
    for tick,batch in sorted(rows.items()):
        check(all(r.number<tick for r in history))
        predictor = f.make(f.fit(train+history))
        memory = [(r.words,r.target) for r in history]
        previous = {r.group for r in history}
        for r in batch:
            seq,ok = predictor(r.cues)[1]
            old = ok and seq==r.target
            chosen,ties,x,y = retrieve(r.words,memory)
            # Root information enters only here, for stratification and evaluation.
            panel = data["repeat" if r.group in previous else "new"]
            linked = {history[i].group for i in ties}
            for a,b in THRESHOLDS:
                fire = bool(ties) and x*b>=y*a
                hit = chosen==r.target if fire else old
                matched = fire and r.group in linked
                stats = (1,old,fire,matched,fire and not matched,matched and len(linked)>1,
                         hit,hit and not old,old and not hit,fire and chosen!=seq,
                         fire and hit and not matched,fire and not matched and old and not hit)
                counts = panel[str(a)+"/"+str(b)]
                for j,n in enumerate(stats):
                    counts[j] += int(n)
        history.extend(batch)
    return data


def summary(folds):
    data = {}
    for g in ("new","repeat","total"):
        v = {}
        for name in slot():
            row = u.tc.reduce_rows(x[name] for h in folds.values() for k,x in h.items() if k==g or g=="total")
            n,old,fire,match,cross,mixed,hit,gain,loss,change,other_ok,other_bad = row
            check(fire==match+cross and mixed<=match and gain+loss<=change<=fire<=n)
            check(hit==old+gain-loss and other_ok+other_bad<=cross)
            check(g!="new" or not match)
            v[name] = row
        data[g] = v
    return data


def report(archive,tele):
    source = json.loads((u.HERE/"order_feedback.json").read_bytes())["folds"]
    results = {}
    for name,rows,split in u.recordset(archive,tele):
        for h,teacher in enumerate(u.NAMES):
            train = [r for r in rows if r.group in split[0] and r.owner!=h]
            test = [r for r in rows if r.group in split[2] and r.owner==h]
            label = name+"/"+teacher
            results[label] = score(train,test)
            baseline = f.combine([source[label]])
            for g,table in results[label].items():
                for vals in table.values():
                    check(vals[:2]==baseline[g]["path/all"][:2])
    return dict(folds=results,summary=summary(results),live=False)


if __name__=="__main__":
    print(u.tc.wire(report(*map(Path,sys.argv[1:]))),end="")
