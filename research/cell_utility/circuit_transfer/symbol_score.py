"""Score sealed CT readouts on the four exposed public solo configurations."""
from fractions import Fraction as F
from itertools import permutations
import json
from pathlib import Path
from types import SimpleNamespace
import sys

import numpy as np

import symbolic_tape as tape
import symbol_fit as fit
from symbol_fit import check,f,HERE

LEVELS = (1,4)
SINGLES = (1,2,4,8)
MINUS = (14,13,11,7)
PANELS = (("ordinary","no-user"),("ordinary","no-user-op"),
          ("workflow","no-user"),("workflow","no-user-op"))


def panel(test,models):
    results = {}
    for fold,(topic,target) in enumerate((a,b) for a in f.td.TOPICS for b in f.e.TARGETS):
        groups,rows = tape.evaluation(test,topic,target)
        metric = f.es.task_weights(SimpleNamespace(cluster=groups),[r.step for r in rows])
        truth = np.asarray([v.event.name for v in rows])
        for bands in LEVELS:
            baseline = None
            for mask in range(15,0,-1):
                key = "%d/%d/%d"%(fold,bands,mask)
                labels,mapping,q = models[fold,bands,mask]
                x = f.select(f.design(rows,mapping),"CT")
                check(len(x) and x.shape[1]==257 and x.min()>=0 and x.max()<=1 and
                      np.abs(q).max()<=8*2**24,"exact binary64 product")
                y = (x.astype(float)@q.astype(float)).argmax(axis=1)
                check(np.array_equal(y[::91],(x[::91]@q).argmax(axis=1)),"score")
                pred = np.asarray(labels)[y]
                ok = truth==pred
                if mask==15:
                    baseline = ok
                results[key] = [str(metric(ok)),int(ok.sum()),int((baseline&~ok).sum()),
                                int((ok&~baseline).sum()),len(ok)]
    return results


def report(panels):
    def row(fold,bands,mask):
        entries = [p["result"]["%d/%d/%d"%(fold,bands,mask)] for p in panels]
        return [sum(F(item[0]) for item in entries)/4]+[sum(item[i] for item in entries)
                                                       for i in range(1,5)]
    summary = {}
    for bands in LEVELS:
        groups = []
        for fold in range(6):
            scores = {m:row(fold,bands,m) for m in range(1,16)}
            stats = {m:s[0] for m,s in scores.items()}
            check(all(v[1]+v[2]-v[3]==scores[15][1] for v in scores.values()),"delta")
            ranks,paths = [],[]
            for size in range(1,5):
                vals = [v for m,v in stats.items() if m.bit_count()==size]
                ranks.append(str(sum(vals)/len(vals)))
            for seq in permutations(SINGLES):
                steps = [stats[sum(seq[:i])] for i in range(1,5)]
                paths.append([b-a for a,b in zip(steps,steps[1:])])
            missing = [m for m in SINGLES+MINUS if stats[m]>=stats[15]]
            groups.append(dict(wins=not missing,miss=missing,levels=ranks,
                               monotone=sum(all(x>=0 for x in a) for a in paths),
                               drops=[sum(a[j]<0 for a in paths) for j in range(3)],
                               full=scores[15][1:],minus=[scores[m][1:4] for m in MINUS],
                               changed=[str(stats[15]-stats[m]) for m in MINUS],
                               best_single=str(max(stats[m] for m in SINGLES))))
        summary[str(32*bands)] = groups
    return dict(summary=summary,passed=all(k["wins"] for k in summary["128"]))


def run(folder):
    records,models = fit.bind(*fit.load(folder/"pub80a"))
    check(json.loads((HERE/"symbol_lock.json").read_bytes())==records,"sealed")
    panels = []
    train = tape.read(folder/"pub80a")
    for code,pair in zip("abcd",PANELS,strict=True):
        test = tape.read(folder/("pub80"+code))
        check((test["domain"],test["mode"])==pair and test["groups"]==train["groups"]
              and test["split"]==train["split"],"comparison panel")
        panels.append(dict(corpus=tape.identify(test),result=panel(test,models)))
    return dict(panels=panels,**report(panels),production=False)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,separators=(",",":")))
