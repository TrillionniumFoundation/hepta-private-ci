"""HIA execution on all frozen node starts. No analytic table or CDF is needed."""
from pathlib import Path
import sys
import json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from entry_runtime import save
from entry_native import build
from entry_common import (check,sha,inputs,matrix,backward,Bridge,enter,path,save_records,
                          carry_bound,ROW,MODES,DRIFTS,N,M,Q,T,K,CAP,MANIFEST,FIELDS,PROTOCOL)


def basis(fn,entry,b,p,r,mode):
    bridge = Bridge(fn,b,M,mode)
    for i in range(M):
        x = [Q*int(i==j) for j in range(M)]
        y = bridge.activate(x,0,0)
        check(y[:M]==y[M:2*M]==p[i] and not any(y[2*M:3*M]))
        check(y[-5:]==(0,r[i],0,r[i],0))
        if i<N:
            first = enter(entry,b,ROW.pack(*p[i],r[i]))
            check(first[:M]==y[:M] and first[-2:]==y[-2:])


def stats(rows):
    check(len(rows)==1740)
    return dict(sum_lo=sum(v[7] for v in rows),sum_hi=sum(v[8] for v in rows),
                max_lo=max(v[7] for v in rows),max_hi=max(v[8] for v in rows),
                max_new_defect=max(v[9] for v in rows),max_original_defect=max(v[6] for v in rows),
                within=sum(v[9]<=CAP for v in rows),was_within=sum(v[6]<=CAP for v in rows),
                highest_numeric_error=max(v[3] for v in rows),highest_numeric_bound=max(v[4] for v in rows))


def compare(rows):
    info = {k:stats(v) for k,v in rows.items()}
    pairs = {}
    q = rows["quadratic"]
    for name,other in rows.items():
        if name=="quadratic":
            continue
        check(all(a[:2]==b[:2] and a[10]==b[10] for a,b in zip(q,other,strict=True)))
        better = sum(a[8]<b[7] for a,b in zip(q,other))
        worse = sum(a[7]>b[8] for a,b in zip(q,other))
        own,ref = info["quadratic"],info[name]
        pairs[name] = dict(certainly_smaller=better,certainly_larger=worse,
            undecided=len(q)-better-worse,original_larger=sum(a[5]>b[5] for a,b in zip(q,other)),
            strict_aggregate=[own["sum_hi"]<ref["sum_lo"],own["max_hi"]<ref["max_lo"],
                              own["max_new_defect"]<ref["max_new_defect"]])
    return info,pairs


def replay(fn,entry,fields,nodes):
    results = {mode:[] for mode in MODES}
    physical = []
    for i,u in enumerate(DRIFTS):
        for name in MODES:
            b,p,r = matrix(fields,name,i)
            split = int(name!="original")
            basis(fn,entry,b,p,r,split)
            adapter = Bridge(fn,b,M,split)
            table = backward(p,r)
            signatures = []
            counts = 0
            for j in range(M-1):
                checkpoints,code,words = path(adapter,p,r,table,node=j)
                counts += words
                signatures.append(code)
                for k,cumulative,delta,gap in checkpoints:
                    a,cert = nodes[name,i,j,k]
                    results[name].append([k,j,cumulative,delta,gap,a,cert,*carry_bound(a,cert,delta,gap),u])
            physical.append(dict(key=f"{name}_{i}",field=sha(b),basis=M,enter_checks=N,
                       starts=M-1,words=counts,steps=(M-1)*max(T),trace=sha("".join(signatures).encode())))
            print(name,i,"complete",flush=True)
    return results,physical


if __name__=="__main__":
    fields,nodes,points = inputs()
    with build() as (fn,entry,receipt):
        records,cases = replay(fn,entry,fields,nodes)
    stats_by_mode,pairs = compare(records)
    digest = save_records("NODE_POINTS.z.b64",records)
    summary = dict(protocol=PROTOCOL,manifest=MANIFEST,weights=FIELDS,scale=K,build=receipt,
                   cases=cases,nodes=stats_by_mode,comparisons=pairs,points=digest)
    save("NODES.json",summary)
    print(json.dumps(stats_by_mode),json.dumps(pairs),flush=True)
