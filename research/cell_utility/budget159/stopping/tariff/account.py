"""Recalculate paired counts, including all shared charges, from both process logs."""
import json
from pathlib import Path
from statistics import median

from ...reproduce import require
from .envelope import LAST

HERE = Path(__file__).parent
UNITS = ("cpu_ns","wall_ns")


def report():
    def load(name):
        return json.loads((HERE/(name+".json")).read_bytes())
    clocks = [load(name) for name in ("times","times_repeat")]
    outcome = load("results")
    require([v["reverse"] for v in clocks]==[False,True],"order")
    for c in clocks:
        for u in UNITS:
            require(sum(c[k][u] for k in ("build","pool","linear","stack","checking","convert","recapture"))
                    ==c["common"][u],"inputs")
    out = {}
    for n,group in outcome["sizes"].items():
        paired = []
        for c in clocks:
            cycles = c["cycles"][n]
            for entry in cycles["logs"]:
                records = entry["clocks"]
                paired.append(records)
                require(sorted(entry["order"])==list("ABCD"),"paired")
                for u in UNITS:
                    cost = c["common"][u]+sum(c["write"][str(i)][u] for i in group["models"])
                    require(cost==cycles["common"][u],"charges")
                    for m,r in records.items():
                        require(cost+r["query"][u]==r["total"][u] and r["query"][u]>0,"total")
        require(len(paired)==8,"balanced")
        table = {}
        for scope in ("query","total"):
            def ahead(row,against):
                a,b = (99,100) if scope=="total" else (1,1)
                return all(b*row["C"][scope][u]<=a*row[k][scope][u] and
                           row["C"][scope][u]<row[k][scope][u] for k in against for u in UNITS)
            wins = {s:sum(ahead(r,s) for r in paired) for s in ("A","B","D","BD")}
            middle = {m:{u:median(row[m][scope][u] for row in paired) for u in UNITS} for m in "ABCD"}
            table[scope] = dict(median_ns=middle,wins=wins,passed=wins["BD"]>=6)
        out[n] = table
    premium = [{u:c["stack"][u]+c["checking"][u] for u in UNITS} for c in clocks]
    main = out[str(LAST+1)]
    return dict(sizes=out,stack_and_proof_ns=premium,hot=main["query"]["passed"],
                one_percent_inclusive=main["total"]["passed"],independent_cold_starts=False)


if __name__=="__main__":
    print(json.dumps(report(),indent=2,sort_keys=True))
