"""Recheck every stage, without the original training process or a numerical library."""
import sys,json
from pathlib import Path
from lineage_source import check,digest,wire


def read(name):
    return json.loads(Path("reg98_"+name+".json").read_bytes())


def review():
    summary=read("summary")
    check(summary["boundary"]=={"checked":721,"rejected":598})
    findings={}
    for part,seeds in [("known",[20172,20175,20219,20255]),("fresh",list(range(20259,20387)))]:
        data=sum([read(part+str(j)) for j in range((len(seeds)+31)//32)],[])
        check([r[0] for r in data]==seeds)
        check(summary[part]==dict(n=len(data),passes=sum(r[1] for r in data),refused=sum(r[2] for r in data),
              failed=[r[0] for r in data if not r[1]],source=digest(data)))
        stages=[]
        for idx,n in enumerate(range(24,65,8)):
            records=[]
            for seed,ok,refused,pin,items in data:
                check(ok==refused==1 and len(items)==6 and len(pin)==64 and int(pin,16)>0)
                size,stats,candidate,adam=items[idx]
                check(n==size==stats["rank"] and stats["sigma"]>0 and 0<=stats["err"]<=10**6)
                check(stats["delta"]>=0)
                new=8 if idx else 0
                check(candidate[:5]==[n-new,new,n,n,n] and candidate[-1]>0)
                for x in (candidate,adam):
                    check(len(x)==9 and x[5]==9*(n+x[6]) and x[6]%n==0 and n<=x[6]<=7*n)
                    check(x[7]>=0 and 0<=x[0]<=n-new and 0<=x[1]<=new)
                    check(0<=min(x[2:5])<=max(x[2:5])<=n)
                check(candidate[5:7]==adam[5:7])
                records.append((stats,candidate,adam))
            def counts(i):
                items=[r[i] for r in records]
                return list(map(sum,zip(*(r[:7] for r in items),strict=True)))+[
                        max(r[7] for r in items),min(r[8] for r in items)]
            stages.append(dict(n=n,edit=counts(1),replay=counts(2),
                          sigma_min=min(r[0]["sigma"] for r in records),
                          delta_max=max(r[0]["delta"] for r in records),
                          err_max=max(r[0]["err"] for r in records)))
        times=[]
        for host in ("r","p"):
            t=read("timing_"+host)[part]
            check(set(t)=={"trial","convert","adam","exact","trial_verify","adam_verify"} and min(t.values())>0)
            times.append([t["convert"]+t["trial"],t["adam"],t["exact"],t["trial_verify"],t["adam_verify"]])
        findings[part]=dict(stages=stages,ns=times,passed=all(row[0]<row[1] for row in times))
    return findings


if __name__=="__main__":
    sys.stdout.buffer.write(wire(review()))
