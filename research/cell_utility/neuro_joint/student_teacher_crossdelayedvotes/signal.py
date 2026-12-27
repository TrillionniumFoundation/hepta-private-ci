"""Value of a symmetric direction signal at the first eligible batch."""
from fractions import Fraction as F
from pathlib import Path
from time import process_time_ns,perf_counter_ns
import resource
import sys
import json
from .actions import archive,families,live,TEACHERS,require,HERE
from .mix import menus,envelope


def available(repo):
    inventory,traces=archive(repo)
    records={}
    existing=json.loads((HERE/"actions.json").read_bytes())["conditions"]
    for topic,groups in families(inventory).items():
        linked=[]
        for name,series in (("forward",groups),("reverse",groups[::-1])):
            counters=[0]*3
            heads=0
            for _,uids in series:
                if min(counters)>=24:
                    break
                for uid in uids:
                    for j,source in enumerate(TEACHERS):
                        for episode in traces[source][uid].values():
                            counters[j]+=sum(1 for kind,_ in live(episode,"service_lookup") if kind=="query")
                heads+=1
            require(min(counters)>=24 and heads<len(series) and max(counters)<16384 and heads<256)
            require(sum(counters)==sum(existing[topic+"/"+name]["families"][:heads]))
            linked.append([1,heads,sum(counters),counters])
        bits=[linked[0][:k]!=linked[1][:k] for k in (1,2,3,4)]
        records[topic]=dict(prefixes=linked,distinguishes=bits,
                            external_bindings=[2*item[2] for item in linked])
    return records


def reduce_points(points):
    best=None
    kept={}
    for i in sorted(points,key=lambda j:points[j],reverse=True):
        if best is None or points[i][1]>best:
            kept[i]=points[i]
            best=points[i][1]
    return kept


def noisy(points,chance):
    correct=chance.numerator
    size=chance.denominator
    wrong=size-correct
    forecasts={(i,j):(correct*a+wrong*c,wrong*b+correct*d)
               for i,(a,b) in points.items() for j,(c,d) in points.items()}
    hull=envelope((pair,r,f-r) for pair,(f,r) in forecasts.items())
    knots={F(0),F(1)}|{t for t,_,_,_ in hull if t and 0<t<1}
    value,weight=min((max(r+s*t for _,_,r,s in hull),t) for t in knots)
    tight=[pair for pair,(f,r) in forecasts.items() if weight*f+(1-weight)*r==value]
    on_line=next((pair for pair in tight if min(forecasts[pair])==value),None)
    if on_line is not None:
        strategy=[[*on_line,"1"]]
    else:
        j=next(k for k in tight if forecasts[k][0]>forecasts[k][1])
        k=next(k for k in tight if forecasts[k][1]>forecasts[k][0])
        a,b=forecasts[j]
        c,d=forecasts[k]
        p=F(d-c,a-b+d-c)
        strategy=[[*j,str(p)],[*k,str(1-p)]]
    require(min(sum(F(p)*forecasts[i,j][t] for i,j,p in strategy) for t in (0,1))==value)
    return dict(accuracy=str(chance),cap=str(value/size),forward=str(weight),plan=strategy)


def needed(points):
    frontier=reduce_points(points)
    payout=[max(v[d] for v in frontier.values()) for d in (0,1)]
    record=dict(perfect=min(payout),best=payout,
                chosen=[next(i for i,v in frontier.items() if v[d]==payout[d]) for d in (0,1)])
    if record["perfect"]<=0:
        return record
    require(all(min(point)<=0 for point in frontier.values()))
    # Choose i on a forward report, j on a reverse report.
    threshold,i,j=min((max(F(-c,a-c),F(-b,d-b),F(1,2)),i,j)
                      for i,(a,b) in frontier.items() if a>0
                      for j,(c,d) in frontier.items() if d>0)
    record["deterministic"]=[str(threshold),i,j]
    left=noisy(frontier,F(1,2))
    right=noisy(frontier,F(1))
    require(F(left["cap"])<=0<F(right["cap"])==record["perfect"])
    for _ in range(23):
        x=(F(left["accuracy"])+F(right["accuracy"]))/2
        proof=noisy(frontier,x)
        if F(proof["cap"])>0:
            right=proof
        else:
            left=proof
    record["lower"]=left
    record["upper"]=right
    return record


def record_signal(repo,out):
    start,cpu=perf_counter_ns(),process_time_ns()
    report={}
    for key,rows,trio,rivals in menus():
        if not trio:
            report[key]=None
            continue
        comparator=[max(rivals,key=lambda j:side[j][0]) for side in rows]
        points={i:tuple(side[i][0]-side[j][0] for j,side in zip(comparator,rows)) for i in trio}
        report[key]=dict(rivals=comparator,**needed(points))
        print(key,report[key]["best"],report[key].get("deterministic"),flush=True)
    observations=available(repo)
    data=dict(menus=report,prefixes=observations)
    with (out/"signal.json").open("x") as f:
        print(json.dumps(data,sort_keys=True,separators=(",",":")),file=f)
    with (out/"signal_runtime.json").open("x") as f:
        print(json.dumps(dict(wall_ns=perf_counter_ns()-start,cpu_ns=process_time_ns()-cpu,
                              peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss),sort_keys=True),file=f)


if __name__=="__main__":
    record_signal(Path(sys.argv[1]),Path(sys.argv[2]))
