"""Independent full-information labels on the old archive. They never enter slot selection."""
from collections import Counter
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import sys

from . import placement as m,transport as f

p,w,t,check,clock=m.p,m.w,m.t,m.check,m.clock
HERE=m.HERE


def requests(slots):
    return [(w.CACHED,v,src,k,donor,0 if k==w.VOID else slots[k],0)
            for v,(src,k,donor) in enumerate(t.prior.schedule(),1)]


def material(repo):
    raw=(HERE/"selection.json").read_bytes()
    previous=json.loads(raw)
    check(previous["files"]==m.files())
    blocks,workers,slots=t.dataset(repo)
    chosen=dict(files=m.files(),**m.controls(slots))
    check(previous==json.loads(json.dumps(chosen)))
    batch=t.changes(workers,slots,(0,1,2))
    old=json.loads((t.live.HERE/"results.json").read_bytes())
    check(t.root(batch)==old["digest"])
    return blocks,workers,slots,batch,previous,sha256(raw).hexdigest()


def charges(workers,batch):
    weights=Counter()
    for i,fee in batch:
        weights[i]+=fee
    check(set(weights)==set(p.IDS) and min(weights.values())>0)
    original=p.route(0)[3]
    sets=set(original[1:])|{frozenset({i}) for i in p.IDS}
    fees={}
    for group in sets:
        for src in range(3):
            data=[0]*w.SIZE
            for i in group:
                data=w.add(data,workers[i].bases[src])
            fees[group,src]=t.live.fee(data)
    cumulative={g:sum(fees[g,j] for j in range(3)) for g in sets}
    db={i:cumulative[original[i]]-cumulative[frozenset({i})] for i in p.IDS}
    dw={i:sum(weights[j] for j in original[i] if j!=i) for i in p.IDS}
    rows={}
    for mask in (*p.MASKS,f.STAR):
        _,kids,paths,groups=f.tree(mask)
        cold=sum(cumulative[g] for g in groups[1:])
        edits=sum(weights[i]*len(paths[i]) for i in p.IDS)
        move=2*m.MOVE if mask else 0
        omitted=p.skipped(mask) if mask!=f.STAR else frozenset(range(1,12))
        if mask:
            check(rows[0]["base"]-cold==sum(db[j] for j in omitted))
            check(rows[0]["edits"]-edits==sum(dw[j] for j in omitted))
        rank=2*len(omitted)
        baseline=rows.get(0,dict(base=cold,edits=edits))
        lower=baseline["base"]-cold-move
        warm=baseline["edits"]-edits-move
        gain=lower+warm+move
        check(edits<=baseline["edits"])
        rows[mask]=dict(base=cold,edits=edits,transfer=move,net=gain,arbitrary_minimum=lower,
                        warm=warm,rank=rank,fanout=max(map(len,kids)),
                        maximum_price_per_rank=str(Fraction(gain,rank)) if rank else None)
    return rows,fees


def compare(rows,controls):
    table=[]
    optimum={}
    masks=set()
    for d in m.LIMITS:
        for q in m.RANKS:
            legal=[k for k in p.MASKS if rows[k]["rank"]<=q and rows[k]["fanout"]<=d]
            selected=controls["table"][str(d)][q]
            check(selected in legal)
            best=min(legal,key=lambda k:(-rows[k]["net"],k.bit_count(),k))
            optimum[d,q]=best
            chosen=rows[selected]
            regret=rows[best]["net"]-chosen["net"]
            check(regret>=0)
            table.append([d,q,len(legal),selected,best,chosen["net"],rows[best]["net"],regret])
            masks.update((selected,best))
    arbitrary=[rows[k]["arbitrary_minimum"] for k in p.MASKS[1:]]
    earned=[rows[k]["net"] for k in p.MASKS[1:]]
    return dict(cases=len(table),exact=sum(not row[-1] for row in table),maximum_gap=max(r[-1] for r in table),
                optimum_masks=len(set(optimum.values())),distinct=len(masks),old=rows[0],
                controls={k:rows[k] for k in sorted(masks)},star=rows[f.STAR],
                positive=sum(v>0 for v in earned),uniform=sum(v>0 for v in arbitrary),
                range_uniform=[min(arbitrary),max(arbitrary)],all=t.root(rows),
                columns=["fanout","rank","feasible","roster","best","net","best_net","gap"],
                grid=table)


def archive(rows):
    star=json.loads((m.old.HERE/"results.json").read_bytes())["probe"]["protocol"]["full"]["star"]
    prior=json.loads((t.live.HERE/"results.json").read_bytes())
    check(rows[f.STAR]["base"]==star and rows[f.STAR]["edits"]==prior["observed_single_hops"])
    check(rows[0]["base"]==prior["paths"]["original"]["bytes"]["cold"] and
          rows[0]["edits"]==prior["paths"]["original"]["bytes"]["edits"])


def run(repo):
    start=clock.now()
    _,workers,_,batch,selected,stamp=material(repo)
    prep=clock.timing(start)
    tick=clock.now()
    rows,_=charges(workers,batch)
    archive(rows)
    result=compare(rows,selected)
    return dict(selection=stamp,**result),dict(material=prep,evaluate=clock.timing(tick),total=clock.timing(start))


if __name__=="__main__":
    t.s.m.p.emit(*run(Path(sys.argv[2])),Path(sys.argv[1]))
