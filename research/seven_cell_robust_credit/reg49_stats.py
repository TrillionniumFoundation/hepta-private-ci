"""Process and wall time of the four resident sections, paired in original order."""
import json
from pathlib import Path
from statistics import median
import sys

from lineage_source import check,digest,wire
from reg47_timer import ORDER

FROZEN="4a34b18f9730ade540b0c130b317f5ae2d14fa60634c3271309edd3d4806d3f0"
VARIANTS=("reg48_warm","reg49_memo","reg49_warm")
PHASES=("fit","query","update","output")


def read(records):
    work={k:[] for k in "ENR"}
    runs=records["runs"]
    check(len(runs)==36 and records["outputs"]==FROZEN)
    for i,order in enumerate((*ORDER,*reversed(ORDER))):
        group=runs[3*i:3*i+3]
        check("".join(k for k,t in group)==order)
        for k,t in group:
            check(set(t)==set(PHASES) and all(len(pair)==2 for pair in t.values()))
            cpu,wall=map(sum,zip(*t.values(),strict=True))
            check(min(cpu,wall)>0)
            work[k].append([cpu,wall,*[t[h][0] for h in PHASES]])
    per_arm={k:list(map(median,zip(*vs,strict=True))) for k,vs in work.items()}
    ratios={}
    for k in "ER":
        sums=[]
        for j in (0,1):
            v=[n[j]/baseline[j] for n,baseline in zip(work["N"],work[k],strict=True)]
            sums.append(dict(median=median(v),wins=sum(x<1 for x in v),
                             low=min(v),high=max(v),leave=max(median(v[:i]+v[i+1:]) for i in range(len(v)))))
        ratios[k]=sums
    return dict(digest=digest(records),per_arm=per_arm,ratios=ratios)


def run(folder):
    fingerprint=set()
    data={}
    for host in "rp":
        grouped={}
        for variant in VARIANTS:
            raw=json.loads((folder/f"{variant}_{host}.json").read_bytes())
            fingerprint.add(raw["features"])
            grouped[variant]=read(raw)
        data[host]=grouped
    check(len(fingerprint)==1)
    return dict(input=fingerprint.pop(),output=FROZEN,measurements=216,hosts=data)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(Path(sys.argv[1]))))
