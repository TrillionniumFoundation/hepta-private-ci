"""Measure event pairings once the interval calculation has been frozen."""
from collections import defaultdict
from pathlib import Path
import sys
import order_feedback as f


def measure(archive,tele):
    out = {}
    observed = defaultdict(list)
    base = f.evaluate

    def paired(r,options):
        for i,m in enumerate(("cue","path")):
            hits = [int(options[k][i]==(r.target,True)) for k in ("same","all")]
            observed[(m,r.number)].append(hits)
        return base(r,options)

    f.evaluate = paired
    try:
        for d,rows,split in f.u.recordset(archive,tele):
            for h,teacher in enumerate(f.u.NAMES):
                train = [r for r in rows if r.group in split[0] and r.owner!=h]
                test = [r for r in rows if r.group in split[2] and r.owner==h]
                seen = {}
                for r in test:
                    seen[r.group] = min(r.number,seen.get(r.group,r.number))
                observed.clear()
                summary = f.replay(train,test)
                by_model = {}
                for m in ("cue","path"):
                    res = {}
                    for k,cell in summary.items():
                        labels = observed[m,int(k)]
                        cases = [r for r in test if r.number==int(k)]
                        f.check(len(labels)==len(cases))
                        counts = {"new":[0]*4,"repeat":[0]*4}
                        for r,(a,b) in zip(cases,labels,strict=True):
                            counts["new" if seen[r.group]==r.number else "repeat"][2*a+b] += 1
                        for t,(a,b,c,e) in counts.items():
                            f.check(a+b+c+e==cell[t][m+"/same"][0])
                            f.check(c+e==cell[t][m+"/same"][1] and b+e==cell[t][m+"/all"][1])
                        res[k] = counts
                    by_model[m] = res
                out[d+"/"+teacher] = by_model
    finally:
        f.evaluate = base
    return out


if __name__=="__main__":
    print(f.u.tc.wire(measure(*map(Path,sys.argv[1:]))),end="")
