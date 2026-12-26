from fractions import Fraction
import json
from .run import HERE
from .market import PROFILES


def read(name="results"):
    return json.loads((HERE/(name+".json")).read_bytes())


def summarize(panels,key):
    items = [p[key] for p in panels]
    support = sum(p["support"]["writes"] for p in panels)
    total = {k:sum(x[k] for x in items) for k in ("wire","writes","background","others","tools","sales","net")}
    count = total["writes"]-support
    maximum = Fraction(total["net"],count) if count > 0 and total["net"] > 0 else None
    add = [sum(x["adjusted"][j] for x in items) for j in range(3)]
    delay = [sum(x["delays"][j] for x in items) for j in range(4)]
    return [*total.values(),count,str(maximum),add,delay]


def timing(steps):
    fields = ["setup","exchange","disclosure","close"]
    mean = lambda numbers: round(sum(numbers)/(len(steps)*1e6),3)
    return [mean(x[k][0] for x in steps) for k in ("socketpairs","forked","closed","complete")]+[
            mean(x["total_cpu"] for x in steps)]+[mean(x["root"][k][0] for x in steps) for k in fields]+[
            mean(x["nodes_cpu"]["service"] for x in steps),sum(sum(x["reports"]) for x in steps)]


def display():
    x = read()
    for name in ("original","exchanged"):
        panels = x[name]["observed"]["panels"]
        for group in (panels[:1],panels[1:]):
            print(name,len(group))
            for key in PROFILES:
                print(key,*summarize(group,key))
    for mode in ("time","time_repeat"):
        x = read(mode)
        print(mode,x["total"])
        for k in PROFILES:
            print(k,*timing(x["original"]["ipc"][k]+x["exchanged"]["ipc"][k]))


if __name__ == "__main__":
    display()
