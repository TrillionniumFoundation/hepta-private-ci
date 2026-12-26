import json
from .run import HERE
from .route import PATTERNS, PERIODS


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def report():
    r = read("results")["experiment"]
    keys = list(r["fields"])
    print(r["tests"])
    selected = ("cheap", "feasible", "scans", "wire", "terminal", "net_10000", "raw_harmed",
                "net_harmed", "served_harmed", "worst_raw", "lost_vs_global1", "won_vs_global1")
    print(selected)
    for key in (["private", "frozen"]+[f"{p}_{k}" for k in PERIODS for p in PATTERNS]):
        original = r["assignment_rows"][0][key]
        row = r["summary"][key]
        print(key, "orig", original[0], original[4], "mean",
              *(round(row["mean"][keys.index(x)], 2) for x in selected),
              "minimum net", row["minimum"][keys.index("net_10000")])
    for run in ("time", "time_repeat"):
        clocks = read(run)
        print(run, clocks["total"], clocks["sweep"], clocks["evaluator"]["cache_and_verify"])
        for k in ("global_1", "global_8", "fixed_8", "random_8", "adaptive_8", "private"):
            print(k, [round(v/17e6, 3) for v in clocks["paths"][k]])


if __name__ == "__main__":
    report()
