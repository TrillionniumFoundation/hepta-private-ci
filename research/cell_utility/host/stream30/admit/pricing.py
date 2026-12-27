"""Independent reconstruction of paired bills. Positive differences mean extra cost."""
import json
from pathlib import Path

ROOT = Path(__file__).parent


def read():
    x = json.loads((ROOT/"run.json").read_text())
    groups = {}
    for k in ("common", "separate"):
        for wait, pace in ((0, "fast"), (12, "slow")):
            obj = json.loads((ROOT/(k+pace+".json")).read_text())
            assert set(obj) == {f"{k}_{wait}_{i}" for i in range(6)}
            groups.update(obj)
    x["panel"] = groups
    return x


def paths(kind):
    return ["G", "I"]+[m+a+flag for m in ("HQ" if kind == "common" else "H")
                       for a in "SAME" for flag in ("", "+")]


def rows(x, kind, delay, code):
    for i in range(6):
        order, pre, post, arms = x["panel"][f"{kind}_{delay}_{i}"]
        index = order.index(code)
        common = [x["stages"][f"tools_{i}"][k]+(pre[j]+post[j])/len(arms)
                  for j, k in enumerate(("wall", "cpu"))]
        yield arms[index], arms[-1-index], common


def bill(x, kind, delay, code):
    pair = list(rows(x, kind, delay, code))
    arms = [arm for a, b, _ in pair for arm in (a, b)]
    vectors = [[sum(parts) for parts in zip(*fields, strict=True)]
               for fields in zip(*arms, strict=True)]
    times, traffic, receipt, work, signals, clocks = vectors
    times = [v/2 for v in times]
    for j, key in enumerate(("wall", "cpu")):
        times[j] += sum(record[2][j] for record in pair)
        if code.startswith("H"):
            times[j] += x["teacher"][key]
    if receipt:
        for i in (4, 6):
            receipt[i] = max(row[2][i] for row in arms)
        clocks[7] = max(row[5][7] for row in arms)
    return times, traffic, receipt, work, signals, clocks


def compare(x, kind, delay, candidate, other):
    first = bill(x, kind, delay, candidate)
    second = bill(x, kind, delay, other)
    arms = list(zip(rows(x, kind, delay, candidate), rows(x, kind, delay, other), strict=True))
    out = {}
    for j, key in enumerate(("wall", "cpu", "service")):
        teaching = (int(candidate.startswith("H"))-int(other.startswith("H")))*x["teacher"][key] if j < 2 else 0
        diff = first[0][j]-second[0][j]
        directions = [teaching+sum(a[i][0][j]-b[i][0][j] for a, b in arms) for i in (0, 1)]
        pairs = [sum(a[i][0][j]-b[i][0][j] for i in (0, 1))/2 for a, b in arms]
        assert abs(sum(directions)/2-diff) < 0.01
        out[key] = dict(delta_ns=diff, directions_ns=directions, paired_ns=pairs,
                        drop_ns=[diff-p for p in pairs], wins=sum(p < 0 for p in pairs))
    return out


if __name__ == "__main__":
    data = read()
    for kind in ("common", "separate"):
        for delay in (0, 12):
            for model in paths(kind):
                print(kind, delay, model, bill(data, kind, delay, model))
            for a, b in ("HE HM", "HE+ HE", "HM+ HM", "HE+ HM+", "HE+ HS+", "HE+ HA+",
                         "HE+ I", "HE+ G", "HE+ QE+"):
                if b in paths(kind):
                    print(kind, delay, a, b, compare(data, kind, delay, a, b))
