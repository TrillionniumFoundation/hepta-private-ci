import json
from statistics import median
from .run import HERE
from .audit import MODES



def totals(items):
    return [sum(x) for x in zip(*items,strict=True)]


def stats(panels,key):
    runs = [p["methods"][key] for p in panels]
    return dict(grants=sum(len(v["sales"]) for v in runs),service=totals(v["record"][1:3] for v in runs),
                fixed=totals(v["fixed"] for v in runs),prices=totals(v["prices"] for v in runs),
                support=totals(v["support"] for v in runs),total=totals(v["total"] for v in runs),
                cash=totals(v["cash"] for v in runs),setup=totals(v["setup"] for v in runs),
                desk=totals(v["endpoint"] for v in runs),
                duplicates=sum(v["copies"] for v in runs),dropped=sum(v["drops"] for v in runs),
                second_writes=sum(v["repeated"] for v in runs))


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
            full = key in panels[1]["methods"]
            print(role,key,stats(panels[:1],key),stats(panels[1:],key) if full else "omitted")
            for filename in ("time.json","time_repeat.json"):
                rows = json.loads((HERE/filename).read_bytes())[role][key]
                print(filename,timing(rows[:1]),timing(rows[1:]) if full else "omitted")


if __name__=="__main__":
    report()
