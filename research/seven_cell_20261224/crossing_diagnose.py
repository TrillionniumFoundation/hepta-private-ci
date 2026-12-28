"""Post-score decomposition. Distinguish shrinkage, support and wrong raw directions."""
from collections import Counter
import gzip
import json
import struct
import sys

from crossing_score import P,PIN
from lag_boundary import boundary,child
from room_data import check,digest,encode
from site_data import read,HERE


def training():
    m=read(HERE/"crossing_freeze.json")
    check(digest(encode(m))==PIN,"original forecast prerelease")
    payload=gzip.decompress((HERE/"cross_states.bin.gz").read_bytes())
    n=m["table_bytes"]
    check(n==1932 and len(payload)==24*n,"all states")
    states={}
    for i,(key,r) in enumerate(sorted(m["records"].items())):
        v=payload[i*n:i*n+n]
        check(digest(v)==r["state"],"state identity")
        words=list(struct.iter_unpack("<HH",v))
        check(all(0<=y<=x for x,y in words),"success counts")
        for j in range(28):
            sub=words[35+j*4:39+j*4]
            check(tuple(map(sum,zip(*sub)))==words[7+j],"nested")
        states[key]=words
    return states


def rate(n,s):
    return ((2*s+1)*P+n+1)//(2*n+2)


def hit(p,a,b):
    return b if 2*p>=P else a


def square(p,a,b):
    return a*p*p+b*(P-p)**2


def inspect(states,data,k):
    cohort={label:t for label,t in states.items() if label.endswith("_"+str(k))}
    names=("parent","released","raw","outside_only","outside32","joint_pool")
    pooled=Counter()
    best=Counter()
    record={}
    stations=Counter()
    for label,t in sorted(cohort.items()):
        results=Counter()
        seen=set([0,32])
        cells=[]
        for j,(a,b) in enumerate(data[label]["children"][0]):
            parent=rate(*t[7+j//4])
            n,s=t[35+j]
            outside=[z[35+j] for name,z in cohort.items() if name!=label]
            m,w=map(sum,zip(*outside))
            source=rate(m,w) if m else parent
            threshold=boundary(n,s,parent)
            seen.add(threshold)
            cells.append((n,s,parent,a,b))
            raw=child(n,s,parent,0)
            q=child(n,s,parent,32)
            for u in {0,1,31,32,33,threshold,max(0,threshold-1),threshold+1,2**30}:
                calc=child(n,s,parent,u)
                check(((calc*2>=P)!=(parent*2>=P))==(u<threshold),"breakpoint")
            choices=(parent,q,raw,source,child(n,s,source,32),rate(n+m,s+w) if n+m else parent)
            for name,p in zip(names,choices,strict=True):
                results[name]+=hit(p,a,b)
                results[name+"_squared"]+=square(p,a,b)
            bound=max(a,b)
            miss=bound-hit(q,a,b)
            support=max(hit(raw,a,b),hit(parent,a,b))
            results["hindsight"]+=bound
            results["any_strength"]+=support
            results["valid"]+=a+b
            if miss:
                # Only choose an attribution if one of the attainable sides is better.
                cause=("suppressed" if hit(raw,a,b)==bound else
                       "wrong_override" if hit(parent,a,b)==bound else
                       "no_training_rows" if not n else "unreachable")
                results[cause]+=miss
                results[cause+"_cells"]+=1
            if hit(raw,a,b)<hit(q,a,b):
                results["protected_by_prior"]+=hit(q,a,b)-hit(raw,a,b)
        def utility(u):
            return sum(hit(child(n,s,p,u),a,b) for n,s,p,a,b in cells)
        results["best_station_strength"]=max(utility(u) for u in seen)
        for u in seen:
            best[u]+=0
        record[label]=cells
        check(results["released"]==utility(32) and
              results["hindsight"]-results["released"]==sum(results[c] for c in
                 ("suppressed","wrong_override","no_training_rows","unreachable")) and
              results["best_station_strength"]<=results["any_strength"]<=results["hindsight"],
              "partition regret")
        for name in (*names,"any_strength","hindsight","best_station_strength"):
            stations[name]+=int(results[name]>results["parent"])
        pooled.update(results)
    for u in best:
        best[u]=sum(hit(child(n,s,p,u),a,b)
                    for cells in record.values() for n,s,p,a,b in cells)
    ref=read(HERE/"crossing_review.json")["targets"]["PM10" if k==2 else "PM2.5"]
    for key,arm in (("parent","latest"),("released","crossing")):
        check(2*ref["starts"]-pooled[key]==ref["comparison"][arm]["reads"] and
              pooled[key+"_squared"]/(P**2*pooled["valid"])==ref["comparison"][arm]["brier"],
              "reconstruct released results")
    return dict(regret={k:pooled[k] for k in ("suppressed","wrong_override","no_training_rows",
                    "unreachable","protected_by_prior")},breakpoints=len(best),
                covered_windows=pooled["valid"],
                best_one_strength_gain=max(best.values())-pooled["parent"],
                station_wins=dict(stations),
                brier={z:pooled[z+"_squared"]/(P**2*pooled["valid"]) for z in names},
                fewer_reads={z:pooled[z]-pooled["parent"]
                             for z in (*names,"any_strength","hindsight","best_station_strength")})


def run():
    states=training()
    panel=gzip.decompress((HERE/"crossing_panel.json.gz").read_bytes())
    check(digest(panel)==read(HERE/"crossing_review.json")["panel_sha256"],"observed data")
    data=json.loads(panel)["measurements"]
    return {name:inspect(states,data,scale) for name,scale in (("PM10",2),("PM2.5",1))}


if __name__=="__main__":
    print(json.dumps(run(),indent=2,sort_keys=True))
