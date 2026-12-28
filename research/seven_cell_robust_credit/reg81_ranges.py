"""Conditional identification regions for records missing complete labels."""
from fractions import Fraction as F
import json
from pathlib import Path
import sys
from lineage_source import check,digest,wire
from reg80_review import risk

ROOT=Path(__file__).resolve().parent


def read(name):
    return json.loads((ROOT/(name+".json")).read_bytes())


def ranges(table,n,rows):
    possible={k:{name:risk(vec,n,k) for name,vec in table.items()}
              for k in {x for item in rows for x in range(item["low"],item["high"]+1)}}
    def bounds(f):
        total=[F(0),F(0)]
        for row in rows:
            v=[f(possible[k]) for k in range(row["low"],row["high"]+1)]
            total[0]+=min(v)
            total[1]+=max(v)
        return [str(x/len(rows)) for x in total]
    return dict(directories=len(rows),loss={i:bounds(lambda r:r[i]) for i in table},
                difference={i:bounds(lambda r:r["finite"]-r[i]) for i in table if i!="finite"})


def run():
    score=read("reg81_score")
    data=read("reg81_join")
    frame=read("reg80_frame")
    subset=read("reg81_subset")
    check(subset==data["subset"] and digest(subset)==score["labels"])
    check(score["scores"]["multilingual"]==read("reg80_score")["scores"]["multilingual"])
    out={}
    for field,entries in data["reports"].items():
        meta=frame[field]
        result=score["scores"][field]
        n=len(meta["ids"])
        unique={}
        for r,(path,h,size) in zip(entries,meta["submissions"],strict=True):
            check(0<=r["low"]<=r["high"]<=n)
            if h in unique:
                check((r["low"],r["high"])==(unique[h]["low"],unique[h]["high"]))
            if r["low"]==r["high"]:
                check(result["details"][str(r["i"])]["k"]==r["low"])
            unique[h]=r
        out[field]=dict(all=ranges(result["table"],n,entries),
                        unique=ranges(result["table"],n,list(unique.values())))
    return dict(report=out,source=digest(data))


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run()))
