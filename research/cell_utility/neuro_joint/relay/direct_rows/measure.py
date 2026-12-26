"""One independent stream per owner. All messages remain in memory."""
from time import perf_counter_ns

import numpy as np

from ..direct_blocks.solver import METHODS
from ..direct_blocks.wire import allocation
from ..direct_shards.fit import solve_model,stats
from ..direct_shards.wire import raw_rows
from ..model import check
from .codec import KINDS,bitmap,compress,decode_rows,packet,recover,row_code


def verify(x,y,decoded):
    a,b = decoded
    check(x.tobytes()==a.tobytes() and y.tobytes()==b.tobytes(),"row replay")


def measure(owner,x,y):
    n = len(x)
    check(1<=owner<=7 and 1<=n<=512 and len(y)==n,"partition")
    check(x.shape==(n,320) and x.dtype==y.dtype==np.dtype("<f4") and
          np.isfinite(x).all() and y.shape==(n,) and
          np.isin(y.view("<u4"),(0,0x3f800000)).all(),"contract")
    start = perf_counter_ns()
    plain = bitmap(x,y)
    data = {"bitmap":packet("bitmap",owner,n,plain)}
    one = perf_counter_ns()
    data["bitmap_z"] = packet("bitmap_z",owner,n,compress(plain))
    two = perf_counter_ns()
    raw = row_code(x,y)
    if raw is not None:
        verify(x,y,decode_rows(raw,n))
        data["ray"] = packet("ray",owner,n,raw)
    three = perf_counter_ns()
    if raw is not None:
        data["ray_z"] = packet("ray_z",owner,n,compress(raw))
    four = perf_counter_ns()
    lengths = {k:len(v) for k,v in data.items()}
    choice = min(lengths,key=lengths.get)
    done = perf_counter_ns()
    enc = dict(bitmap=one-start,bitmap_z=two-start,selection=done-start)
    if raw is not None:
        enc.update(ray=three-two,ray_z=four-two)
    dec = {}
    selected = None
    for kind,blob in data.items():
        start = perf_counter_ns()
        restored = recover(blob,kind,owner,n)
        dec[kind] = perf_counter_ns()-start
        verify(x,y,restored)
        if kind==choice:
            selected = restored
    check(lengths["bitmap"]==raw_rows(owner,x,y),"old frame")
    return selected,dict(choice=choice,lengths=lengths),dict(encode=enc,decode=dec)


def budget(rows,cap,replay):
    out = {}
    for name,params in METHODS.items():
        v = replay[name]
        w = int(params[-1])
        p = allocation(rows,cap,*params)
        old = v["plan"]
        check(old==allocation(rows,old["cap"],*params),"old cap")
        out[name] = dict(standalone=p["fresh"]-w if p["fresh"]>=w else None,
                         path=p["strict"]-w if p["strict"]>=w else None,
                         first_fits="fresh" in v and v["fresh"][0][0]<=cap,
                         cached_fits="cached_bytes" in v and sum(v["cached_bytes"])<=cap,
                         strict_fits="strict" in v and sum(q[0] for q in v.get("strict",()))<=cap,
                         minimum=p["minimum"],path_minimum=p["path_minimum"])
    return out


def panel(x,y,ids,reference,center,replay):
    rows = [(x[ids%8==i],y[ids%8==i]) for i in range(8)]
    check([len(b) for _,b in rows]==reference["owners"],"owner count")
    restored,details,times = [rows[0]],[],[]
    for i,(a,b) in enumerate(rows[1:],1):
        copy,record,clocks = measure(i,a,b)
        restored.append(copy)
        details.append(record)
        times.append(clocks)
    total = {k:sum(v["lengths"][k] for v in details) for k in KINDS
             if all(k in v["lengths"] for v in details)}
    cap = sum(v["lengths"][v["choice"]] for v in details)
    billed = reference["bytes"]
    check(cap<=min(total.values())<=total["bitmap"]==billed["raw"],"comparator")
    start = perf_counter_ns()
    xx,yy = (np.concatenate(parts) for parts in zip(*restored,strict=True))
    grouped = perf_counter_ns()
    full = stats(xx,yy)
    middle = perf_counter_ns()
    beta,_ = solve_model(full)
    stop = perf_counter_ns()
    original = [np.concatenate(parts) for parts in zip(*rows,strict=True)]
    baseline,_ = solve_model(stats(*original))
    check(beta.tobytes()==baseline.tobytes(),"decoded solution")
    difference = float(np.max(abs(beta-center)))
    first = min(total,key=total.get)
    result = dict(owners=details,total=total,one_codec=first,cap=cap,average=billed["model"],
                  drift=difference,limits=budget(rows,cap,replay))
    timing = dict(owners=times,join=grouped-start,moments=middle-grouped,solve=stop-middle)
    return result,timing
