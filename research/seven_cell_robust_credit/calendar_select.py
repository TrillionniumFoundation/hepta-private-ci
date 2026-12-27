"""Use only values returned in the identical optimizer trace for the local comparison."""
from fractions import Fraction as F

from calendar_method import ANCHOR,PATHS,pick_random
from deferred_check import wire
from grow_stage import delta,start
from hour_search import NAMES,optimize,recover
from scale_audit import check
from settle_split_check import digest


def policy(panel,api):
    old = panel[NAMES[0]]
    a,b = sum(old[:6]),sum(old[6:])
    passed = []
    for name,row in panel.items():
        if name==NAMES[0]:
            continue
        x,y = sum(row[:6]),sum(row[6:])
        wins = sum(i<j for i,j in zip(row,old,strict=True))
        if api("admit",a,x,b,y,wins):
            passed.append((min(F(a-x,max(a,1)),F(b-y,max(b,1))),a+b-x-y,name))
    if not passed:
        return NAMES[0]
    return max(passed,key=lambda t:t[:2])[2]


def search(line,year,table,engine,api):
    rows = [table[line+str(i)] for i in range(6)]
    def read(name,part):
        return rows[NAMES.index(name)][part]
    info,t = optimize(engine,year,NAMES[0],read)
    start_replay = start()
    trace = [[name,ix,[read(name,j) for j in ix]] for name,ix in info["call_order"]]
    check(digest(wire(trace))==info["trace"])
    order,panel = recover(NAMES[0],trace,info["moves"])
    check(order==info["accepted"])
    first = delta(start_replay)
    trial = start()
    h = policy(panel,api)
    timing = dict(optimizer=t,recovery=first,policy=delta(trial))
    return dict(info=info,gepa=NAMES.index(info["best"]),H=NAMES.index(h)),timing


def decide(stage,scores,module,api):
    year,detail = stage["year"],stage["models"]
    metadata,elapsed = {},{}
    for tag in ("H","E"):
        metadata[tag],elapsed[tag] = search(tag,year,scores,module,api)
    selected = dict(H=metadata["H"]["H"],E=metadata["E"]["gepa"],
                    B=stage["B"]["best"],random=pick_random(year))
    def code(label):
        return detail[label]["code"]
    carry = {k:code(k+str(selected[k])) for k in PATHS}
    frozen = code("frozen") if code("frozen")!=list(ANCHOR) else carry["H"]
    carry.update(parent=code("H0"),local=code("H"+str(metadata["H"]["gepa"])),frozen=frozen)
    return dict(next=carry,index=selected,search=metadata,admit=api.calls["admit"]),elapsed
