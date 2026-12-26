import json
from .run import HERE
from .policy import POLICIES, PRIMARY, FIELDS
from .experiment import RESULT


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def display():
    selected, scored = read("selection"), read("results")
    for name in ("original", "exchanged"):
        obs = selected[name]["observed"]
        report = scored[name]["report"]
        print(name, selected[name]["physical"], scored[name]["physical"], report["passed"],
              report["available"], report["union_net"]/10000)
        for k, panels in obs["panels"].items():
            print("K", k, "single-query ceiling", report["ceiling"])
            print("key extra rounds max extra_scans rescued primary_delta bytes hits net margin min vs_raw hurt price delay")
            for key in POLICIES:
                data = [dict(zip(FIELDS, p[key], strict=True)) |
                        dict(zip(RESULT, q[key], strict=True)) for p, q in zip(panels, report["rows"][k], strict=True)]
                if key == PRIMARY:
                    print("original", {a: b for a, b in data[0].items() if not isinstance(b, str)})
                group = data[1:]
                budget = report["budgets"][k][key]
                print(key, *(round(sum(v[j] for v in group)/16, 5) for j in ("extra", "rounds")),
                      max(v["max_batch"] for v in group),
                      *(round(sum(v[j] for v in group)/16, 5)
                        for j in ("extra_scans", "rescued", "primary_delta", "wire_delta", "cheap")),
                      *(round(sum(v[j] for v in group)/160000, 6) for j in ("net", "margin")),
                      budget["worst"]/10000, min(v["vs_raw_ceiling"] for v in group),
                      sum(v["hurt"] for v in group)/16,
                      *(round(budget[q][0]/budget[q][1], 6) if budget[q] else None for q in ("price", "delay")))
    for phase in ("select", "score"):
        for suffix in ("", "_repeat"):
            t = read(phase+"_time"+suffix)
            print(phase+suffix, t["total"], t["original"]["rollout"], t["exchanged"]["rollout"])


if __name__ == "__main__":
    display()
