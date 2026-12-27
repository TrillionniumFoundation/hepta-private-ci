"""Run-length factorization of clocks and invariant counts."""
from .run import lock
from ..direct_repeated.study import check
from prefix import encoded
import sys,json


def factor(obj,expand=False):
    check(obj["source"]==lock(),"source")
    for x in obj["domains"].values():
        if expand:
            table = x.pop("table")
            records = []
            for name,j in table["sequence"]:
                entry = table["arms"][name]
                params = dict(zip(entry["fields"],entry["samples"][j],strict=True))
                records.append(dict(**entry["static"],**params))
            x["runs"] = records
        else:
            rows = x.pop("runs")
            check(len(rows)==48,"run count")
            arms = {}
            key = lambda q:q["mode"]+"/"+str(q["width"])
            for name in sorted({key(q) for q in rows}):
                subset = [q for q in rows if key(q)==name]
                keys = sorted(subset[0])
                check(len(subset)==6 and all(sorted(q)==keys for q in subset),"shape")
                static = {k:subset[0][k] for k in keys if all(q[k]==subset[0][k] for q in subset)}
                fields = [k for k in keys if k not in static]
                arms[name] = dict(static=static,fields=fields,samples=[[q[k] for k in fields] for q in subset])
            x["table"] = dict(arms=arms,sequence=[(key(q),q["rep"]+1) for q in rows])
    return obj


if __name__=="__main__":
    raw = sys.stdin.buffer.read()
    blob = encoded(factor(json.loads(raw)))
    check(encoded(factor(json.loads(blob),True))==raw.strip(),"round trip")
    print(blob.decode())
