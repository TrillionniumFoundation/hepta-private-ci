from fractions import Fraction
import json
from .run import HERE
from .verify import PROFILES,STEPS


def read(name="results"):
    return json.loads((HERE/(name+".json")).read_bytes())


def costs(panels,key):
    rows = [p[key] for p in panels]
    m = sum(row["writes"]-2079 for row in rows)
    net = sum(row["net"] for row in rows)
    return [sum(row[k] for row in rows) for k in ("sales","wire")]+[
        m,net,str(Fraction(net,m)) if m and net>0 else "-"]+[sum(row["adjusted"][i] for row in rows) for i in (1,2)]


def percent(x):
    y = sorted(x)
    return [round(y[(q*len(y)-1)//100]/1e6,3) for q in (50,95)]


def timing(rows):
    sample = lambda k:[d[STEPS.index(k)] for r in rows for d in r["delays"]]
    mean = lambda k:round(sum(k)/(len(rows)*1e6),2)
    out = [mean(r["complete"][0] for r in rows),mean(r["total_cpu"] for r in rows)]
    if "delays" in rows[0]:
        out.extend([percent(sample(k)) for k in ("terminal_read","ack_read","close_read")])
        out.append(percent(a-b for a,b in zip(sample("ack_read"),sample("report_read"),strict=True)))
    return out


def display():
    x = read()
    for name in ("original","exchanged"):
        p = x[name]["observed"]["panels"]
        for key in PROFILES:
            print(name,key,costs(p[:1],key),costs(p[1:],key))
    for name in ("time","time_repeat"):
        x = read(name)
        print(name,x["total"])
        for key in ("support",*[f"{key}_{end}" for key in PROFILES if key != "support" for end in ("prior","joined")]):
            print(key,*timing(x["original"]["ipc"][key]+x["exchanged"]["ipc"][key]))


if __name__ == "__main__":
    display()
