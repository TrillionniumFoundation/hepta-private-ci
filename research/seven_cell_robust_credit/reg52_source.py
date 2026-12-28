"""Rebuild a third-generation problem with separate coefficients for the two historical batches."""
from collections import Counter
from pathlib import Path
import json
import sys

from lineage_rule import predict
from lineage_source import check,digest,wire
from metro_mix import SUPPORT
from nyc_update import session
from reg50_score import readlock
from reg50_source import SITES,manifest,sample


def build(ab,c,folder):
    lock,table=readlock(folder)
    raw=json.loads((folder/"reg50_results.json").read_bytes())
    check(digest(raw)=="6f21426444b828b022d3f04cc788433ad1a3f323f51a886efd0abd57d0c5e73c")
    check(manifest(ab,"AB")==lock["registry"] and manifest(c,"C")==raw["calendar"])
    rows=json.loads((folder/"reg50_rows.json").read_bytes())
    check(digest(rows)==raw["files"]["reg50_rows.json"][1])
    result={}
    for s in SITES:
        frame,_=sample(ab,s,3,c)
        visible={k:frame[k] for k in "AB"}
        model,groups,case=session(visible)
        path=case["used"].tolist()
        r=table[s,3]
        check(not case["empty"] and digest(visible)==r["ab"] and digest(path)==r["audit"]["actions"])
        frequency=Counter(tuple(z) for day in frame["C"] for z in day)
        v=[[predict(model,k),frequency[k+(0,)],frequency[k+(1,)]] for k in SUPPORT]
        scores,=[row for row in rows if row["site"]==s and row["g"]==3]
        check(sum(a+b for p,a,b in v)==scores["n"])
        result[s]=dict(path=path,heads=v,reset=scores["loss"]["reset"],
                       moments=[table[s,g]["audit"]["last"] for g in (3,1,2)])
    return result


if __name__=="__main__":
    sys.stdout.buffer.write(wire(build(*map(Path,sys.argv[1:]))))
