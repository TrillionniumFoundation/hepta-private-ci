import json
from statistics import median
from .run import HERE
from .audit import MODES
from ..direct_flight_cooperate.game import score


def totals(items):
    return [sum(x) for x in zip(*items,strict=True)]


def stats(panels,key):
    runs = [p["methods"][key] for p in panels]
    return dict(record=totals([*score(v["record"]),*v["record"][1:3]] for v in runs),
                fixed=totals(v["fixed"] for v in runs),prices=totals(v["prices"] for v in runs),
                support=totals(v["support"] for v in runs),total=totals(v["total"] for v in runs),
                phases={k:totals(v["phases"][k] for v in runs) for k in runs[0]["phases"]},
                loads=[totals(v["loads"][j] for v in runs) for j in range(7)],
                statuses=sum(v["statuses"] for v in runs),accepted=sum(v["positive"] for v in runs))


def timing(observations):
    raw = [[v["complete"][0],v["total_cpu"],v["root"]["exchange"][0],v["nodes_cpu"]["exchange"],
            v["desk"]["exchange"][1],v["desk"]["service"][1],v["root"]["service"][1]]
           for v in observations]
    return dict(medians=[median(x) for x in zip(*raw,strict=True)],sum=totals(raw),
                mapping=totals([*v["root"]["mapping"],*v["desk"]["mapping"]] for v in observations),
                instrumentation_bytes=sum(sum(v["reports"]) for v in observations))


def report():
    data = json.loads((HERE/"results.json").read_bytes())
    for role in ("original","exchanged"):
        panels = data[role]["observed"]["panels"]
        for key in MODES:
            print(role,key,stats(panels[:1],key),stats(panels[1:],key))
            for filename in ("time.json","time_repeat.json"):
                rows = json.loads((HERE/filename).read_bytes())[role][key]
                print(filename,timing(rows[:1]),timing(rows[1:]))


if __name__=="__main__":
    report()
