import json
from statistics import mean
from .run import HERE
from .rollout import RULES, PRIMARY


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def display():
    selected, scored = read("selection"), read("results")
    for name in ("original", "exchanged"):
        obs = selected[name]["observed"]
        report = scored[name]["report"]
        print(name, selected[name]["physical"], scored[name]["physical"], "days", obs["simulations"],
              "gates", report["passed"], report["merge_gain"], report["double_gain"])
        print("arm E P gE gP both hits harm raw worst bound price05 price10 price20 old")
        for key in RULES:
            items = [panel[key] for order in obs["panels"][1:] for panel in order]
            rows = [v[key] for order in report["rows"][1:] for v in order]
            contrast = report["vs_none"][key]
            print(key, *(round(mean(v[i] for v in items), 4) for i in (0, 1, 2, 3, 7)),
                  *(round(mean(v[i] for v in rows), 4) for i in (0, 3, 4)),
                  round(min(v[5] for v in rows)/640000, 6), min(v[6] for v in rows),
                  *(round(v/640000, 6) for v in contrast["totals"][9:12]), contrast["original"]/10000)
        print(PRIMARY, "minus arm: hits E_gain P_gain later cE cP wire wait scans net orders ties min worst_omit")
        for key in RULES:
            entry = report["primary_vs"][key]
            print(key, *(v/64 for v in entry["totals"][:9]), entry["totals"][10]/640000,
                  entry["n_orders"], entry["ties"], entry["min_single"]/10000,
                  entry["weakest_date"]/10000)
    for phase in ("select", "score"):
        for suffix in ("", "_repeat"):
            t = read(phase+"_time"+suffix)
            print(phase+suffix, t["total"], t["original"]["rollout"], t["exchanged"]["rollout"])


if __name__ == "__main__":
    display()
