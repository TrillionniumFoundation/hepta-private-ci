import json
from statistics import mean
from .run import HERE
from .experiment import VIEWS


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def display():
    selected, scored = read("selection"), read("results")
    for name in ("original", "exchanged"):
        obs, report = selected[name]["observed"], scored[name]["report"]
        print(name, selected[name]["physical"], scored[name]["physical"],
              report["local_pass"], report["sync_pass"])
        print("reasons", report["reasons"], report["placements"][0],
              [v/16 for v in report["totals"]])
        print("directions", *(mean(r[k] for r in obs["panels"][1:]) for k in ("up", "down")))
        print("key witnesses calls scans waits bytes margins 05 10 20 wins worst old")
        for key in VIEWS:
            t = report["views"][key]
            print(key, *(x/16 for x in t["totals"][:5]), *(x/160000 for x in t["fees"]),
                  t["wins"], t["worst"]/10000, t["original"])
    for stage in ("select", "score"):
        for suffix in ("", "_repeat"):
            t = read(stage+"_time"+suffix)
            print(stage+suffix, t["total"], t["original"]["rollout"], t["exchanged"]["rollout"])


if __name__ == "__main__":
    display()
