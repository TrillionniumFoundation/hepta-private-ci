import json
from .run import HERE
from .verify import METHODS


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def display():
    results = read("results")
    for name in ("original", "exchanged"):
        x = results[name]
        print(name, x["physical"])
        for group in ("original", "reordered"):
            p = x[group]
            print(group, {k: v for k, v in p.items() if k not in METHODS})
            for m in METHODS:
                y = p[m]
                print(m, {k: v for k, v in y.items() if k not in ("initial","third","end")})
                for k in ("initial", "third", "end"):
                    print(k, list(map(sum, zip(*y[k], strict=True))), [v[-1] for v in y[k]])
        for method in METHODS:
            print(method, [len(p["methods"][method]["order"]) for p in x["observed"]["panels"]])
    for path in ("time", "time_repeat"):
        t = read(path)
        print(path, "total", t["total"])
        for name in ("original","exchanged"):
            print(name, {k: [round(sum(y)/1e6, 4) for y in zip(*t[name][k], strict=True)]
                         for k in (*METHODS, "verification", "preparation", "separation")})


if __name__ == "__main__":
    display()
