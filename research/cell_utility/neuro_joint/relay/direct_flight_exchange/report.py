import json
from .run import HERE
from .experiment import NAMES


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def display():
    selected = read("selection")
    data = selected["observed"]
    print("select", selected["physical"], data["half_runs"], data["setup"]["supported"])
    widths = [w for row in data["panels"] for w in row["widths"]]
    print("varied day states", sum(x > 1 for x in widths))
    out = read("results")
    ex = out["experiment"]
    print("pass", ex["passed"], "score", out["physical"])
    print("exposure", out["overlap"])
    print("old primary", ex["earlier"][0], [sum(v)/16 for v in zip(*ex["earlier"][1:])])
    print("new original", ex["rows"][0]["k2_24"])
    for k in NAMES:
        records = [row[k] for row in ex["rows"][1:]]
        wire = sum(p["policies"][k][2] for p in data["panels"][1:])/16
        print(k, wire, *(round(sum(values)/16/(10000 if j == 1 else 1), 6)
                         for j, values in enumerate(zip(*(r[:4] for r in records), strict=True))))
    print("primary minus control, original, mean, min, max, wins, ties, worst omission")
    for k, item in ex["contrasts"].items():
        print(k, *(round(item[t]/10000, 6) for t in ("original", "mean", "minimum", "maximum")),
              item["wins"], item["ties"], item["worst_omission"]/10000)
    print("days vs K4", [x/10000 for x in ex["contrasts"]["k4"]["dates"]])
    for phase in ("select", "score"):
        for suffix in ("", "_repeat"):
            t = read(phase+"_time"+suffix)
            print(phase+suffix, t["total"], t["rollout"], t.get("overlap"), t.get("corrected"))


if __name__ == "__main__":
    display()
