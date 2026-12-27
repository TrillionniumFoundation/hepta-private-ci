"""Can any perfect-order choice win at common prices? Look for a witness or cover."""
from fractions import Fraction as F
from itertools import product
from pathlib import Path
from time import process_time_ns,perf_counter_ns
import json
import resource
import sys
import numpy as np
from .prices import HERE,pareto,optimize
from .mix import menus


def analyze(table,candidates,rivals):
    values=np.asarray(table,dtype=np.int64)
    compare=[pareto(row,rivals) for row in values]
    def differences(d,i):
        gaps=values[d,i]-values[d,compare[d]]
        return gaps[:,2:],gaps[:,0],[(d,j) for j in compare[d]]

    def receipt(rates):
        pair=[]
        delta=[]
        for d in (0,1):
            def net(i):
                row=table[d][i]
                return row[0]-sum(p*v for p,v in zip(rates,row[2:]))
            i=max(candidates,key=net)
            diff=net(i)-max(map(net,compare[d]))
            if diff<=0:
                return None
            pair.append(i)
            delta.append(str(diff))
        return dict(state="positive",rates=list(map(str,rates)),chosen=pair,differences=delta)

    free=receipt([F(0)]*6)
    if free:
        return free
    separate=[[],[]]
    active=[[],[]]
    for d in range(2):
        for i in candidates:
            costs,gains,peers=differences(d,i)
            cheap=gains[(costs>=0).all(axis=1)].min()
            if cheap>0:
                active[d].append(i)
    order=sorted((0,1),key=lambda d:len(active[d]))
    for d in order:
        keep=[]
        for i in active[d]:
            a,b,peers=differences(d,i)
            lower,rates,upper,proof=optimize(a,b,peers)
            if upper<=0:
                separate[d].append([i,proof])
            else:
                if lower>0:
                    witness=receipt(rates)
                    if witness:
                        return witness
                keep.append(i)
        active[d]=keep
        if not keep:
            return dict(state="blocked",side=d,duals=separate[d])
    denied=[]
    pending=[]
    for i,j in product(*active):
        a,b,peers=differences(0,i)
        c,e,other=differences(1,j)
        lower,rates,upper,proof=optimize(np.vstack([a,c]),np.r_[b,e],peers+other)
        if lower>0:
            return receipt(rates)
        if upper<=0:
            denied.append([i,j,proof])
        else:
            pending.append([i,j])
    return dict(state="partial" if pending else "disjoint",duals=separate,
                pairs=denied,pending=pending)


def run(out):
    start,cpu=perf_counter_ns(),process_time_ns()
    record={}
    for key,values,options,rivals in menus():
        if not options:
            record[key]=None
            continue
        item=analyze(values,options,rivals)
        print(key,item["state"],item.get("side"),len(item.get("pairs",[])),item.get("differences"),flush=True)
        record[key]=item
    with (out/"signal_prices.json").open("x") as f:
        print(json.dumps(record,sort_keys=True,separators=(",",":")),file=f)
    with (out/"signal_price_runtime.json").open("x") as f:
        print(json.dumps(dict(cpu_ns=process_time_ns()-cpu,wall_ns=perf_counter_ns()-start,
                              peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss),sort_keys=True),file=f)


if __name__=="__main__":
    run(Path(sys.argv[2]))
