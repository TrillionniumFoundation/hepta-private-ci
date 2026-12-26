"""Reuse a single downstream encoding. Keep seven transfers and decodes in all arms."""
from contextlib import ExitStack,contextmanager
from dataclasses import dataclass

from ..direct_bitpack.codec import reference
from ..direct_bitstar.reference import Board,route
from ..direct_cache.codec import SIZE,pack
from ..direct_cache.replay import MODES,audit
from ..direct_cache.wire import ABS,DOWN,RAW,UP,source
from ..direct_lexical.wire import restore
from ..direct_moments.replay import REPEATS,delta,tick
from ..direct_shards.wire import COUNT,body,frame
from ..model import check
from ..transport.client import pair
from ..transport.frames import HEADER,read


METHODS = ("raw","hia_seven","hia_once","c_seven","c_once")
STAGES = ("encode","transfer","decode","verify")


@contextmanager
def connections():
    with ExitStack() as stack:
        yield [tuple(stack.enter_context(s) for s in pair()) for _ in range(7)]


@dataclass
class Stage:
    sources: list
    old: list
    coded: list
    vectors: list
    counts: list


def prepare(plan,d,seq):
    old = [x[d] for x in plan.links]
    items = [source(blob,d,i,seq) for i,blob in enumerate(old,1)]
    if d==DOWN:
        check(len({x.current for x in items})==1,"common direction")
    values = [restore(x.current,4).tobytes() for x in items]
    counts = [reference(x.n,raw=x.prefix[4:])[1].tobytes() if d==UP else None for x in items]
    coded = [x.compressed(ABS[d],pack(x.current)) for x in items]
    return Stage(items,old,coded,values,counts)


def messages(items,d,method,kernel):
    if method=="raw":
        return [x.original() for x in items]
    if d==DOWN and method.endswith("_once"):
        common = kernel.encode(items[0].current)
        return [x.compressed(ABS[d],common) for x in items]
    return [x.compressed(ABS[d],kernel.encode(x.current)) for x in items]


def stream(ports,d,packets):
    for ends,packet in zip(ports,packets,strict=True):
        ends[d].sendall(packet)
    delivered = []
    for ends in ports:
        rx = ends[1-d]
        head = read(rx,HEADER.size)
        size = HEADER.unpack(head)[-1]
        check(1<=size<=323,"incoming length")
        delivered.append(head+read(rx,size))
    return delivered


def receive(packet,d,i,seq,kernel):
    check(len(packet)>HEADER.size,"lexical frame")
    n = HEADER.unpack_from(packet)[5]
    op = (ABS if kernel else RAW)[d]
    data = body(packet,op,i,n,bits=4,seq=seq)
    counts,prefix = None,b""
    if d==UP:
        if kernel:
            end = 5+data[0]
            prefix,data = data[1:end],data[end:]
        else:
            prefix,data = data[:-SIZE],data[-SIZE:]
        check(len(prefix)>=7 and COUNT.unpack_from(prefix)[0]>=24,"credit")
        counts = reference(n,raw=prefix[4:])[1].tobytes()
    else:
        check(n==1,"direction")
    raw = kernel.decode(data) if kernel else data
    vector = restore(raw,4).tobytes()
    return frame(RAW[d],i,n,prefix+raw,bits=4,seq=seq),vector,counts


def exercise(ports,d,seq,case,method,kernel):
    start = tick()
    packets = messages(case.sources,d,method,kernel)
    encoded = tick()
    delivered = stream(ports,d,packets)
    arrived = tick()
    result = [receive(blob,d,i,seq,kernel) for i,blob in enumerate(delivered,1)]
    done = tick()
    frames,values,counts = [list(v) for v in zip(*result,strict=True)]
    check(packets==delivered==(case.coded if kernel else case.old),"reference frames")
    check((frames,values,counts)==(case.old,case.vectors,case.counts),"recovered payload")
    bill = list(map(len,delivered))
    verified = tick()
    return bill,(delta(start,encoded)+delta(encoded,arrived)+delta(arrived,done)+delta(done,verified))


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
                        row = baseline["paths"]["normal"][policy]
                        check(bill==row["fees"][seq-1],"prior cost")
                        stages = row["waves"][seq-1]
                        check((sum(up),sum(down))==(stages[0][-1],stages[1][-1]),"prior stages")
                rows.append(dict(root=item.root,fees=fees))
                clock.append(metrics)
            paths[mode] = dict(digest=record["digest"],waves=rows)
            times[mode] = clock
        results.append(paths)
        clocks.append(times)
    return results,dict(roots=clocks,setup=setup)
