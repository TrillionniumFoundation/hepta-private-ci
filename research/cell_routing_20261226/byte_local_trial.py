"""Grouped comparisons. Preserves the fixed source and deduplication masks."""
from collections import defaultdict
import json
from math import fsum
from pathlib import Path
import sys

from byte_cell import merge,train
from byte_local import sample,score
from byte_mix import Head
from byte_mix_trial import MODES,paired
from byte_sixth_input import SIXTH
from byte_trial import GROUPS,ROOT,SIZES,cells,groups,read
from massive_capture import PANEL
from massive_data import checked
from massive_panel import LANG,body,digest,require

HISTORY="8a2c779b225a9f773ec4bd1523e434a52d81bb8d374f357160cb2945191f76dd"
DIFFICULT=LANG[4:8]


def sixth(path):
    panel=checked(ROOT/"massive_panel.json",PANEL)
    meta=checked(ROOT/"massive_h.json",SIXTH)["sixth"]
    words=checked(path,meta["text"])
    require(len(words)==meta["count"]==2900 and digest(words)==meta["text"],"fresh")
    ys=[(str(i),l,panel["owners"][k])
        for i,k in meta["selection"] for l in range(len(LANG))]
    return [(*p,flag=="1",text) for p,flag,text in zip(ys,meta["normalized"],words,strict=True)]


def wins(batch,control):
    changes=defaultdict(list)
    for source,_,_,_,r in batch:
        changes[source].append(r["bits"][control]-r["bits"]["p"])
    nets=[fsum(parts) for parts in changes.values()]
    return [sum(d>0 for d in nets),sum(d==0 for d in nets),sum(d<0 for d in nets)]


def overview(rows):
    report=paired(rows,langs=True)
    for mode in MODES:
        data=rows if mode=="all" else [r for r in rows if not r[3]]
        subsets=dict(groups(data))
        subsets.update({name:[r for r in data if r[1]==j] for j,name in enumerate(LANG)})
        report[mode]["wins"]={k:{control:wins(v,control) for control in ("a","m")}
                                for k,v in subsets.items()}
    return report


def gates(results,scales):
    out={}
    for mode in MODES:
        langs=results[mode]["languages"]
        difficult={}
        transfer={}
        tolerance={}
        for name,record in langs.items():
            r=record["rate"]
            if name in DIFFICULT:
                difficult[name]=r["p"]<min(r["u"],r["m"])
                transfer[name]=r["p"]<r["a"]
            else:
                tolerance[name]=r["p"]<=r["m"]+.02
        trends={}
        for group in GROUPS:
            sequence=[scales[str(n)][mode][group]["rate"]["p"] for n in SIZES]
            trends[group]=all(a>b for a,b in zip(sequence,sequence[1:]))
        out[mode]=dict(hard=difficult,tolerance=tolerance,quality=all(difficult.values()) and
                       all(tolerance.values()),transfer=transfer,moves=all(transfer.values()),
                       decreasing=trends)
    return out


def run(path,fresh):
    previous=checked(ROOT/"byte_mix_report.json",HISTORY)
    names,data=read(path)
    panels=dict(first=data["test"],sixth=sixth(fresh))
    require(len(set(row[0] for row in panels["first"]+panels["sixth"]))==522,"distinct sources")
    gaps=[]
    def measure(head,examples):
        found=[(*r[:4],score(r[-1],head)) for r in examples]
        gaps.extend(r[4]["gap"] for r in found)
        return found
    sizes={k:{} for k in panels}
    for n in SIZES:
        head=Head(merge(cells(data["train"],n)))
        for name,examples in panels.items():
            found=measure(head,examples)
            sizes[name][str(n)]=overview(found) if n==SIZES[-1] else paired(found,("m","p","a"))
            for mode in MODES:
                for group in GROUPS:
                    if name=="first":
                        value=previous["scales"][str(n)][mode][group]["rate"]["mix"]
                        require(sizes[name][str(n)][mode][group]["rate"]["m"]==value,"history")
                    if n!=SIZES[0]:
                        ref=sizes[name][str(SIZES[0])][mode][group]["rate"]["a"]
                        require(sizes[name][str(n)][mode][group]["rate"]["a"]==ref,"without training")
        print("scale",n,file=sys.stderr,flush=True)
    domains={}
    all_rows=[]
    for i,name in enumerate(names):
        unseen=Head(train([r[4] for r in data["train"] if r[2]!=i]))
        rows=measure(unseen,[r for r in panels["first"] if r[2]==i])
        all_rows.extend(rows)
        domains[name]=paired(rows,("m","p","a","u"))
    held=overview(all_rows)
    require(len(all_rows)==2320,"coverage")
    for mode in MODES:
        for group in GROUPS:
            prev=previous["domains"]["overall"][mode][group]["rate"]["mix"]
            require(held[mode][group]["rate"]["m"]==prev,"same domain inputs")
    draws=sample(head,[r[4] for r in data["train"]])
    verdict={k:gates(v[str(SIZES[-1])],v) for k,v in sizes.items()}
    decision={k:all(part[k] for res in verdict.values() for part in res.values())
              for k in ("quality","moves")}
    decision["curve"]=all(all(part["decreasing"].values()) for res in verdict.values()
                          for part in res.values())
    decision["draws"]=draws["finished"]>=462 and draws["decoded"]==draws["finished"] and \
                      draws["distinct_novel"]>=440
    return dict(history=HISTORY,sixth=SIXTH,by_size=sizes,held=held,domains=domains,
                decision=decision,panels=verdict,draws=draws,strings=len(gaps),max_gap=max(gaps))


if __name__=="__main__":
    sys.stdout.buffer.write(body(run(*map(Path,sys.argv[1:3])))+b"\n")
