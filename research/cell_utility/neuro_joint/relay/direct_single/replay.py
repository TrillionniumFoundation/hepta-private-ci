"""Paired old and new codecs on identical frames and common direction reuse."""
from ..direct_absolute.replay import STAGES,connections,exercise,prepare
from ..direct_bitstar.reference import Board,route
from ..direct_cache.replay import MODES,audit
from ..direct_cache.wire import DOWN,UP
from ..direct_moments.replay import REPEATS,delta,tick
from ..model import check


METHODS = ("raw","h0_once","hia_once","c0_once","c_once")


def wave(ports,seq,plan,record,offset,kernels):
    start = tick()
    cases = [prepare(plan,d,seq) for d in (UP,DOWN)]
    fixed = audit(seq,plan.final,record,zip(cases[0].old,cases[1].old,strict=True),
                  [x[2] for x in plan.links])
    prepared = tick()
    clocks = {k:[] for k in METHODS}
    fees = {}
    for t in range(REPEATS+1):
        pos = (offset+t)%len(METHODS)
        for name in METHODS[pos:]+METHODS[:pos]:
            kernel = kernels[name.split("_")[0]] if name!="raw" else None
            lengths,elapsed = zip(*(exercise(ports,d,seq,cases[d],name,kernel) for d in (UP,DOWN)),strict=True)
            label = "absolute" if kernel else "raw"
            check(fees.setdefault(label,lengths)==lengths,"repeat lengths")
            if t:
                clocks[name].append(elapsed)
    for d in (UP,DOWN):
        check(all(a+1+d<=b for a,b in zip(fees["absolute"][d],fees["raw"][d],strict=True)),"causal bound")
    check(fixed==840,"other stages")
    return fees,dict(preparation=delta(start,prepared),trials=clocks)


def panel(ports,waves,kernels,prior=None,bit=None,old=None):
    stamp = tick()
    history = [[] for _ in range(8)]
    boards = [Board(t,w,history,prior,bit) for t,w in enumerate(waves,1)]
    setup = delta(stamp,tick())
    results,clocks = [],[]
    for first in range(8):
        paths,times = {},{}
        for j,mode in enumerate(MODES):
            route_plan,record = route(boards,first,mode,prior)
            baseline = old[first][mode] if old else None
            if baseline:
                check(record["digest"]==baseline["digest"],"task path")
            rows,clock = [],[]
            for seq,(board,item) in enumerate(zip(boards,route_plan,strict=True),1):
                k = board.candidates[item.root]
                fees,metrics = wave(ports,seq,k,item,first+seq+j,kernels)
                for policy,(up,down) in fees.items():
                    bill = sum(up)+sum(down)+840
                    if baseline:
                        row = baseline["waves"][seq-1]
                        check(row["root"]==item.root and row["fees"][policy]==[up,down],"same charges")
                        check(bill==sum(map(sum,row["fees"][policy]))+840,"total")
                rows.append(dict(root=item.root,fees=fees))
                clock.append(metrics)
            paths[mode] = dict(digest=record["digest"],waves=rows)
            times[mode] = clock
        results.append(paths)
        clocks.append(times)
    return results,dict(roots=clocks,setup=setup)
