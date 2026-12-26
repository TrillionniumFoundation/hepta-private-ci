"""Replay every cached edit while remapping the same household processes."""
from collections import Counter,defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys
import zlib

from . import live as l,bounds as b
from ..student_teacher_treecert import measure as prior
from prefix import root

d,w,check=l.d,l.w,l.check
clock,ref=prior.clock,prior.ref
HERE=Path(__file__).parent
NAMES=("original","slots","shuffle","history","restore")
FILES=("PLAN.md","__init__.py","dynamic.py","live.py","test_live.py","bounds.py","test_bounds.py",
       "run.py","test_run.py","../student_teacher_treecert/charges.json",
       "../student_teacher_treecert/results.json","../student_teacher_treecert/measure.py")


def identity():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def fee(values):
    raw=w.GRAM.pack(*values)
    return 2*w.HEADER.size+min(len(raw),len(zlib.compress(raw,1)))


def required(order,owner):
    """The logical edge set in the old topology. Each pair is parent, child (physical ids)."""
    indexed=(0,*order)
    if not owner:
        targets=range(1,len(indexed))
    else:
        targets=[]
        leaf=indexed.index(owner)
        while leaf:
            targets.append(leaf)
            leaf=w.parent(leaf)
    return {(indexed[w.parent(i)],indexed[i]) for i in targets}


def cycle(active,slots,timings):
    costs=[]
    answers=[]
    for i,event in enumerate(prior.schedule(),start=1):
        src,k,donor=event
        owner=0 if k==w.VOID else slots[k]
        kind="base" if not owner else "withdraw" if donor==w.VOID else "swap"
        stats=ref.timed(timings,kind,active.read,i,event,owner)
        if owner:
            costs.append((owner,fee(stats)))
            stats=w.add(base,stats)
        else:
            base=stats
        _,_,payload=prior.unpack(stats)
        answers.append(sha256(payload).hexdigest())
    check(len(costs)==648 and len(answers)==651)
    return costs,answers


def transaction(blocks,slots):
    stamp=clock.now()
    public=b.by_weight(Counter(slots))
    candidate=b.shuffled()
    active=l.Live(blocks)
    timing=dict(boot=clock.timing(stamp))
    answers=[]
    choices=[]
    try:
        for name in NAMES:
            stamp=clock.now()
            control={}
            if name!="original":
                order={"slots":public,"shuffle":candidate,"history":b.by_weight(load),
                       "restore":d.ORIGINAL}[name]
                ref.timed(control,"remap",active.move,order)
            choices.append(active.route)
            costs,values=cycle(active,slots,control)
            if name=="original":
                batch=costs
                load=Counter()
                for owner,amount in batch:
                    load[owner]+=amount
            else:
                check(batch==costs and values==answers[0])
            answers.append(values)
            timing[name]=dict(parts=control,whole=clock.timing(stamp))
        stamp=clock.now()
        logs,peers=active.finish()
        timing["finish"]=clock.timing(stamp)
        timing["worker_cpu"]=peers
    except BaseException:
        active.abort()
        raise
    return (choices,batch,load,logs,answers),timing


