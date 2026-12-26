"""Per deployment sums and medians. No timing decisions are fed back."""
import json
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent


def measured(t,method,begin=1,end=17):
    keys = ("prepare","install","close_date","setup","local","route","through_last")
    samples = t["timings"][method][begin:end]
    return {s:[round(median(v[s][j] for v in samples)/1e6,3) for j in range(2)] for s in keys}


def stats(o,key,mode,begin=1,end=17):
    rows = [r[key][mode] for r in o["panels"][begin:end]]
    return {name:(max if name.startswith("peak_") else sum)(r[j] for r in rows)
            for j,name in enumerate(o["fields"])}


def report():
    data = json.loads((HERE/"results.json").read_bytes())
    for filename in ("time.json","time_repeat.json"):
        timing = json.loads((HERE/filename).read_bytes())
        print(filename,timing["total"])
        for role in ("original","exchanged"):
            times = timing[role]
            for method in times["timings"]:
                key,mode = method.split("_")
                print(role,method,stats(data[role]["observed"],key,mode))
                print("assigned",measured(times,method),"prior",measured(times,method,0,1))


if __name__=="__main__":
    report()
