"""Score only maps under the pre-C NYC lock. No selection logic or persistence."""
from hashlib import sha256
from fractions import Fraction
import json
from pathlib import Path
import sys

from lineage_rule import GRID
from lineage_score import MAIN,SWAPS,apply,pooled
from lineage_source import GEN,check,digest,wire
from nyc_source import SITES,events,manifest

LOCK="2f5c10a3fda3477ecf337c62e4f18de86ff89c5f8dbc4539f5fcae2136fd934b"


def locked(folder):
    raw=(folder/"nyc_lock.json").read_bytes()
    check(sha256(raw).hexdigest()==LOCK)
    spec=json.loads(raw)
    items={}
    for s in SITES:
        name=f"nyc_{s}.json"
        body=(folder/name).read_bytes()
        check([len(body),sha256(body).hexdigest()]==spec["files"][name])
        records=json.loads(body)
        check([r["g"] for r in records]==list(GEN) and all(r["site"]==s for r in records))
        items[s]=records
    return spec,items


def summary(rows,names):
    full=pooled(rows)
    drops={}
    passed=full["n"]>0 and all(full["advantage"][n]>0 for n in names)
    for site in SITES:
        subset=pooled([r for r in rows if r["site"]!=site])
        if not subset["n"]:
            passed=False
            drops[site]=dict(n=0)
            continue
        v={k:subset["advantage"][k] for k in names}
        drops[site]=dict(n=subset["n"],delta=v)
        passed&=min(v.values())>0
    return dict(full=full,delete=drops,strict=passed)


def run(ab,c,path):
    spec,table=locked(path)
    check(manifest(ab,"AB")==spec["registry"])
    current=manifest(c,"C")
    rows=[]
    charges={"new":[0,0],"external":[0,0]}
    keep=True
    for s,records in table.items():
        for r in records:
            g=r["g"]
            obj=events(ab,s,g,c)
            check(digest({part:obj[part] for part in ("A","B")})==r["ab"])
            weights={k:GRID[j] for k,j in r["choice"].items()}
            out=apply(obj,dict(used=weights,maps=r["maps"]))
            ok=out["n"]>=378 and min(out["per_day"])>0
            good=r["valid"] and not r["empty"] and ok
            out.update(site=s,g=g,ready=good,usable_c=ok,trained=not r["empty"])
            rows.append(out)
            for arm in charges:
                charges[arm]=[k+v for k,v in zip(charges[arm],r["paid"][arm],strict=True)]
            keep&=all(r["bank"]["new"]["old"])
    coverage=all(r["ready"] for r in rows)
    batches={g:summary([r for r in rows if r["g"]==g],SWAPS) for g in GEN}
    all_tasks=summary(rows,MAIN)
    tails={}
    for k in (*MAIN,*SWAPS,"free","train"):
        u=min((r for r in rows if r["n"]),
              key=lambda r:Fraction(r["loss"][k]-r["loss"]["new"],r["n"]))
        tails[k]=[u["site"],u["g"],u["n"],u["loss"][k]-u["loss"]["new"],
                  max(r["worst"].get(k,0) for r in rows)]
    return dict(lock=LOCK,calendar=current,rows=rows,charges=charges,within=spec["within"],
                all=all_tasks,batches=batches,keep=keep,coverage=coverage,
                descriptive_ready=pooled([r for r in rows if r["ready"]]),tails=tails,
                forecast=coverage and all_tasks["strict"],
                transfer=coverage and keep and all(batches[g]["strict"] for g in (2,3,4)))


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(*map(Path,sys.argv[1:]))))
