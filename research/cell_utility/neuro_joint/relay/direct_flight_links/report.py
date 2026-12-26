import json
from .run import HERE


def read(name="results"):
    return json.loads((HERE/(name+".json")).read_bytes())


def comparison(d,rows,key,base):
    at = d["fields"].index("net")
    i = d["policies"].index(key)
    j = d["policies"].index(base)
    delta = [r["values"][key][at]-r["values"][base][at] for r in rows]
    all_events = [event for r in rows for event in r["events"]]
    new = sum(bool(e[i]) and not e[j] for e in all_events)
    gone = sum(bool(e[j]) and not e[i] for e in all_events)
    return [sum(delta),sum(g>0 for g in delta),sum(g<0 for g in delta),min(delta),max(delta),new,gone]


def display():
    x = read()
    for name in ("original","exchanged"):
        d = x[name]["observed"]
        for rows in (d["rows"][:1],d["rows"][1:]):
            print(name,len(rows))
            for key in d["policies"]:
                values = list(zip(*(r["values"][key] for r in rows),strict=True))
                sums = dict(zip(d["fields"],map(sum,values),strict=True))
                print(key,sums,"peak",max(values[d["fields"].index("peak")]))
                comparisons = ("gate","private","all")
                if key.startswith("learn"):
                    comparisons += tuple(c+key[-1] for c in ("ring","rolling","rotate"))
                for base in comparisons:
                    print("versus",base,comparison(d,rows,key,base))
    for fn in ("time","time_repeat"):
        print(fn,read(fn)["total"])


if __name__=="__main__":
    display()
