"""Validate the stopping rule stage by stage. Rejections are never counted as correct reads."""
from collections import Counter
from pathlib import Path
import json,sys
from lineage_source import wire,check,digest


def get(key):
    return json.loads(Path(f"reg100_{key}.json").read_bytes())


def review_arm(data,idx):
    lengths=range(24,65 if idx==1 else 129,8)
    counts=[Counter() for _ in lengths]
    terminal={}
    for row in data:
        seed=row[0]
        pin,events=row[idx]
        check(len(pin)==64 and len(events) in range(1,len(lengths)+1) and int(pin,16)>0)
        for j,(n,info,checklist) in enumerate(events):
            check(n==lengths[j])
            t=counts[j]
            t["attempted"]+=1
            if info[0]!="ok":
                check(len(events)==j+1 and seed not in terminal)
                terminal[seed]=[n,info]
                t[info[0]]+=1
                break
            check(len(info)==5 and len(checklist)==9)
            check((idx==1 and info[1]==n and info[2]<=10**6 and info[4]>0) or
                  (idx==2 and 0<=info[1]<=256 and 0<=info[3]<=10**8 and info[4]>=500000))
            new=8 if j else 0
            check(checklist[:5]==[n-new,new,n,n,n])
            check(checklist[5]==9*(n+checklist[6]) and checklist[6]%n==0 and n<=checklist[6]<=7*n)
            check(checklist[7]>=0 and checklist[8]>0)
            if idx==2:
                check(checklist[8]>=3696937)
            t["success"]+=1
            t["peak_norm"]=max(t["peak_norm"],info[3])
            t["min_gap"]=min(t.get("min_gap",checklist[8]),checklist[8])
            t["queries"]+=n
            t["mac"]+=checklist[5]
            t["pairs"]+=checklist[6]
        else:
            check(len(events)==len(lengths))
    stages=[]
    for i,(n,v) in enumerate(zip(lengths,counts,strict=True)):
        check(v["attempted"]==(128 if not i else counts[i-1]["success"]))
        stages.append(dict(n=n,unreached=128-v["attempted"],**v))
    return dict(stages=stages,terminal=terminal)


def review():
    results={}
    summary=get("summary")
    check(summary["boundary"]=={"checked":721,"rejected":598})
    for group,first in (("known",20259),("fresh",20387)):
        files=[get(f"{group}{i}") for i in range(8)]
        check(all(len(f)==16 for f in files))
        rows=sum(files,[])
        check([v[0] for v in rows]==list(range(first,first+128)))
        check(digest(rows)==summary[group]["source"])
        eq,sign=[review_arm(rows,j) for j in (1,2)]
        a,b=eq["stages"],sign["stages"]
        check(summary[group]["scores"]==[[r["n"],a[j].get("success",0) if j<6 else None,
                                           r.get("success",0)] for j,r in enumerate(b)])
        passed=(a[5].get("success")==128 and b[7].get("success")==128
                and b[5]["peak_norm"]<a[5]["peak_norm"])
        results[group]=dict(equality=eq,sign=sign,passed=passed)
    return results


if __name__=="__main__":
    sys.stdout.buffer.write(wire(review()))
