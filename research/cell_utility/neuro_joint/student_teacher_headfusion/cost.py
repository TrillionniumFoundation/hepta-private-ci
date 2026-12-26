"""Cost of one task at every version, versus matched statistics, in success units per byte."""
from fractions import Fraction
import json
from pathlib import Path
import sys

from . import score as o

s,z,c,check=o.s,o.z,o.c,o.check
BASE=o.f.HERE


def interval(diff,fee):
    # Intersection of diff - c*fee > 0 with c >= 0.
    if not fee:
        return "all" if diff>0 else "empty"
    crossing=diff/fee
    if fee>0:
        return "[0,"+str(crossing)+")" if crossing>0 else "empty"
    return "all" if crossing<0 else "("+str(crossing)+",inf)"


def gross(row):
    i,_,_,cycle,end,forward,reverse=row[:7]
    check(i==cycle==end and forward==reverse)
    return i+forward+reverse


def compute(report,transport):
    check(report["actions"]==transport["archive"])
    table={}
    for k,channel in transport["cohorts"].items():
        bill=channel["head"]["transferred"]-channel["statistics"]["transferred"]
        panels={}
        for key,panel in report["panels"].items():
            mass=panel["mass"]
            common=gross(panel["pooled"])
            gains=[]
            for row in panel["cohorts"][k][:2]:
                a=Fraction(gross(row)-common,mass)
                gains.append([str(a),interval(a,bill)])
            panels[key]=gains
        adversarial={}
        for mode,items in report["line"].items():
            rows=[]
            u=report["panels"]["line/"+mode+"/canonical"]
            v=report["panels"]["line/"+mode+"/literal"]
            check(u["mass"]==v["mass"])
            for j in range(2):
                canonical=Fraction(panels["line/"+mode+"/canonical"][j][0])
                literal=Fraction(panels["line/"+mode+"/literal"][j][0])
                first=min(t["cohorts"][k][j][0]-t["pooled"][0] for t in (u,v))
                worst=Fraction(first+2*items[k][j][4],u["mass"])
                fixed=min(canonical,literal)
                check(worst<=fixed)
                rows.append([str(fixed),interval(fixed,bill),str(worst),interval(worst,bill)])
            adversarial[mode]=rows
        table[k]=dict(bytes=bill,panels=panels,robust=adversarial)
    return dict(methods=z.KINDS,fields=("total_expected_delta","prices"),
                robust=("fixed_delta","fixed_prices","variable_delta","variable_prices"),cohorts=table)


if __name__=="__main__":
    check(len(sys.argv)==1)
    print(json.dumps(compute(*(json.loads((BASE/name).read_bytes()) for name in ("score.json","transfer.json"))),
                     sort_keys=True,separators=(",",":")))
