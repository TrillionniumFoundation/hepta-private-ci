"""Complete frames with the bound native bidirectional codecs."""
import numpy as np

from ..direct_bids.bids import MAXIMUM
from ..direct_bids.replay import packet,prices
from ..direct_history.system import solution
from ..direct_history.wire import stats
from ..direct_lexical.wire import restore
from ..direct_moments.replay import KINDS,REPEATS,costs,delta,schedule,tick
from ..model import check
from ..transport.client import pair
from ..transport.frames import HEADER,read
from .codec import METHODS,NATIVE,receive,send


def trial(tx,rx,method,node,seq,state,credit,signal,expected,kernels):
    start = tick()
    blob = send(method,node,seq,state,credit,signal,kernels)
    encoded = tick()
    tx.sendall(blob)
    header = read(rx,HEADER.size)
    op,_,n,size = HEADER.unpack(header)[3:]
    check(size<=MAXIMUM-HEADER.size,"body size")
    message = header+read(rx,size)
    arrived = tick()
    c,z,g = receive(method,message,node,seq,kernels)
    decoded = tick()
    check(n==state[0] and credit==c and blob==message and state.tobytes()==z.tobytes()
          and expected.tobytes()==g.tobytes(),"received fields")
    verified = tick()
    elapsed = delta(start,encoded)+delta(encoded,arrived)+delta(arrived,decoded)+delta(decoded,verified)
    return [len(message),op],z,g,elapsed,message


def exercise(tx,rx,seq,states,credits,signals,offset,kernels):
    frames,timing,values = [],[],[]
    expected = [restore(v,4) for v in signals]
    for i,(state,c,v) in enumerate(zip(states,credits,signals,strict=True)):
        node = i%7+1   # node is a local link slot for benchmarking, never an owner id
        packets,row,times,restored = {},{},{k:[] for k in METHODS},{}
        for t in range(REPEATS+1):
            shift = (offset+i+t)%len(METHODS)
            for mode in METHODS[shift:]+METHODS[:shift]:
                item,z,g,clock,raw = trial(tx,rx,mode,node,seq,state,c,v,expected[i],kernels)
                check(packets.setdefault(mode,raw)==raw,"repeat bytes")
                check(row.setdefault(mode,item)==item,"stable packet")
                if t:
                    times[mode].append(clock)
                restored[mode] = z,g
        check(all(packets[k]==packets["python"] for k in NATIVE),"identical native packets")
        frames.append([row[k] for k in METHODS])
        timing.append([times[k] for k in METHODS])
        values.append(restored)
    return frames,timing,values


def fees(frames,credits,baseline):
    bills = {}
    for kind in KINDS:
        bills[kind] = {}
        for j,mode in enumerate(METHODS):
            lengths = [v[j][0] for v in frames[kind]]
            bills[kind][mode] = costs(lengths,credits,kind=="prefix")
            if baseline is not None and mode in ("legacy","pair"):
                check(baseline["bills"][kind][mode]==bills[kind][mode],"old debit")
                check([item[j] for item in baseline["frames"][kind]]==[v[j] for v in frames[kind]],
                      "old frame lengths")
    return bills


def panel(waves,kernels,reference=None):
    streams,elapsed,history = [],[],[[] for _ in range(8)]
    maps = {k:{m:[] for m in METHODS} for k in KINDS}
    pending = {m:np.zeros((8,170),"<i8") for m in METHODS}
    tx,rx = pair()
    with tx,rx:
        for seq,blocks in enumerate(waves,1):
            start = tick()
            credits,_ = prices(blocks)
            quoted = tick()
            for i,(x,y,_) in enumerate(blocks):
                history[i].append((np.c_[np.ones(len(y)),x],y.astype(float)))
            rows = [tuple(np.concatenate(v) for v in zip(*h,strict=True)) for h in history]
            formed = tick()
            signals = [packet(*row) for row in rows]
            signaled = tick()
            fresh = [stats(h[-1][0][:,:17],h[-1][1]) for h in history]
            computed = tick()
            cumulative = [stats(x[:,:17],y) for x,y in rows]
            prepared = tick()
            clocks = dict(credit=delta(start,quoted),design=delta(quoted,formed),
                          lexical=delta(formed,signaled),fresh=delta(signaled,computed),
                          prefix=delta(computed,prepared))
            frames,samples,received = {},{},{}
            for t,(kind,states) in enumerate(zip(KINDS,[fresh,cumulative],strict=True)):
                frames[kind],samples[kind],received[kind] = exercise(tx,rx,seq,states,credits,signals,16*seq+8*t,kernels)
            end = tick()
            target = np.sum(cumulative,axis=0)
            model = solution(target,17)
            for mode in METHODS:
                pending[mode] += np.array([values[mode][0] for values in received["fresh"]])
                counts = np.array([values[mode][0] for values in received["prefix"]])
                state = counts.sum(axis=0)
                check(np.array_equal(pending[mode],counts) and np.array_equal(state,target)
                      and solution(state,17).tobytes()==model.tobytes(),"pooled system")
                for i,actual in enumerate(signals):
                    check(restore(actual,4).tobytes()==received["prefix"][i][mode][1].tobytes(),
                          "prefix lexical signal")
            prior = None if reference is None else reference["waves"][seq-1]
            bills = fees(frames,credits,prior)
            for kind in KINDS:
                for m in METHODS:
                    maps[kind][m].append([row[:2] for row in bills[kind][m]])
            clocks.update(measurement=delta(prepared,end),audit=delta(end,tick()),samples=samples)
            streams.append(dict(frames=frames,bills=bills))
            elapsed.append(clocks)
    status = {k:{m:schedule(items) for m,items in data.items()} for k,data in maps.items()}
    return dict(waves=streams,status=status),elapsed
