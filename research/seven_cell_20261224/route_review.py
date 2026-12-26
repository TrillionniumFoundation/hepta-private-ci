"""Verify every scheduled leg and report the locked timing contrasts."""
from statistics import median,quantiles
import sys

from lag_native import P,Native
from room_data import check,digest,encode
from site_data import HERE,read

ARMS=("latest","resolution","direction","skip","native_c","expanded")
N=122388


def dist(values):
    quartiles=quantiles(values,n=4,method="inclusive")
    return [quartiles[0],median(values),quartiles[2]]


def validate(spec,api):
    observed=read(HERE/"lag_cells.json")["records"]
    check(set(observed)==set(spec["stats"]),"sites")
    conditional=active=0
    for name,rows in observed.items():
        info=spec["stats"][name]
        parent=mask=calls=count=0
        for i in range(28):
            cells=rows[i*4:i*4+4]
            n,s=[sum(r[k] for r in cells) for k in (0,1)]
            p=api.call("niche_word",n+(s<<16),0)>>32
            parent|=int(2*p>=P)<<i
            code=0
            for j,(m,y,na,lo,hi) in enumerate(cells):
                z=api.call("lag_shrink",m+(y<<16),p)
                code|=int(2*z>=P)<<j
            mask|=code<<(i*4)
            if code not in (0,15):
                count+=1
                calls+=sum(sum(v[2:]) for v in cells)
        check(parent==info["parent"] and mask.to_bytes(14,"little").hex()==info["lag"] and
              count==info["nonconstant"] and calls==info["conditional"],"trained table")
        active+=count
        conditional+=calls
    return active,conditional


def review(word,lag):
    data=read(HERE/"route_times.json")
    spec=data["spec"]
    api=Native(word,lag)
    check(spec["expected"]==data["output"] and
          spec["freeze"]==digest(encode(read(HERE/"lag_freeze.json"))) and
          data["source"]==digest((HERE/"route_timer.c").read_bytes()),"identity")
    active,calls=validate(spec,api)
    panel=read(HERE/"lag_review.json")["totals"]
    usage=[panel["methods"][k]["reads"] for k in ("latest","resolution","direction")]
    usage.extend([usage[2]]*3)
    expected=[0,0,N,calls,0,3*N]
    for j in range(3,6):
        check(data["high"][j]==data["high"][2],"choices")
    result={}
    total_reads=total_calls=0
    legs=iter(data["legs"])
    for io in range(2):
        times=[[] for _ in ARMS]
        for iteration in range(-1,36):
            for j in range(6):
                arm=j if iteration<0 else (iteration+(5-j if iteration//6%2 else j))%6
                mode,r,a,s,ns,count,valid,high,inv,h=next(legs)
                check((mode,r,a,s)==(io,iteration,arm,1 if io else 16),"order")
                check(count==io*usage[a] and valid==io*panel["valid"] and high==io*panel["high"]
                      and inv==expected[a] and h==data["high"][a] and ns>0,"read and call counts")
                total_calls+=inv*s
                total_reads+=count*s
                if iteration>=0:
                    times[a].append(ns/s)
        contrasts={}
        for i in (0,1,2,4,5):
            t=[s-v for s,v in zip(times[3],times[i],strict=True)]
            wins=sum(x<0 for x in t)
            contrasts[ARMS[i]]=dict(delta_ns=dist(t),wins=wins,faster=wins>=27 and median(t)<0)
            if not io and i<2:
                contrasts[ARMS[i]]["equal_cost_ns"]=median(t)/(usage[i]-usage[3])
        result["lookup" if io else "route"]=dict(contrasts=contrasts,
            ns_per_start={k:dist([x/N for x in row]) for k,row in zip(ARMS,times,strict=True)},
            passed=all(contrasts[k]["faster"] for k in ARMS[:2]))
    check(not list(legs),"exhausted")
    return dict(result=result,reads=total_reads,measured_kernel_calls=total_calls,
                live=calls,nonconstant=active,skipped=N-calls,rebuild=api.report(),log=digest(encode(data)))


if __name__=="__main__":
    sys.stdout.buffer.write(encode(review(*sys.argv[1:])))