def account(epoch,order,slots,logs,costs):
    seen=defaultdict(dict)
    for physical,sequence in logs.items():
        check(len(sequence)==len(NAMES))
        for op,version,other,down,size in sequence[epoch]:
            check(size>=w.HEADER.size)
            seen[op,version][physical,other]=seen[op,version].get((physical,other),[])+[size]
    def audit(op,version,owner):
        edges=required(order,owner)
        expected=edges|{(x,y) for y,x in edges}
        items=seen.pop((op,version))
        check(set(items)==expected and all(len(v)==1 for v in items.values()))
        if owner:
            check(len({items[i,j][0] for j,i in edges})==1)
        return sum(v[0] for v in items.values()),len(items),max(v[0] for v in items.values())
    totals=Counter()
    variable=[]
    for version,(_,slot,donor) in enumerate(prior.schedule(),start=1):
        owner=0 if slot==w.VOID else slots[slot]
        count,frames,largest=audit(w.CACHED,version,owner)
        totals["frames"]+=frames
        totals["max_frame"]=max(totals["max_frame"],largest)
        if owner:
            who,unit=costs[len(variable)]
            check(who==owner and unit*b.depth(order.index(owner)+1)==count)
            variable.append(count)
            totals["withdraw" if donor==w.VOID else "swap"]+=count
        else:
            totals["cold"]+=count
    totals["edits"]=sum(variable)
    totals["data"]=totals["edits"]+totals["cold"]
    if epoch<len(NAMES)-1:
        size,frames,peak=audit(d.MOVE,epoch+1,0)
        check(size==w.DEVICES*(2*w.HEADER.size+w.DEVICES) and frames==2*w.DEVICES)
        check(peak==w.HEADER.size+w.DEVICES)
        totals["switch_out"]=size
    else:
        items=seen.pop((0,0))
        check(set(items)==required(order,0) and all(v==[w.HEADER.size] for v in items.values()))
        totals["stop"]=w.DEVICES*w.HEADER.size
    check(not seen)
    return totals,variable


def summary(choices,batch,load,logs):
    check(len(choices)==len(NAMES) and choices[0]==choices[-1]==d.ORIGINAL)
    check(set(load)==set(d.ORIGINAL))
    weights={i:sum(cost for k,cost in batch if i==k) for i in d.ORIGINAL}
    check(load==weights)
    stats={}
    slots=[k for k,v in batch[:216:3]]
    check(len(slots)==72 and set(slots)==set(d.ORIGINAL))
    strongest=b.cost(load,b.by_weight(load))
    baseline=json.loads((HERE/"../student_teacher_treecert/charges.json").read_bytes())["groups"]["cache"]
    for epoch,(name,order) in enumerate(zip(NAMES,choices,strict=True)):
        row,prices=account(epoch,order,slots,logs,batch)
        check(b.cost(weights,order)==row["edits"]>=strongest)
        if not epoch:
            reference=prices
            initial=row
            for section,key in (("all","data"),("edits","edits"),("base","cold"),
                                ("withdraw","withdraw"),("swap","swap")):
                check(row[key]==baseline[section]["bytes"])
        after=2*initial["switch_out"] if name not in ("original","restore") else 0
        row["with_return"]=row["data"]+after
        entry=dict(bytes=dict(row),order=root(order),prices=root(prices),
                   regret_on_edits=row["edits"]-strongest)
        if after:
            saving=[old-new for old,new in zip(reference,prices,strict=True)]
            entry["shift"]=b.drift(saving,row["cold"]-initial["cold"],after)
        stats[name]=entry
    check(stats["history"]["regret_on_edits"]==0)
    check(initial["data"]==row["data"] and prices==reference)
    return dict(paths=stats,uniform_edits=b.random_order(weights),optimal_edits=strongest,
                observed_single_hops=sum(weights.values()),digest=root(batch),
                links_open=l.COUNT*(l.COUNT-1)//2,links_used=w.DEVICES,bootstrap_bytes=159858)


def run(repo):
    files=identity()
    start=clock.now()
    (blocks,slots,_,expected),ledger,t=prior.prepare(repo)
    original=json.loads((HERE/"../student_teacher_treecert/results.json").read_bytes())
    check(ledger==original["inputs"])
    (choices,batch,load,logs,answers),time=transaction(blocks,slots)
    check(all(output==[k for k,v in expected] for output in answers))
    stamp=clock.now()
    report=summary(choices,batch,load,logs)
    check(files==identity())
    return dict(files=files,versions=len(answers)*len(expected),outcomes=root(answers),**report),dict(
           preparation=t,transaction=time,checks=clock.timing(stamp),total=clock.timing(start))


if __name__=="__main__":
    prior.s.s.m.p.emit(*run(Path(sys.argv[2])),Path(sys.argv[1]))
