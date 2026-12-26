"""Post-hoc decomposition on the four old streams, using the already verified feature transcript."""
from collections import Counter
from decimal import Decimal,localcontext
import json
from pathlib import Path
import sys

from numpy.random import PCG64
from branch_menu import Guard
from overlap import Q,WORD
from prune import Forest,LOCK,Mixer,SCALE,error
from sense_prepare import HERE,check,digest
from station_fit import ARMS
from station_data import START,basis
from traffic_policy import WIRE
from transfer_policy import DETAIL
from transfer_stream import DEV,NEW,members
from transfer_tree import key,radius
from year_clock import outcome

MODES = (*DEV,*NEW)


def log_scaled(wealth):
    m,e = wealth
    return (Decimal(m)/WORD).ln()+e*Decimal(2).ln()


def events(meta,x,item,file):
    check(meta==item["meta"] and digest(file)==item["trial"]["issued"] and
          digest(file.with_suffix(".choices"))==item["trial"]["detail"],"prior transcript")
    step = list(WIRE.iter_unpack(file.read_bytes()))
    controls = list(DETAIL.iter_unpack(file.with_suffix(".choices").read_bytes()))
    s = basis(x[:START])
    cut = len(x)*2//5
    j = ARMS.index(item["trial"]["parent"])
    g = [0]+[outcome(x[i-1],x[i],x[i+1],s)[2] for i in range(1,len(x)-1)]
    for t,(line,detail) in enumerate(zip(step,controls,strict=True),START):
        d = abs(x[t-1]-x[t-2])
        votes = tuple(line[0]>>i&1 for i in range(8))
        cell = key(d,s,votes,g[t-2])
        b = votes[j]
        if t==cut-1:
            continue
        if t<cut:
            yield (cell,b),None,g[t],None
        else:
            check(detail[0]==radius(d,s) and b==line[2],"pre-issue information")
            yield (cell,b),detail[0],g[t],detail[2]


def run(records,api,q):
    model = Forest(api,q)
    draws = PCG64(122626)
    pending = None
    x = Counter()
    funded = {k:Guard() for k in ("mix","half","stale","pure")}
    initial = None
    for event,span,g,keep in records:
        if span is None:
            model.add(event,g)
            continue
        if initial is None:
            initial = model.wealth()
        old = pending[0] if pending else None
        b = event[1]
        p,L,R = model.propose(event,old,span)
        stale = model.predict(event)
        coin = int(draws.random_raw())&(SCALE-1)
        want = dict(mix=int(coin<p),half=int(p>SCALE//2),stale=int(coin<stale),pure=int(p>SCALE//2 or p==SCALE//2 and b))
        actual = {k:funded[k].issue(b,a) for k,a in want.items()}
        if pending:
            check(abs(pending[1]+64)<=span,"prior support")
            model.add(old,pending[1])
            for a in funded.values():
                a.mature(pending[1])
        ideal = model.predict(event)
        exposure = max(960*(max(L,R)-p),1088*(p-min(L,R)))
        bound = exposure+1088*16
        check(error(model.n)<16/SCALE and (ideal-p)*g<=bound+16*abs(g),"delay charge")
        x.update(n=1,parent=b*g,keep=keep*g,orders=int(p!=stale),reversed=int(L>R),
                 spread=abs(L-R),unresolved=exposure,delay_bound=bound,delay=(ideal-p)*g,
                 target=(p-SCALE*b)*g,rounding=(p-SCALE*want["mix"])*g,
                 veto=(want["mix"]-actual["mix"])*g,prior=(stale-SCALE*b)*g)
        for k,a in actual.items():
            x[k] += (a-b)*g
            x[k+"_changed"] += a!=b
        pending = event,g
    model.add(*pending)
    for k,a in funded.items():
        a.mature(pending[1])
        check(not a.last and a.paid==x[k] and a.low>=-4096,"receipt")
        x[k+"_blocks"] = a.blocks
    check(SCALE*(x["mix"]+x["veto"])+x["rounding"]==x["target"],"decomposition")
    with localcontext() as ctx:
        ctx.prec = 55
        potential = q*(log_scaled(model.wealth())-log_scaled(initial))
        slack = Decimal(5*model.n+6*69)/WORD
        upper = potential-q*(1-slack).ln()
        allowance = Decimal(x["target"]+x["delay_bound"])/SCALE
        check(potential+q*(1-slack).ln()<=allowance,"potential lower endpoint")
        x["ceiling_checked"] = int(upper<=allowance)
        x["potential_micro"] = round(potential*1000000)
    return x


def study(mode,repo,folder,api):
    check(mode in MODES,"previously scored")
    src = HERE/f"transfer_stream_{mode}.json"
    report = json.loads((HERE/f"transfer_judge_{mode}.json").read_bytes())
    check(digest(src)==report["source"],"accepted transcript")
    rows = []
    total = {q:Counter() for q in Q}
    old = json.loads(src.read_bytes())["rows"]
    for i,((meta,x),item) in enumerate(zip(members(mode,repo),old,strict=True)):
        records = list(events(meta,x,item,folder/str(i)))
        row = {}
        for q in Q:
            t = run(records,api,q)
            check(t["parent"]==report["series"][i]["scores"]["parent"]["net"] and
                  t["keep"]==report["series"][i]["scores"]["keep"]["net"],"paired")
            total[q].update(t)
            row[q] = dict(t)
        rows.append(dict(name=meta["label"],values=row))
    return dict(mode=mode,source=digest(src),totals=total,rows=rows,code=digest(Path(__file__)),
                tree=digest(HERE/"prune.py"),lock=LOCK,scale=SCALE)


if __name__=="__main__":
    api = Mixer(Path(sys.argv[4]),Path(sys.argv[5]))
    try:
        print(json.dumps(study(sys.argv[1],Path(sys.argv[2]),Path(sys.argv[3]),api),
                         sort_keys=True,indent=2))
    finally:
        api.close()
