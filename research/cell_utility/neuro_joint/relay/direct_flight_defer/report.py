from statistics import mean
import json
from .run import HERE
from .rollout import MODES, DETAIL


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def display():
    selected, scored = read("selection"), read("results")
    for name in ("original", "exchanged"):
        obs = selected[name]["observed"]
        report = scored[name]["report"]
        print(name, selected[name]["physical"], scored[name]["physical"], "passed", report["passed"])
        for mode in MODES:
            items = [panel[mode] for order in obs["panels"][1:] for panel in order]
            rows = [v[mode] for order in report["rows"][1:] for v in order]
            print(mode, "means, calls wire hits net harm raw_harm worst",
                  mean(v[0]+v[1] for v in items), mean(v[5] for v in items),
                  mean(v[0] for v in rows), mean(v[1] for v in rows)/10000,
                  mean(v[3] for v in rows), mean(v[4] for v in rows), min(v[5] for v in rows)/640000)
            t = report["contrasts"][mode]
            print("h immediateE immediateP first E P bytes waits scans .05 .10 .20 old wins ties worst omit")
            print(*(v/64 for v in t["totals"][:9]), *(v/640000 for v in t["totals"][9:12]),
                  t["original"]/10000, t["n_orders"], t["ties"], t["min_single"]/10000,
                  t["weakest_date"]/10000)
            print(report["services"][mode])
            previous = [item[mode]["stats"] for item in obs["details"][0]]
            stats = dict(zip(DETAIL, map(sum, zip(*previous, strict=True)), strict=True))
            stats["peak"] = max(row[DETAIL.index("peak")] for row in previous)
            for key in ("day_mismatch", "changed_arms", "shifted"):
                stats[key] = sum(item[mode][key] for item in obs["details"][0])
            print("old", stats)
    for stage in ("select", "score"):
        for suffix in ("", "_repeat"):
            t = read(stage+"_time"+suffix)
            print(stage+suffix, t["total"], t["original"]["rollout"], t["exchanged"]["rollout"])


if __name__ == "__main__":
    display()
