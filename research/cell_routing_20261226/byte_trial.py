"""Fixed public splits. Raw text and generated requests never enter the report."""
from collections import defaultdict
from hashlib import sha256
import json
from math import fsum
from pathlib import Path
import sys

from byte_cell import PAIRS,generate,loss,merge,remove,score,train,wire
from massive_capture import PANEL,TEXT
from massive_panel import LANG,body,flatten,require

ROOT=Path(__file__).resolve().parent
SIZES=(22,44,89,178)
GROUPS=("seen","new")


def read(path):
    def fixed(fp,pin):
        b=fp.read_bytes()
        require(sha256(b).hexdigest()==pin,"pinned source")
        return json.loads(b)
    panel=fixed(ROOT/"massive_panel.json",PANEL)
    texts=fixed(path,TEXT)
    rows=flatten(panel)
    flags=iter(panel["normalized"])
    samples=defaultdict(list)
    for (split,source,language,label),text in zip(rows,texts,strict=True):
        samples[split].append((source,language,panel["owners"][label],
                              split=="test" and next(flags)=="1",text))
    require(next(flags,None) is None and len(samples["test"])==2320 and
            tuple(panel["locales"])==LANG and len(panel["domains"])==18,"panel")
    return panel["domains"],samples


def cells(training,size):
    bins=[[] for _ in range(4)]
    for _,language,_,_,text in training:
        if len(bins[language])<size:
            bins[language].append(text)
    require(all(len(b)==size for b in bins),"cell count")
    return list(map(train,bins))


def groups(data):
    for name in GROUPS:
        yield name,[r for r in data if (r[1]<4)==(name=="seen")]


def report(rows):
    require(len(rows)>0,"nonempty")
    symbols=sum(r["symbols"] for _,r in rows)
    average={k:fsum(r["bits"][k] for _,r in rows)/symbols for k in rows[0][1]["bits"]}
    result=dict(rows=len(rows),symbols=symbols,bits_per_symbol=average)
    if "routed" in average:
        routes=[sum(r["routes"][j] for _,r in rows) for j in range(6)]
        require(sum(routes)==symbols,"dispatch count")
        changes=sum(r["switches"] for _,r in rows)
        by_source=defaultdict(list)
        for src,r in rows:
            by_source[src].append(r["bits"]["fixed"]-r["bits"]["routed"])
        signs=[fsum(rr) for rr in by_source.values()]
        result.update(switches=changes,pairs=routes,wins=sum(x>0 for x in signs),
                      losses=sum(x<0 for x in signs),ties=sum(x==0 for x in signs),
                      pass_route=average["routed"]<average["fixed"] and
                      average["routed"]<=average["full"]+.05)
    return result


def paired(data):
    return {filtering:{g:report([(r[0],r[-1]) for r in rows if filtering=="all" or not r[3]])
                       for g,rows in groups(data)} for filtering in ("all","clean")}


def transfer(domains,samples):
    history=[]
    held=[]
    for i,name in enumerate(domains):
        training=[r[4] for r in samples["train"] if r[2]!=i]
        table=train(training)
        subset=[(*r[:4],loss(r[4],table)) for r in samples["test"] if r[2]==i]
        held.extend(subset)
        history.append(dict(domain=name,training=len(training),test=paired(subset)))
    require(len(held)==2320,"domain coverage")
    summary=paired(held)
    for mode in summary:
        for g,totals in summary[mode].items():
            parts=[entry["test"][mode][g]["bits_per_symbol"] for entry in history]
            count=sum(x["full"]<=x["zero"] for x in parts)
            a=totals["bits_per_symbol"]
            totals.update(noninferior=count,pass_domain=a["full"]<a["zero"] and count*4>=3*len(parts))
    return dict(overall=summary,domains=history)


def run(path):
    domains,samples=read(path)
    training=samples["train"]
    corpus=[r[-1] for r in training]
    scales={}
    for n in SIZES:
        shards=cells(training,n)
        table=merge(shards)
        measured=[(*r[:4],loss(r[4],table)) for r in samples["test"]]
        scales[str(n)]=paired(measured)
    require(table==train(corpus),"central equivalence")
    without=[]
    for j,cell in enumerate(shards):
        smaller=remove(table,cell)
        require(smaller==train([r[4] for r in training if r[1]!=j]),"partial removal")
        without.append(wire(smaller)["sha256"])
    empty=table
    for cell in shards:
        empty=remove(empty,cell)
    require(empty=={},"full removal")
    paired_tables={p:merge([shards[i] for i in p]) for p in PAIRS}
    dev=[fsum(score(paired_tables[p],r[4]) for r in samples["dev"]) for p in PAIRS]
    fixed=min(zip(dev,PAIRS,strict=True))[1]
    routed=paired([(*r[:4],loss(r[4],table,shards,paired_tables,fixed)) for r in samples["test"]])
    held=transfer(domains,samples)
    gates={}
    for mode in routed:
        by_group={}
        for g,result in routed[mode].items():
            points=[scales[str(n)][mode][g]["bits_per_symbol"]["full"] for n in SIZES]
            require(points[-1]==result["bits_per_symbol"]["full"],"scale mismatch")
            by_group[g]=dict(transfer=held["overall"][mode][g]["pass_domain"],
                             routing=result["pass_route"],decreasing=all(x>y for x,y in zip(points,points[1:])))
        gates[mode]={k:all(x[k] for x in by_group.values()) for k in by_group["seen"]}
    return dict(panel=PANEL,source=TEXT,shards=list(map(wire,shards)),merged=wire(table),
                omit=without,vacant=wire(empty),pair_order=PAIRS,dev_bits=dev,fixed=fixed,
                scales=scales,routing=routed,domains=held,draws=generate(table,corpus),gates=gates)


if __name__=="__main__":
    sys.stdout.buffer.write(body(run(Path(sys.argv[1])))+b"\n")
