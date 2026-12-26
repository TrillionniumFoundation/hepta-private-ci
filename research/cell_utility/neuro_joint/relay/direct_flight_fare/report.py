import json
from statistics import mean
from .run import HERE
from .decision import RULES


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def display():
    selected, scored = read("selection"), read("results")
    for name in ("original", "exchanged"):
        obs = selected[name]["observed"]
        report = scored[name]["report"]
        print(name, report["passed"], selected[name]["physical"], scored[name]["physical"])
        print(obs["meta"])
        print("means", {k: mean(v[k] for v in obs["panels"][1:]) for k in
              ("eligible", "fallback", "direct_price", "direct_gains", "base_calls",
               "base_wire", "base_scans", "base_rounds")})
        print("audit", {k: mean(v[k] for v in report["placements"][1:]) for k in
              ("available", "baseline", "cap_best")})
        print("rule queries hits scans new_delay total_delay pos history extra_days net_05 net_10 net_20",
              "old worst best wins reuse missed")
        for rule in RULES:
            t = report["totals"][rule]
            print(rule, *(t["sums"][k]/16 for k in obs["fields"][:8]), *(v/160000 for v in t["fees"]),
                  *(t[k]/10000 for k in ("original", "worst", "best")), t["wins"], t["least_reuse"],
                  [v/16 for v in t["missed"]])
    for phase in ("select", "score"):
        for suffix in ("", "_repeat"):
            t = read(phase+"_time"+suffix)
            print(phase+suffix, t["total"], *[[t[k]["historical"][key][1] for key in
                  ("replay", "local", "pool")] for k in ("original", "exchanged")])


if __name__ == "__main__":
    display()
