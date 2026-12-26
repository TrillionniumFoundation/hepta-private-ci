from collections import Counter
import json
from .run import HERE


def read(name="results"):
    return json.loads((HERE/(name+".json")).read_bytes())


def aggregate(rows,k,fields):
    return dict(zip(fields,map(sum,zip(*(r["methods"][k]["counts"] for r in rows),strict=True)),strict=True))


def display():
    x = read()
    for name in ("original","exchanged"):
        d = x[name]["observed"]
        p = d["panels"]
        for rows in (p[:1],p[1:]):
            print(name,len(rows))
            trace = [t for r in rows for t in r["observed"] if t]
            print(Counter((t[0],tuple(t[1]),tuple(int(bool(s)) for s in t[2])) for t in trace))
            entries = [item for r in rows for day in r["sizes"] for item in day]
            print("peak prior / last",list(map(max,zip(*entries,strict=True))))
            print("candidate rows",list(map(sum,zip(*(r["candidates"] for r in rows),strict=True))))
            print("bounds",list(map(sum,zip(*(t[1] for t in trace),strict=True))))
            for k in d["rules"]:
                print(k,aggregate(rows,k,d["fields"]))
                if k!="gate":
                    j = d["fields"].index("net")
                    gains = [r["methods"][k]["counts"][j]-r["methods"]["gate"]["counts"][j] for r in rows]
                    print("versus gate",sum(gains),sum(g>0 for g in gains),min(gains),max(gains))
    for fn in ("time","time_repeat"):
        t = read(fn)
        print(fn,t["total"],*[sum(v[0] for v in t[name]["observe_and_publish"])
                           for name in ("original","exchanged")])


if __name__ == "__main__":
    display()
