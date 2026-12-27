"""Losslessly factor repeated fields. Preserve every clock and frame count."""
from .run import lock
from ..direct_repeated.study import check
from prefix import encoded
import sys,json


def factor(obj,expand=False):
    check(obj["source"]==lock(),"source")
    for d,x in obj["domains"].items():
        for v in x["variants"].values():
            if expand:
                table = v.pop("table")
                records = []
                for order in table["sequence"]:
                    m,j = order
                    entry = table["modes"][m]
                    records.append(dict(**entry["static"],**dict(zip(entry["fields"],entry["samples"][j],strict=True))))
                v["runs"] = records
            else:
                rows = v.pop("runs")
                check(len(rows)==30,"run count")
                modes = {}
                for mode in sorted({q["mode"] for q in rows}):
                    subset = [q for q in rows if q["mode"]==mode]
                    keys = sorted(subset[0])
                    check(len(subset)==6 and all(sorted(q)==keys for q in subset),"shape")
                    static = {k:subset[0][k] for k in keys if all(q[k]==subset[0][k] for q in subset)}
                    variable = [k for k in keys if k not in static]
                    modes[mode] = dict(static=static,fields=variable,samples=[[q[k] for k in variable] for q in subset])
                v["table"] = dict(modes=modes,sequence=[(r["mode"],r["rep"]+1) for r in rows])
    return obj


if __name__=="__main__":
    raw = sys.stdin.buffer.read()
    blob = encoded(factor(json.loads(raw)))
    check(encoded(factor(json.loads(blob),True))==raw.strip(),"round trip")
    print(blob.decode())
