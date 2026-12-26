import json
from .run import HERE
from .formula import METRICS, ORDERS


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def display():
    results = read("results")
    for name in ("original", "exchanged"):
        x = results[name]
        print(name, x["physical"])
        for group in ("original", "reordered"):
            p = x[group]
            print(group, dict(zip(METRICS, p["stats"], strict=True)), p["full"])
            print("shares", [[v/ORDERS for v in row] for row in p["shares"]])
    for path in ("time", "time_repeat"):
        t = read(path)
        print(path, "total", t["total"], "build", t["build"])
        print("median ns per pair", {k: [round(n/t["warm"]["count"], 2) for n in v]
                                     for k, v in t["warm"]["medians"].items()})
        for name in ("original", "exchanged"):
            x = t[name]
            print(name, {k: [round(sum(y)/1e6, 4) for y in zip(*x[k], strict=True)]
                         for k in ("python", "hia", "c", "subsets", "independent_reconstruction", "preparation")})


if __name__ == "__main__":
    display()
