"""Score held-out tasks with the fixed source and adaptation locks."""
from fractions import Fraction as Q
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys

import reuse as r
from reuse import l,check,lf,st,TOPICS,METHODS,SIZES

ALL = ("origin",)+METHODS


def on_panel(data,t,j,a,b,base,weights):
    raw = l.evaluate_input(data,t,j,a,2)
    new = l.evaluate_input(data,t,j,b,2)
    check((raw[2]==new[2]).all(),"episodes")
    score = {"origin":r.evaluate(raw,base,"fresh")}
    for k in METHODS:
        score[k] = r.evaluate(new,weights[k],k)
    audit = sha256()
    for k in ALL:
        audit.update(score[k].pop().encode("ascii"))
    _,y,lens = new
    return dict(episodes=len(lens),rows=len(y),tools=int((y>0).sum()),
                old_absent=int((raw[1]>=len(a.names)).sum()),absent=int((y>=len(b.names)).sum()),
                score=score,digest=audit.hexdigest())


def summary(items):
    result = {}
    for n in SIZES:
        blocks = {}
        for t,i in product(TOPICS,(0,1)):
            key = r.key(t,i)
            rows = [items[f"{key}/{n}/{p}"] for p in "abcd"]
            blocks[key] = {k:str(sum(Q(row["score"][k][0]) for row in rows)/4) for k in ALL}
        scores = {k:str(sum(Q(row[k]) for row in blocks.values())/6) for k in ALL}
        contrasts = {}
        for k,refs in (("hidden",("fresh","frozen","random","raw","warm")),("skip",("raw","fresh"))):
            for other in refs:
                ds = [Q(v[k])-Q(v[other]) for v in blocks.values()]
                contrasts[k+"-"+other] = [sum(d>0 for d in ds),sum(d==0 for d in ds),
                                            str(sum(ds)/6),str(min(ds))]
        passed = all(all(Q(v["hidden"])>=Q(v[j]) for v in blocks.values()) and
                     Q(scores["hidden"])>Q(scores[j]) for j in ("fresh","frozen"))
        subset = [v for k,v in items.items() if k.split("/")[2]==str(n)]
        totals = {k:sum(v[k] for v in subset) for k in ("episodes","rows","tools","old_absent","absent")}
        counts = {k:[sum(v["score"][k][j] for v in subset) for j in range(1,4)] for k in ALL}
        result[str(n)] = dict(blocks=blocks,means=scores,contrasts=contrasts,passed=passed,
                              totals=totals,counts=counts)
    return result


def run(folder):
    tape = r.load_public(folder/"pub80a")
    panels = {k:st.read(folder/("pub80"+k)) for k in "abcd"}
    old = json.loads((l.HERE/"symbol_score.json").read_bytes())
    for v,p in zip(panels.values(),old["panels"],strict=True):
        check(st.identify(v)==p["corpus"],"test material")
    first,second = r.locks()
    items = {}
    for t,i in product(TOPICS,(0,1)):
        a,base = r.parent(tape,t,i,first)
        for size in SIZES:
            key = f"{r.key(t,i)}/{size}"
            b = r.source(tape,t,1-i,size)
            init = r.transfer(a,b,base)
            weights = {}
            for k in METHODS:
                spec = second[key]["paths"][k]
                value = r.fit(b,k,spec["chosen"],init)
                check(lf.stamp(value)==spec["weights"],"adapted hash")
                weights[k] = value
            for tag,data in panels.items():
                items[key+"/"+tag] = on_panel(data,t,1-i,a,b,base,weights)
        check(lf.stamp(base)==first[r.key(t,i)]["weights"],"origin changed")
    result = summary(items)
    return dict(items=items,summary=result,passed=result["128"]["passed"],production=False)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,separators=(",",":")))
