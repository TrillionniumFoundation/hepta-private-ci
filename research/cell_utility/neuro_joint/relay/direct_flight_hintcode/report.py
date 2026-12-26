import json
from .run import HERE


def read(name="results"):
    return json.loads((HERE/(name+".json")).read_bytes())


def ledger(row,fields):
    return dict(zip(fields,row["counts"],strict=True))


def summarize(data,prior,name,key,which):
    panels = data[name][key]
    old = prior[name]["observed"]
    pairs = list(zip(panels,old["panels"],strict=True))[which]
    u = list(map(sum,zip(*(p["up"] for p,_ in pairs),strict=True)))
    d = list(map(sum,zip(*(p["down"] for p,_ in pairs),strict=True)))
    ledger_rows = []
    for entry,previous in pairs:
        v = ledger(previous["methods"][key],old["fields"])
        gate = ledger(previous["methods"]["gate"],old["fields"])
        n = v["net"]
        general = n+sum(e[0]-e[1] for e in entry.values())
        short = n+sum(e[0]-e[2] for e in entry.values())
        margin = short-gate["net"]
        budget = n-gate["net"]+entry["up"][0]+entry["down"][0]
        ledger_rows.append([v["hit"],n,general,short,short-8*v["messages"],
                            short-32*v["messages"],margin,budget,int(margin>0)])
    totals = list(map(sum,zip(*ledger_rows,strict=True)))
    gains = [e[6] for e in ledger_rows]
    return u,d,totals,min(gains),max(gains)


def display():
    data = read()
    for name in ("original","exchanged"):
        for key in data[name]:
            prior = read("../direct_flight_"+("half" if key=="one" else "hint")+"/results")
            for which in (slice(1),slice(0,1)):
                print(name,key,which,*summarize(data,prior,name,key,which))
    for timing in ("time","time_repeat"):
        print(timing,read(timing))


if __name__=="__main__":
    display()
