"""Regenerate all seven worlds and check each withdrawal against the public rule."""
from pathlib import Path
from fractions import Fraction as F
import json
from .owner import collect,complete,check,CASES,STAMPS,H
from .policy import analyze,ALL,FAST,CLOSE,DIRECT,EARLY,CUT

HERE=Path(__file__).resolve().parent


def data(k):
    return json.loads((HERE/(k+".json")).read_bytes())


def size(x):
    return len(json.dumps(x,separators=(",",":")).encode())


def verify(public=None):
    seed=(HERE/"seed.txt").read_text().strip()
    first=data("initial")
    extra=data("extra")
    allocation=data("allocation")
    first_rows=first["rows"]
    second_rows=extra["rows"]
    for i in ALL:
        request=allocation["schedule"][i]
        check(collect(seed,i)==first_rows[i])
        check(complete(seed,i,request)==second_rows[i])
        check(first["traffic"][i]==[size([seed,i]),size(first_rows[i])+1])
        check(extra["traffic"][i]==[size([seed,i,request]),size(second_rows[i])+1])
    check(analyze(first_rows)==allocation)
    final=analyze(first_rows,second_rows)
    check(final==data("results"))
    if public is not None:
        fast=public.plan(64,F(1,250))
        clean=public.plan(1,F())
        check([FAST,CLOSE,DIRECT,EARLY,CUT]==[fast["enable"],fast["stop"],clean["enable"][1:3],
                                             clean["stop"][1:3],public.CUT])
    prices={}
    for name in CASES:
        line=final["report"][name]
        prices[name]=str(F(line["direct_reads"]-line["paid"],line["proxies"]))
        if public is not None:
            rows=[v[name][:2] for v in first_rows]
            need=[v[name] for v in second_rows] if line["additional"] else None
            result=public.panel(rows,extra=need)
            check(list(map(list,result["first"]))==line["first"] and result["choices"]==line["test"])
            check(result["topup"]==[r.get(name,0) for r in allocation["schedule"]])
            blind=[(0,0)]*6
            for j,n in enumerate(STAMPS):
                for omit in range(6):
                    chosen=[v[name][2][j] for i,v in enumerate(first_rows) if i!=omit]
                    hits=sum(chosen)
                    blind[omit]=public.update(blind[omit],[0]*4,[n*len(chosen)-hits,hits],fast,clean)
                if all(x*y for x,y in blind):
                    break
            check([int(a==1)-int(b==1) for a,b in blind]==line["direct"] and 5*n==line["direct_reads"])
    return dict(prices=prices,bytes=sum(sum(p) for stage in (first,extra) for p in stage["traffic"]),
                stages_ms=[first["elapsed_ms"],extra["elapsed_ms"]])


if __name__=="__main__":
    import randomized_audit
    print(json.dumps(verify(randomized_audit),sort_keys=True,indent=2))
