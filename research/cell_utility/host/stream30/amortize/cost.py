"""Reconstruct every cumulative decision directly from the released integer counters."""
from itertools import product
from pathlib import Path
import json


def compare(record, n, pause, candidate, baseline, charge_each_batch=False):
    # Positive balances mean savings. One batch comprises 24 service tasks.
    def teaching(m, k):
        return record["teacher"][k] if m in "CJKV" else 0

    out = {}
    for idx, k in enumerate(("wall", "cpu", "service")):
        differences = []
        for b in range(8):
            arm = record["panel"][f"{n}_{pause}_{b}"]
            differences.append(arm[baseline][0][idx] - arm[candidate][0][idx])
        cost = 0 if idx == 2 else teaching(candidate, k)-teaching(baseline, k)
        balance = [sum(differences[:i])-cost*(i if charge_each_batch else 1)
                   for i in range(1, 9)]
        when = [v > 0 for v in balance]
        out[k] = dict(savings_ns=balance, positive_batches=sum(x > 0 for x in differences),
                      leave_one_ns=[balance[-1]-d+(cost if charge_each_batch else 0)
                                    for d in differences],
                      first=next((24*(i+1) for i, v in enumerate(when) if v), None),
                      sustained=next((24*(i+1) for i in range(8) if all(when[i:])), None))
    return out


def table(record):
    for rows, delay in product((32768, 1048576), (0, 12)):
        for method in ("C", "V", "K", "R"):
            for baseline in {"C": "GLUI", "V": "GLUIFRCJK", "K": "GR", "R": "G"}[method]:
                print(rows, delay, method, baseline, json.dumps(
                    compare(record, rows, delay, method, baseline), separators=(",", ":")))


if __name__ == "__main__":
    table(json.loads(Path(__file__).with_name("results.json").read_text()))
