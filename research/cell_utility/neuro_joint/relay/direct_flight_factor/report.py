import json
from statistics import mean
from .run import HERE
from .rollout import MODES
from .experiment import PAIRS


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def display():
    selected, scored = read("selection"), read("results")
    for name in ("original", "exchanged"):
        obs = selected[name]["observed"]
        report = scored[name]["report"]
        print(name, selected[name]["physical"], scored[name]["physical"],
              report["passed"], report["origins"])
        first = [v for group in obs["first"][1:] for v in group]
        print("arm purchase both", sum(v["arm_change"] for v in first),
              sum(v["purchase_change"] for v in first),
              sum(v["purchase_change"] and v["arm_change"] for v in first))
        print("mode calls wire hits net harm raw_harm worst")
        for mode in MODES:
            items = [panel[mode] for order in obs["panels"][1:] for panel in order]
            rows = [v[mode] for order in report["rows"][1:] for v in order]
            print(mode, mean(v[0]+v[1] for v in items), mean(v[5] for v in items),
                  mean(v[0] for v in rows), mean(v[1] for v in rows)/10000,
                  mean(v[3] for v in rows), mean(v[4] for v in rows), min(v[5] for v in rows)/640000)
        print("contrast h immediateE immediateP first E P bytes waits scans .05 .10 .20 old wins ties worst omit")
        for a, b in PAIRS:
            key = a+"-"+b
            t = report["contrasts"][key]
            print(key, *(v/64 for v in t["totals"][:9]), *(v/640000 for v in t["totals"][9:12]),
                  t["original"]/10000, t["n_orders"], t["ties"], t["min_single"]/10000,
                  t["weakest_date"]/10000)
        for col in ("hits", "net_10"):
            d = report["decomposition"][col]
            k = 64 if col == "hits" else 640000
            print(col, d["immediate_twice"]/(2*k), d["publication_twice"]/(2*k), d["interaction"]/k)
    for stage in ("select", "score"):
        for suffix in ("", "_repeat"):
            t = read(stage+"_time"+suffix)
            print(stage+suffix, t["total"], t["original"]["rollout"], t["exchanged"]["rollout"])


if __name__ == "__main__":
    display()
