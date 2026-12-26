import json
from .build import HERE


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def display():
    result = read("results")
    for name in ("original", "exchanged"):
        data = result[name]["report"]
        print(name, result[name]["physical"], "wins", data["wins"], "worst", data["worst"], "best", data["best"])
        print("means", dict(zip(data["fields"], [v/64 for v in data["totals"]], strict=True)))
        print("old", [sum(v)/4 for v in zip(*data["old_order"], strict=True)])
        saved = sum(item[-1] for item in data["old_order"])+data["totals"][-1]
        for run in ("time", "time_repeat"):
            t = read(run)
            samples = t[name]["exchange"]
            print(run, "total", t["total"], "rollout", t[name]["rollout"], "exchange", samples,
                  "saved bytes vs legacy", saved)
            for backend in ("python", "c", "hia"):
                x = samples[backend][0]-samples["legacy"][0]
                print(backend, "break-even bytes/s", saved*10**9/x if x > 0 else "all rates")


if __name__ == "__main__":
    display()
