import json
from .policy import NAMES
from .run import HERE


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def display():
    selected = read("selection")
    obs = selected["observed"]
    print("select", selected["physical"], "distinct policy days", obs["daily_computations"])
    print(obs["histories"])
    result = read("results")
    print("score", result["physical"], "pass", result["report"]["passed"])
    columns = ("cheap", "feasible", "extra", "wire", "telemetry", "all_bytes", "net", "relative_private",
               "relative_k1", "relative_k4", "relative_own_live", "fixed_gap", "harm_private",
               "loss_private", "external_gap")
    print(columns)
    for name in NAMES:
        d = result["report"]["summary"][name]
        print(name, *(round(d[k]["mean"]/(10000 if k in ("net", "fixed_gap", "external_gap")
              or k.startswith("relative_") else 1), 3) if k in d else None for k in columns),
              "min_vs_private", d["relative_private"]["minimum"]/10000)
        if name.endswith("live"):
            print("original assignment", obs["policies"][0][name][0])
    for phase in ("select", "score"):
        for key in ("", "_repeat"):
            t = read(phase+"_time"+key)
            print(phase+key, t["total"], t["rollout"])


if __name__ == "__main__":
    display()
