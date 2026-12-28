"""Rebuild the ordered forecast journal. Do not import the old or new reference label vectors."""
from hashlib import sha256
from pathlib import Path
import json,sys
from reg121_freeze import read,DOMAINS
from reg121_source import fetch,split
from reg123_source import split as suffix
from reg123_pair import combine,FRAME,PRIOR,MODEL,PIN
from lineage_source import wire,check,digest


def file(tag):
    raw=Path("reg123_"+tag+".json").read_bytes()
    obj=json.loads(raw)
    check(wire(obj)==raw)
    return obj


def confirm(prior,masked):
    data,ids=combine(prior,masked)
    f=file("frozen")
    cost=file("cost")
    check(f["pin"]==PIN and f["model"]==MODEL and f["frame"]==FRAME and f["prior"]==PRIOR)
    check(f["ab"]==digest(ids) and f["fixed"]==read("frozen")["fixed"])
    check(digest(f)==cost["frozen"] and cost["begin"]==0 and cost["end"]==1256)
    rows=f["results"]
    keys=[r[1] for r in data["tasks"]]
    check(len(rows)==len(keys)==1256 and f["orders"]==digest(keys))
    tape=sha256()
    for i,(uid,row) in enumerate(zip(keys,rows,strict=True)):
        p,g,q,h,miss,tokens,k=row
        check(all(type(v) is int for v in row))
        check({p,q,miss}<={0,1} and min(g,h)>=0 and max(g,h)<=16_000_000)
        check(not miss or h==16_000_000)
        check(k==1 and 0<tokens<16_384)
        tape.update(wire([i,uid,*row]))
    check(tape.hexdigest()==f["journal"])
    old=read("frozen")["results"]
    flips=[[i,int(row[0]!=old[j][0]),int(row[2]!=old[j][1])]
           for i,(j,row) in enumerate(zip(ids,rows[:192],strict=True))
           if row[0]!=old[j][0] or row[2]!=old[j][1]]
    x=cost["clock"]
    check(len(x)==6 and all(a[0]<b[0] and a[1]<=b[1] and a[2]<=b[2] for a,b in zip(x,x[1:])))
    def describe(indices):
        sub=[rows[j] for j in indices]
        return [len(sub),sum(r[0]!=r[2] for r in sub),sum(r[4] for r in sub)]
    parts={d:describe([j for j,r in enumerate(data["tasks"]) if j>=192 and r[0]==d]) for d in DOMAINS}
    return dict(prior=PRIOR,frame=FRAME,frozen=digest(f),old_prediction_changes=flips,
                calibration=describe(range(192)),fresh=parts,
                cpu_us=x[-1][1]+x[-1][2]-x[0][1]-x[0][2],child_cpu_us=x[-1][2]-x[0][2],
                fixed_cpu_us=x[2][1]-x[1][1],wall_ns=x[-1][0]-x[0][0],
                tokens_evaluated=sum(r[-2] for r in rows),tokens_generated=sum(r[-1] for r in rows))


if __name__=="__main__":
    if len(sys.argv)==1:
        raw=fetch()
        prev=split(raw)[0]
        frame=suffix(raw)[0]
    else:
        prev,frame=(json.loads(Path(p).read_bytes()) for p in sys.argv[1:])
    sys.stdout.buffer.write(wire(confirm(prev,frame)))
