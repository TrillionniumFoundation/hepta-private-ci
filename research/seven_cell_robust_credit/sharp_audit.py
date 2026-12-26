"""Deduce alternative scores from single-action receipts. Does not import task or label readers."""
from collections import Counter
from pathlib import Path
import json
import sys

from sharp import FREE,Kernel,LOCK,check
from sense_prepare import HERE,digest,dump,pin,put


def read(name):
    return json.loads((HERE/name).read_bytes())


def events(folder,phase):
    check(phase in ("B","C","S"),"phase")
    note = read("sharp_observe.json")
    record = note["phases"][phase]
    check(note["source"]==digest(HERE/"sharp_observe.py") and
          record["packet"]==digest(folder/phase) and note["arms"][0]=="joint","projection")
    rows = json.loads((folder/phase).read_bytes())
    check(len(rows)==record["rows"],"length")
    return note["arms"],rows


def outcome(phase,rows,alt):
    n = len(alt)
    check(n==len(rows),"axis")
    gap = sum(r-q for (_,_,_,r),q in zip(rows,alt,strict=True))
    macro = sum(w*(r-q) for (w,_,_,r),q in zip(rows,alt,strict=True))
    den = sum(row[0] for row in rows)
    hits = sum(int(r==10000)-int(q==10000) for (_,_,_,r),q in zip(rows,alt,strict=True))
    wins = sum(int(r>q)-int(r<q) for (_,_,_,r),q in zip(rows,alt,strict=True))
    if phase=="B":
        accepted = gap>=100*n and hits>=0 and macro>=0
    elif phase=="C":
        accepted = gap>100*n and macro>100*den and hits>=0 and wins>0
    else:
        check(phase=="S","phase")
        accepted = gap>=0 and hits>=0
    return dict(gap=gap,mean=round(gap/(10000*n),10),macro=round(macro/(10000*den),10),
                weighted=macro,hits=hits,balance=wins,accept=accepted)


def contrast(phase,rows,intervals):
    low,high = zip(*intervals,strict=True)
    worst = outcome(phase,rows,high)
    best = outcome(phase,rows,low)
    check(all(worst[k]<=best[k] for k in ["gap","weighted","hits","balance","accept"]),"monotone")
    width = [b-a for a,b in intervals]
    stats = Counter()
    for (_,_,acts,r),(a,b) in zip(rows,intervals,strict=True):
        check(0<=a<=b<=10000,"bounds")
        kind = "win" if r>b else "loss" if r<a else "tie" if a==b else "uncertain"
        stats[kind] += 1
    return dict(worst=worst,best=best,unknown=sum(x>0 for x in width),span=sum(width),stats=stats,
                state="yes" if worst["accept"] else "unknown" if best["accept"] else "no")


def assess(phase,rows,arms,matrix):
    cols = {}
    for j,arm in enumerate(arms[1:],1):
        pairs = [line[j] for line in matrix]
        cols[arm] = dict(contrast(phase,rows,pairs),
                         different=sum(v[2][j]!=v[2][0] for v in rows))
    active = list(cols) if phase=="C" else ["majority"]
    # A forced failure against one control suffices. Otherwise there can be joint constraints.
    forced = [k for k in active if cols[k]["state"]=="no"]
    proved = all(cols[k]["state"]=="yes" for k in active)
    return dict(arms=cols,forced=forced,proved=proved,intervals=pin(dump(matrix)))


def run(image,folder,out):
    api = Kernel(image)
    out.mkdir(mode=0o700)
    results = {}
    try:
        for p in "BCS":
            names,rows = events(folder,p)
            check(len(names)==len(set(names))==10,"arms")
            modes = {}
            for label in ("open","closed"):
                intervals = []
                for cost,n,acts,r in rows:
                    check(0<=n<=12 and len(acts)==len(names) and all(0<=m<1<<n for m in acts)
                          and isinstance(cost,int) and cost>=1,"visible data")
                    size = n if label=="closed" else FREE
                    estimates = [api.interval(size,acts[0],a,r) for a in acts]
                    check(estimates[0]==(r,r),"factual")
                    intervals.append(estimates)
                modes[label] = assess(p,rows,names,intervals)
                put(out/(p+"."+label),dump(intervals))
            results[p] = modes
        return dict(phases=results,kernel=LOCK,counts=api.counts,
                    inputs={k:digest(HERE/k) for k in ("sharp.py","sharp_check.json","sharp_observe.json","sharp_audit.py")})
    finally:
        api.close()


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
