import json
from math import sqrt
from .run import HERE


def read(name="results"):
    return json.loads((HERE/(name+".json")).read_bytes())


def summary(rows,key):
    vals = [r["profiles"][key] for r in rows]
    deltas = [v["net"]-r["profiles"]["gate"]["net"] for v,r in zip(vals,rows,strict=True)]
    cols = ("pre","transmitted","sales","extra","lost","recovered","changed","up","down",
            "fee","background","net","writes","net8","net32")
    return [sum(v[k] for v in vals) for k in cols]+[sum(v["step"] is not None for v in vals),
                                                  sum(d>0 for d in deltas),min(deltas),max(deltas)]


def timing(c):
    output = {"total":c["total"],"phases":{}}
    for key in c["original"]["market"]:
        stages = {}
        for phase in ("predict","update","error","projection","market"):
            rows = []
            for name in ("original","exchanged"):
                a = c[name]
                if phase in ("projection","market"):
                    rows.extend(a[phase][key])
                elif key in a["fitting"]:
                    rows.extend(a["fitting"][key][phase])
            if rows:
                stages[phase] = list(map(sum,zip(*rows,strict=True)))
        output["phases"][key] = stages
    return output


def display():
    x = read()
    for name in ("original","exchanged"):
        p = x[name]
        for rows in (p[:1],p[1:]):
            print(name,len(rows))
            for key in x["rules"]:
                print(key,summary(rows,key))
            for rule in p[0]["learning"]:
                for phase in ("cold","repeat"):
                    n,err = map(sum,zip(*(r["learning"][rule][phase] for r in rows),strict=True))
                    print(rule,phase,n,round(sqrt(err/n/x["squared_error_divisor"]),4) if n else None)
    for c in read("timing"):
        print(c["total"])
        for key in x["rules"]:
            print(key,[[round(y/1e6,3) for y in fees] for fees in c["phases"][key].values()])


if __name__ == "__main__":
    display()
