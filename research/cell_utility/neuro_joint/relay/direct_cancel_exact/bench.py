"""Exact acceptance widths and tolerable extra fee under the locked second-read conditions."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from functools import lru_cache
from hashlib import sha256
from statistics import median
from time import perf_counter_ns,process_time_ns
from prefix import encoded
from ..direct_repeated.study import check
from ..direct_cancel_value.replay import q
from ..direct_cancel_delivery.service import ROW,exact,certificate
from ..direct_cancel_gate.gate import policy
from .compare import normalize,direct,interval,bounded,LIMITS


def inputs(data):
    for k in sorted(data):
        tag,found = data[k]
        for name,plans in sorted(found.items()):
            label = "all" if name=="full" else "unseen"
            for price,(idx,z,entries) in sorted(plans.items()):
                for key,prior,wire,expect,records in entries:
                    p,extra,s,mode = key
                    r,kinds,service,condition,u,n,f = ROW.unpack(wire)
                    check(p==price and service==s and condition==mode,"offer terms")
                    control,minimum = records["exact"]
                    yield label,(prior,kinds==2,r,F(p)+F(extra),s,mode),expect[0]==0,control,minimum


@lru_cache(maxsize=32768)
def proof(args,shift):
    prior,base,r,p,s,mode = args
    return certificate(prior,base,r,p,F(s,16),mode,policy(prior,base,r,shift))


def summary(rows):
    stats = Counter()
    widths = defaultdict(Counter)
    ceilings = []
    for args,coarse,minimum,full,window in rows:
        p = args[3]
        accepted,_,_,bits = full
        choice,_,_,peak = window
        stats["offers"] += 1
        stats["fee"] += p*accepted
        stats["accept"] += int(accepted)
        stats["coarse"] += int(coarse)
        stats["coarse_missed"] += int(accepted and not coarse)
        stats["coarse_extra"] += int(coarse and not accepted)
        stats["interval_unknown"] += int(choice is None)
        stats["exact_peak"] = max(stats["exact_peak"],bits)
        stats["interval_peak"] = max(stats["interval_peak"],peak)
        if accepted:
            ceilings.append(minimum)
        for cap in LIMITS:
            a = widths[cap]
            a["direct"] += int(bits<=cap)
            a["direct_missed"] += int(accepted and bits>cap)
            which,result = bounded(full,window,cap)
            a[which] += 1
            a["missed"] += int(result is None and accepted)
            a["reserve"] += int(result is True)
            a["price"] += p*int(result is True)
            check(result is None or result==accepted,"budget")
    stats["fee"] = q(stats["fee"])
    for cap,row in widths.items():
        row["price"] = q(row["price"])
    margins = dict(minimum=str(min(ceilings)),median=str(median(ceilings)),maximum=str(max(ceilings)),
                   above_tick=sum(v>F(1,10000) for v in ceilings),
                   above_cent=sum(v>F(1,100) for v in ceilings)) if ceilings else {}
    return dict(total=stats,widths={str(cap):a for cap,a in widths.items()},margin=margins)


def audit(data):
    groups = defaultdict(list)
    h = sha256()
    for label,args,coarse,control,minimum in inputs(data):
        prior,base,r,p,s,mode = args
        x = normalize(*args)
        full,window = direct(x),interval(x)
        ok,num,den,bits = full
        t,w,v,peak = window
        check(ok==(control is not None),"exact acceptance")
        check(t is None or t==ok,"enclosure")
        if ok:
            check(control==policy(prior,base,r,F(num,den)),"constructive match")
            check(minimum==proof(args,F(num,den))>0,"strict")
        if t:
            check(proof(args,F(w,v))>0,"interval shift")
        h.update(encoded([label,x,full,window,str(minimum)])+b"\n")
        for group in ("combined",label,"paid" if p else "free","service_"+str(mode)):
            groups[group].append((args,coarse,minimum,full,window))
    return dict(commitment=h.hexdigest(),groups={k:summary(v) for k,v in groups.items()})


def time_paths(data):
    rows = list(inputs(data))
    args = [t[1] for t in rows]
    controls = [t[3] is not None for t in rows]
    prepared = [normalize(*v) for v in args]
    def baseline(a):
        prior,base,r,p,s,mode = a
        return exact(prior,base,r,p,F(s,16),mode)[0]
    def hybrid(x):
        state = interval(x)[0]
        return direct(x)[0] if state is None else state
    measures = {}
    for name,items,fn in (("fractions",args,baseline),("normalize",args,lambda x:normalize(*x)),
                          ("direct",prepared,lambda x:direct(x)[0]),("interval_fallback",prepared,hybrid)):
        t,c = perf_counter_ns(),process_time_ns()
        out = list(map(fn,items))
        measures[name] = [perf_counter_ns()-t,process_time_ns()-c]
        check(out==(prepared if name=="normalize" else controls),"timing outputs")
    return dict(n=len(rows),wall_cpu_ns=measures)
