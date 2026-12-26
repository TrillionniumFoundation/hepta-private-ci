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
              report["passed"], report["same_as_full"])
        print("mean up/down", [[mean(r["links"][k][i] for r in obs["panels"][1:]) for i in (0, 1)]
                               for k in (0, 1)])
        print("key visible calls scans waits bytes net 05 10 20 above_local ties worst no_switch old losses")
        for key in VIEWS:
            v = report["views"][key]
            print(key, *(x/16 for x in v["totals"][:5]), *(x/160000 for x in v["fees"]),
                  v["above_local"], v["ties_local"], v["worst_vs_local"]/10000, v["no_switch"],
                  v["original"], v["losses"], v["old_losses"])
    for stage in ("select", "score"):
        for suffix in ("", "_repeat"):
            t = read(stage+"_time"+suffix)
            print(stage+suffix, t["total"],
                  *[[sum(v[i] for v in t[k]["compact"]) for i in (0, 1)] for k in ("original", "exchanged")])


if __name__ == "__main__":
    display()
