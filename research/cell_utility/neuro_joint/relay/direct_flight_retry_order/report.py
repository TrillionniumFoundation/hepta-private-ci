import json
from statistics import mean
from .run import HERE
from .rollout import POLICIES


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def display():
    selected, scored = read("selection"), read("results")
    for name in ("original", "exchanged"):
        report = scored[name]["report"]
        obs = selected[name]["observed"]
        print(name, report["passed"], selected[name]["physical"], scored[name]["physical"],
              obs["simulated_days"], "simulated days of", 17*4*12*len(POLICIES))
        print("policy h n b r immediate later scans .05 .10 .20 worst order min max win ties worst omit old")
        for key in POLICIES:
            for ref in ("vs_none", "conditional_vs"):
                if ref == "conditional_vs" and key in ("none", "conditional"):
                    continue
                entry = report[ref][key]
                x = entry["totals"]
                print(key if ref == "vs_none" else "cond-"+key, *(v/64 for v in x[:7]),
                      *(round(v/640000, 7) for v in x[7:10]), entry["min_single"]/10000,
                      entry["min_order"]/10000, entry["max_order"]/10000, entry["wins"], entry["ties"],
                      entry["worst_omission"]/10000, entry["original"][8]/10000)
            rows = [panel[key] for order in report["rows"][1:] for panel in order]
            chosen = [panel[key] for order in obs["panels"][1:] for panel in order]
            print("  hits wire scans net harm raw_harm worst_group min_vs_bound max_vs_bound peak calls_range",
                  mean(v[0] for v in rows), mean(p[1] for p in chosen),
                  mean(p[4] for p in chosen), mean(v[1] for v in rows)/10000,
                  mean(v[4] for v in rows), mean(v[5] for v in rows), min(v[6] for v in rows)/640000,
                  min(v[7] for v in rows), max(v[7] for v in rows), max(p[8] for p in chosen),
                  [min(p[2] for p in chosen), max(p[2] for p in chosen)])
        print("same path as uncapped", sum(panel["conditional"][7] == panel["uncapped"][7]
              for order in obs["panels"][1:] for panel in order), "of 64")
        entry = report["vs_none"]["conditional"]
        h, c, b, r = entry["totals"][:4]
        print("threshold at other default costs", (h-b*.0001)/c, (h-.1*c-b*.0001)/r)
        print("date effects", [v/640000 for v in entry["totals"][10:]])
    for phase in ("select", "score"):
        for suffix in ("", "_repeat"):
            t = read(phase+"_time"+suffix)
            print(phase+suffix, t["total"], t["original"]["rollout"], t["exchanged"]["rollout"])


if __name__ == "__main__":
    display()
