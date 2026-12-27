"""Recompute bills from the integer batch summaries, adding prior teaching only where used."""
import json
from pathlib import Path


def totals(x, kind, delay, method, *, per_batch=False):
    arms = [x["panel"][f"{kind}_{delay}_{i}"][method] for i in range(6)]
    elapsed, communication, feedback, work = [
        [sum(items) for items in zip(*vectors, strict=True)]
        for vectors in zip(*arms, strict=True)]
    if method in "VHS":
        count = 6 if per_batch else 1
        for j, key in enumerate(("wall", "cpu")):
            elapsed[j] += count*x["teacher"][key]
        for frame in x["teacher"]["messages"].values():
            for j, value in enumerate(frame):
                communication[j] += count*value
    return elapsed, communication, feedback, work


def pairs(x, kind, delay, candidate, other):
    charges = []
    per_run = []
    for m in (candidate, other):
        charges.append(totals(x, kind, delay, m)[0])
        per_run.append([x["panel"][f"{kind}_{delay}_{i}"][m][0] for i in range(6)])
    report = {}
    for j, key in enumerate(("wall", "cpu", "service", "last")):
        difference = charges[0][j]-charges[1][j]
        paired = [a[j]-b[j] for a, b in zip(*per_run, strict=True)]
        report[key] = dict(delta_ns=difference, faster=sum(d < 0 for d in paired),
                           drop_ns=[difference-d for d in paired])
    return report


if __name__ == "__main__":
    x = json.loads(Path(__file__).with_name("results.json").read_text())
    for kind in ("common", "separate"):
        for delay in (12, 0):
            for method in "GIVRQHS":
                print(kind, delay, method, totals(x, kind, delay, method))
            for a, b in ("HV", "QR", "HQ", "HS", "HG", "HI", "QG", "QI"):
                print(kind, delay, a, b, json.dumps(pairs(x, kind, delay, a, b)))
