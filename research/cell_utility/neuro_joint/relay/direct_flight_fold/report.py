import json
from .run import HERE


def report():
    data = json.loads((HERE/"results.json").read_bytes())
    for key,values in data["totals"].items():
        print(key,[x/data["denominator"] for x in values])
    for name in ("time.json","time_repeat.json"):
        timing = json.loads((HERE/name).read_bytes())
        print(name,timing["compile"])
        for key,phases in timing["counters"].items():
            print(key,"upper median us",[r[0][1]/1000 for r in phases[:3]],
                  "loop ns per call",phases[3][0][1]/data["repeats"])


if __name__=="__main__":
    report()
