import json
from .run import HERE
from .buy import RULES, PRICES


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def display():
    selected = read("selection")
    result = read("results")
    for role in ("original", "exchanged"):
        panels = selected[role]["observed"]["panels"]
        counts = [sum(v["candidate_counts"]) for v in panels]
        print(role, selected[role]["physical"], result[role]["physical"], "eligible",
              counts[0], min(counts[1:]), sum(counts[1:])/16, max(counts[1:]))
        report = result[role]["report"]
        print("pass", report["passed"], "old", report["placements"][0])
        for k in report["placements"][0]:
            data = [v[k] for v in report["placements"][1:]]
            print(k, min(data), sum(data)/16, max(data))
        for price in PRICES:
            print("price", price, "c h net orig min max wins new_batches no_history over_cap interval")
            for rule in RULES:
                item = report["summary"][str(price)][rule]
                t = item["totals"]
                print(rule, t["queries"]/16, t["gains"]/16, t["net_cents"]/1600, item["original"]/100,
                      item["minimum"]/100, item["maximum"]/100, item["wins"], t["extra_rounds"]/16,
                      t["no_history"]/16, t["repeat_cell_days"]/16, [a/16 for a in item["interval"]])
    for phase in ("select", "score"):
        for suffix in ("", "_repeat"):
            t = read(phase+"_time"+suffix)
            print(phase+suffix, t["total"], t["original"]["rollout"], t["exchanged"]["rollout"])


if __name__ == "__main__":
    display()
