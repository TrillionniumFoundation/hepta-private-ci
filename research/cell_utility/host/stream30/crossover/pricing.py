"""Restore raw execution order and recompute equal catalog charges. Standard library only."""
import json
from pathlib import Path

ROOT = Path(__file__).parent
SETTINGS = [(m, k, d) for m in "HQR" for k in ("common", "separate")
            for d in ((12, 0) if m == "H" else (12,))]


def read():
    data = json.loads((ROOT/"run.json").read_text())
    groups = {}
    for name in ("natural", "explicit"):
        partial = json.loads((ROOT/(name+".json")).read_text())
        assert not groups.keys() & partial.keys()
        groups.update(partial)
    data["panel"] = {k: groups[k] for k in data["sequence"]}
    assert len(groups) == len(data["panel"]) == len(data["sequence"])
    return data


def bill(data, method, kind, delay, manual):
    arms = {a: [] for a in "SM"}
    directions = {"SM": [], "MS": []}
    paired = []
    cleanup = 0
    common = [0, 0]
    for b in range(6):
        key = f"{method}_{kind}_{delay}_{manual}_{b}"
        order, pre, post, trials = data["panel"][key]
        cleanup += post[0]
        for i, name in enumerate(("wall", "cpu")):
            common[i] += data["stages"][f"tools_{b}"][name]+(pre[i]+post[i])/4
        for code, trial in zip(order, trials, strict=True):
            arms[code].append(trial)
        differences = []
        for i in (0, 2):
            order2 = order[i:i+2]
            a, b2 = trials[i:i+2] if order2 == "MS" else trials[i:i+2][::-1]
            wall, cpu = a[0][0]-b2[0][0], a[0][1]-b2[0][1]
            directions[order2].append(wall)
            differences.append([wall, cpu, a[1][4]-b2[1][4], a[1][5]-b2[1][5],
                                a[2]-b2[2], a[7][6]-b2[7][6], a[5][7]-b2[5][7]])
        paired.append([sum(column)/2 for column in zip(*differences, strict=True)])
    if method == "H":
        for j, k in enumerate(("wall", "cpu")):
            common[j] += data["teacher"][k]
    total = [sum(row[j] for row in paired) for j in range(7)]
    direct = {key: sum(parts) for key, parts in directions.items()}
    assert sum(direct.values()) == 2*total[0]
    result = dict(mean_delta_ns=total, paired_ns=paired, direction_ns=direct,
                  settlement_bounds_ns=[total[0]-cleanup/2, total[0]+cleanup/2],
                  drop_one_ns=[total[0]-row[0] for row in paired])
    for arm, records in arms.items():
        price = [common[i]+sum(row[0][i] for row in records)/2 for i in range(2)]
        result[arm] = dict(price_ns=price, charges_ns=common,
                           gc_ns=[sum(row[1][i] for row in records)/2 for i in (4, 5)],
                           service_ns=sum(row[2] for row in records)/2)
    assert [a-b for a, b in zip(result["M"]["price_ns"], result["S"]["price_ns"], strict=True)] == total[:2]
    return result


if __name__ == "__main__":
    data = read()
    for key in SETTINGS:
        for manual in (0, 1):
            print(*key, manual, json.dumps(bill(data, *key, manual)))
