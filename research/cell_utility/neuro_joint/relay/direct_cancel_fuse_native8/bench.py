"""Validate every allowed input and time prepared and per-item calls."""
from collections import defaultdict
import ctypes as C
from hashlib import sha256
from itertools import islice
from struct import Struct
from time import process_time_ns,perf_counter_ns as now
from ..direct_repeated.study import check
from ..direct_cancel_wealth_native18.bench import Panel
from ..direct_cancel_hedge8.replay import block,TAGS,MODES
from ..direct_cancel_prior_clock8.schedule import MAIN,PRIORS
from ..direct_cancel_quota8.service import (PERIODS,ORDERS,PANELS,CELLS,PRIMARY,sender,
                                          key,Network,Z,add)


FRAME = Struct("<6I")
ANSWER = Struct("<7Q")
Q = 1<<18
ARMS = ("hia_direct","hia_fused","c_direct","c_fused","copy")
ROUNDS = 10
PASSES = 2
SLOT = TAGS.index(MAIN)
READOUT = MODES.index("robust")


def reference(a,t,c,m,d,s):
    # Direct integer convex combination, followed by largest-remainder display.
    T = 8+t
    x = a+c
    full,rem = divmod(m,8)
    u = 64*full+rem**2
    P = 8*m*(T+m)
    D = T*max(1,16*m+m*m+u)
    upper = (D-P)*(T+m)*x+P*T*(x+d)
    lower = D*T*(T+m)-upper
    check(min(upper,lower)>=0,"convexity")
    i,f = divmod(upper*Q,upper+lower)
    j,g = divmod(lower*Q,upper+lower)
    if i+j<Q:
        i += int(f>=g)
        j += int(g>f)
    return (i,j if s==1 else 0,j if s==2 else 0,P,D,T,u)


def domain():
    for a in (4,6,7):
        for t in range(9):
            for c in range(t+1):
                for m in range(57):
                    for d in range(m+1):
                        for s in (1,2):
                            yield a,t,c,m,d,s


def exhaustive(lib,fns):
    source = domain()
    size = 0
    h = sha256()
    while True:
        group = [(FRAME.pack(*v),reference(*v)) for v in islice(source,4096)]
        if not group:
            break
        prepared = Panel(group)
        for arm in ARMS[:-1]:
            prepared.measure(lib,fns,arm,1)
        size += len(group)
        h.update(bytes.fromhex(prepared.commitment))
    check(size==6*45*1653,"domain size")
    return dict(rows=size,blocks=h.hexdigest())


def capture(streams,config,tapes):
    samples = []
    h = sha256()
    purchases = 0
    total = 0
    first = PRIORS["primary"]
    for order in ORDERS:
        for side in PANELS:
            name = order+"/"+side
            chosen = config["panels"][name]["contracts"][MAIN]
            view = [r if order=="fixed" else r[::-1] for r in streams[side]]
            own = [dict.fromkeys(PERIODS,Z) for _ in CELLS]
            link = Network("tree",8,"ok","partial")
            cursor = 0
            for i in range(max(map(len,view))):
                for c in CELLS:
                    if i>=len(view[c]):
                        continue
                    pair,p,data,y = tapes[name][cursor]
                    cursor += 1
                    check(pair==view[c][i] and sender(pair[0])==c and key(pair[1],"period")==p,"match")
                    wanted = block(data)[SLOT][READOUT]
                    total += 1
                    if p=="3":
                        check(wanted==(0,Q,0) and y is None,"later")
                        continue
                    local,remote = own[c][p],link.remote[c][p]
                    raw = (first[int(p)-1][0],sum(local),local[0],sum(remote),remote[0],3-int(p))
                    check(wanted==reference(*raw)[:3],"frozen forecast")
                    samples.append(raw)
                    h.update(FRAME.pack(*raw)+ANSWER.pack(*reference(*raw)))
                    check((y is not None)==(sum(local)<PRIMARY),"visibility")
                    if y is not None:
                        own[c][p] = add(local,tuple(int(j==y) for j in range(3)))
                        purchases += 1
                if (i+1)%8==0 and (i+1)//8 in chosen["boundaries"]:
                    link.apply((i+1)//8,own)
            check(link.finish().get("wire",0)==chosen["wire"],"bytes")
            check(cursor==len(tapes[name]),"order")
    check(total==22208 and len(samples)==4*(3093+173),"scope")
    return samples,dict(total=total,active=len(samples),purchases=purchases,stream=h.hexdigest())


def scalar(fn,inputs,expect):
    output = C.create_string_buffer(56)
    target = C.addressof(output)
    start = now()
    cpu = process_time_ns()
    for fields,known in zip(inputs,expect,strict=True):
        data = FRAME.pack(*fields)
        result = fn(data,24,target,56,None,0)
        check(result==0 and output.raw==known,"scalar")
    return now()-start,process_time_ns()-cpu


def trial(lib,fns,samples,timing):
    start = now()
    expected = [reference(*parts) for parts in samples]
    known = [ANSWER.pack(*v) for v in expected]
    reference_ns = now()-start
    start = now()
    frames = [FRAME.pack(*parts) for parts in samples]
    conversion_ns = now()-start
    start = now()
    panel = Panel(list(zip(frames,expected,strict=True)))
    prepared_ns = now()-start
    for arm in ARMS:
        panel.measure(lib,fns,arm,1)
        if arm!="copy":
            scalar(fns[arm],samples,known)
    data = dict(reference_ns=reference_ns,conversion_ns=conversion_ns,prepared_ns=prepared_ns)
    if timing:
        native,each = defaultdict(list),defaultdict(list)
        for i in range(ROUNDS):
            j = i%len(ARMS)
            order = ARMS[j:]+ARMS[:j]
            if i>=len(ARMS):
                order = order[::-1]
            for arm in order:
                native[arm].append(panel.measure(lib,fns,arm,PASSES))
                if arm!="copy":
                    each[arm].append(scalar(fns[arm],samples,known))
        data.update(native=native,scalar=each)
    return panel.commitment,data
