"""Frozen action replay for a scalar linear head with an intercept only."""
from statistics import median
from time import perf_counter_ns,process_time_ns
import sys
from prefix import DOMAINS,root
from ..direct_repeated.study import check



def prepare(work,keyed):
    setting = ("keyed" if keyed else "global")+"/0/None/credit"
    logs = []
    for d in DOMAINS:
        events = work[d][2][setting][2]
        initial = tuple(map(float,work[d][1]["rate"]))
        n = 3*(1+max(e[1] for e in events)) if keyed else 0
        logs.append((initial,n,[(flag,3*k if keyed else -1,i,float(z)) for flag,k,i,z in events]))
    return logs


def numeric(logs,bp):
    values = []
    for prior,width,events in logs:
        count = [1]*3 + [0]*width
        value = list(prior) + [0.0]*width
        for update,base,i,z in events:
            if update:
                for m in (i,base+3+i) if base>=0 else (i,):
                    count[m] += 1
                    if bp:
                        value[m] -= (value[m]-z)/count[m]
                    else:
                        value[m] += z
            else:
                for j in range(3):
                    if base<0:
                        y = value[j] if bp else value[j]/count[j]
                    else:
                        m = base+3+j
                        numerator = (value[j]*count[j]+value[m]*count[m] if bp
                                     else value[j]+value[m])
                        y = numerator/(count[j]+count[m])
                    values.append(y)
    return values


def timed(op,repeats):
    cpu,clock = process_time_ns(),perf_counter_ns()
    for _ in range(repeats):
        op()
    duration = perf_counter_ns()-clock
    return int(duration/repeats),int((process_time_ns()-cpu)/repeats)


def benchmark(work):
    result = {"python":sys.version.split()[0],"loops":10,"rounds":7}
    for mode,keyed in (("keyed",True),("global",False)):
        logs = prepare(work,keyed)
        p,q = numeric(logs,False),numeric(logs,True)
        error = max(abs(a-b) for a,b in zip(p,q,strict=True))
        check(error<1e-12,"numeric drift")
        def best(x,i):
            return max(range(3),key=lambda j:x[i+j])
        divergence = sum(best(p,i)!=best(q,i) for i in range(0,len(p),3))
        logged = [i for _,_,ev in logs for u,_,i,z in ev if not u]
        check(len(logged)*3==len(q),"forecast stream")
        result[mode] = dict(inputs=root(logs),calls=len(logged),updates=sum(len(x) for _,_,x in logs)-len(logged),
                            max_abs=error,floating_choice_mismatches=divergence,
                            closed_vs_exact=sum(best(p,3*i)!=v for i,v in enumerate(logged)),
                            bp_vs_exact=sum(best(q,3*i)!=v for i,v in enumerate(logged)))
        operations = dict(prepare=lambda:prepare(work,keyed),
                          closed=lambda:numeric(logs,False),bp=lambda:numeric(logs,True))
        rows = {k:[] for k in operations}
        for j in range(7):
            for name in tuple(operations)[::1-2*(j%2)]:
                rows[name].append(timed(operations[name],10))
        check(result[mode]["updates"]>0,"empty update path")
        result[mode]["timing"] = {k:dict(wall_ns=median(x[0] for x in y),cpu_ns=median(x[1] for x in y),
                                        pairs=y) for k,y in rows.items()}
    return result
