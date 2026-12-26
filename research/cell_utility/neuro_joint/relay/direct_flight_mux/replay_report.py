from .replay import MODES
from .report import read


def display():
    result = read("replayed")
    for name in ("original", "exchanged"):
        r = result[name]["report"]
        rows = [v for group in r["reordered"] for v in group]
        print(name, result[name]["physical"])
        for k in MODES:
            values = [sum(v)/64 for v in zip(*(x[k] for x in rows), strict=True)]
            old = sum(x[k][-1] for x in r["original"])/4
            diff = [x["rank"][-1]-x[k][-1] for x in rows]
            print(k, "new means", values, "old mean", old, "savings vs rank", min(diff), max(diff))
        for suffix in ("", "_repeat"):
            times = read("replay_time"+suffix)
            print(suffix, times["total"], times[name]["cycles"])


if __name__ == "__main__":
    display()
