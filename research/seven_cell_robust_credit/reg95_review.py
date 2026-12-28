"""Reconstruct the registered decision from raw counts using the standard library."""
from pathlib import Path
import json,sys
from lineage_source import digest,wire,check


def read(name):
    return json.loads(Path("reg95_"+name+".json").read_bytes())


def review():
    summary=read("summary")
    check(summary["boundary"]==dict(checked=721,rejected=598))
    timing=[read("timing_"+host) for host in ("r","p")]
    rows={}
    for key in ("small","8","16","24","32","48"):
        data=read(key)
        small=key=="small"
        seeds=([1103,1109,1117,1123,1129]+list(range(20003,20131))) if small else list(range(20131,20259))
        check([r[0] for r in data]==seeds)
        d=33 if small else 1+int(key)
        n=32 if small else 40
        all_hits=[24,24,0,0,n-24,n-24,0,0]+[24]*3+[n-24]*3
        for r in data:
            check(len(r)==17 and 0<=r[1]<=24 and 1<=r[2]<=64 and r[4]>=0 and r[5]>=0)
            check(len(r[16])==64 and type(r[16]) is str)
            if r[6] is not None:
                check(r[6]>=r[5] and r[3]>=0)
            check((r[6] is None)==(r[3]<=0))
            check(r[3]!=3000000)
            check(r[2]==64 or r[3]>3000000)
            check(r[7]==int(r[3]>3000000 and r[13]==all_hits))
            check(r[8]==int(r[14]==all_hits))
            check(r[11]==d*(n+r[12]) and r[12]%n==0 and n<=r[12]<=7*n)
            for vec in r[13:15]:
                check(len(vec)==14 and min(vec)>=0)
                for count,idx,start in ((24,0,8),(n-24,4,11)):
                    check(sum(vec[idx+1:idx+4])==count and vec[idx+1]<=vec[idx]<=count)
                    check(max(vec[start:start+3])<=count)
        def col(i):
            return [r[i] for r in data]
        def tally(i):
            return list(map(sum,zip(*col(i),strict=True)))
        check(summary[key]==dict(n=len(data),parent_old=sum(col(1)),passed=sum(col(7)),control=sum(col(8)),
              attempts=sum(col(2)),max_turns=max(col(2)),peaks=[max(col(i)) for i in (9,10)],
              mac=2*sum(col(11)),pairs=2*sum(col(12)),candidate=tally(13),other=tally(14),
              unsatisfied=[r[0] for r in data if not r[7]],source=digest(data)))
        check(all(set(t[key])=={"candidate","control","candidate_verify","control_verify","exact"}
                  and min(t[key].values())>0 for t in timing))
        cost=[[t[key][x] for x in ("candidate","control","exact","candidate_verify","control_verify")]
              for t in timing]
        rows[key]=dict(count=[sum(col(7)),sum(col(8))],ns=cost,gap_min=min(col(3)),
                       lower_peak=max(col(5)),no_positive_gap=col(6).count(None))
        if small:
            rows[key].update(delta_max=[max(col(4)),max(col(15))],
                             smaller=sum(r[4]<r[15] for r in data))
    main=rows["32"]
    return dict(results=rows,primary=main["count"][0]==128 and all(r[0]<r[1] for r in main["ns"]))


if __name__=="__main__":
    sys.stdout.buffer.write(wire(review()))
