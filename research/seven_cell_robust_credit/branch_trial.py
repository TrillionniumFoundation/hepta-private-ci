"""Exploratory comparison, restricted to previously reported records."""
from collections import Counter
import json
from pathlib import Path
import sys

from branch_parent import Preserving
from station_fit import ARMS
from branching import Program,LOCK
from branch_menu import Policy,context
from pending import Span
from sense_prepare import HERE,digest,check
from station_data import START,basis
from traffic_stream import sources
from traffic_policy import WIRE
from year_clock import outcome

CASES = {"root":((),1088),"vote":((0,),1088),"motion":((1,),1088),
         "pair":((0,1),1088),"joint":((0,1,2),1088),"move_first":((1,0,2),1088),
         "free":((0,1,2),0),"state":((2,1,0),1088),"high":((0,1,2),4352)}


EXTRA = {
    "keep": ((1,0,2),1088,0,False),"keep_full": ((1,0,2),1088,0,True),
    "keep_paid": ((1,0,2),1088,1088,False),"keep_full_paid": ((1,0,2),1088,1088,True),
    "keep_motion": ((1,),1088,1088,False),"keep_flat": ((),1088,1088,False),
    "keep_free": ((1,0,2),0,0,False),"keep_double": ((1,0,2),1088,2176,False)}


def run(mode,repo,orders,kernel,span):
    note = HERE/f"traffic_stream_{mode}.json"
    refs = json.loads(note.read_bytes())["rows"]
    estimates = json.loads((HERE/f"traffic_judge_{mode}.json").read_bytes())
    check(estimates["trial"]==digest(note),"frozen")
    totals = {k:Counter() for k in CASES|EXTRA}
    series = []
    for i,((meta,x),row) in enumerate(zip(sources(mode,repo),refs,strict=True)):
        stream = orders/mode/str(i)
        check(meta==row["meta"] and digest(stream)==row["trial"]["issued"],"records")
        scale = basis(x[:START])
        cut = row["trial"]["cut"]
        wire = list(WIRE.iter_unpack(stream.read_bytes()))
        policies = {k:Policy(kernel,*cfg) for k,cfg in CASES.items()}
        policies.update({k:Preserving(kernel,*cfg) for k,cfg in EXTRA.items()})
        index = ARMS.index(row["trial"]["parent"])
        gain = lambda t:outcome(x[t-1],x[t],x[t+1],scale)[2]
        for t,line in enumerate(wire,START):
            step = abs(x[t-1]-x[t-2])
            state = context(line[0],step,scale,gain(t-2))
            parent = line[0]>>index&1
            context_row = state,line[0],parent
            if t<cut:
                if t<cut-1:
                    # Fit only on the prefix with outcomes available by the first order.
                    for k,p in policies.items():
                        p.seed(context_row if k in EXTRA else state,gain(t))
                continue
            check(parent==line[2],"fixed parent")
            b = span(step,scale)
            for k,p in policies.items():
                if t>=cut+2:
                    p.settle(gain(t-2))
                p.propose(context_row if k in EXTRA else state,line[2],b)
        by = {}
        for key,p in policies.items():
            for t in (len(x)-3,len(x)-2):
                p.settle(gain(t))
            out = p.finish()
            check(out["parent"]==estimates["series"][i]["scores"]["parent"]["net"],"parent")
            totals[key].update(out)
            by[key] = {k:out[k]-out["parent"] for k in p.guards}
        series.append(dict(name=meta["label"],differences=by))
    return dict(rows=series,totals=totals,frozen=digest(note))


if __name__=="__main__":
    mode = sys.argv[1]
    check(mode in ("realTraffic","realAdExchange"),"development only")
    p = Program(Path(sys.argv[4]))
    h = Span(Path(sys.argv[5]))
    try:
        out = run(mode,Path(sys.argv[2]),Path(sys.argv[3]),p,h)
        out.update(code=digest(Path(__file__)),extra=digest(HERE/"branch_parent.py"),source=digest(HERE/"branch_menu.py"),lock=LOCK)
        print(json.dumps(out,indent=2,sort_keys=True))
    finally:
        p.close()
        h.close()
