import json
from .run import HERE
from .rollout import NAMES


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def display():
    selected = read("selection")
    data = selected["observed"]
    print("selected", selected["physical"], "segments", data["half_runs"])
    widths = [w for group in data["panels"][1:] for row in group for w in row["widths"]]
    print("unequal day ends", sum(x > 1 for x in widths), "max", max(widths))
    for name in ("daily", "fresh"):
        print(name, "patterns", len({tuple(obs["policies"][name][1])
                                      for group in data["panels"][1:] for obs in group}))
    out = read("results")
    ex = out["experiment"]
    print("pass", ex["passed"], "score", out["physical"])
    for k in NAMES:
        records = [row[k] for group in ex["rows"][1:] for row in group]
        print(k, *(round(sum(values)/64/(10000 if j == 1 else 1), 5)
                   for j, values in enumerate(zip(*(r[:4] for r in records), strict=True))))
    for target in ("daily", "fresh"):
        print(target, "original mean min max wins ties worst_assignment worst_omission")
        for k, item in ex["margins"][target].items():
            print(k, *(round(item[t]/10000, 6) for t in ("old", "mean", "minimum", "maximum")),
                  item["wins"], item["ties"], item["worst_single"]/10000, item["worst_omission"]/10000)
        print("days vs K=4", [x/10000 for x in ex["margins"][target]["k4"]["dates"]])
    for phase in ("select", "score"):
        for suffix in ("", "_repeat"):
            t = read(phase+"_time"+suffix)
            print(phase+suffix, t["total"], t["rollout"])


if __name__ == "__main__":
    display()
