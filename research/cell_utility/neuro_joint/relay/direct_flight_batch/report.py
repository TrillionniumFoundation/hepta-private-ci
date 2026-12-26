import json
from statistics import median
from .run import HERE
from .timing import BACKENDS


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def cost(clocks, samples, key, field=0):
    repeat = clocks["driver_repeats"] if key.endswith("/driver") else clocks["host_repeats"]
    return sum(median(item[field] for item in p[key]) for p in samples)/repeat


def display():
    result = read("results")
    for name in ("original", "exchanged"):
        print(name, result[name]["original"], result[name]["reordered"])
    for path in ("time","time_repeat"):
        t = read(path)
        print(path, t["total"], t["build"])
        for name in ("original", "exchanged"):
            y = result[name]
            print(name, t[name]["buffers"])
            for group, samples in (("original", t[name]["samples"][:1]), ("reordered", t[name]["samples"][1:])):
                pairs = y[group]["counts"][0]
                print(group, "prep micros", round(cost(t, samples, "prepare")/1e3,2))
                for k in ("python",)+BACKENDS:
                    rows = {}
                    for item in ("full","allocate","terms","frame","abi","decode","driver"):
                        key = k+"/"+item
                        if key in samples[0]:
                            rows[item] = round(cost(t, samples, key)/1e3, 3)
                    if k != "python":
                        rows["driver_ns_each"] = round(cost(t, samples, k+"/driver")/pairs, 2)
                    rows["cpu_full"] = round(cost(t, samples, k+"/full", 1)/1e3,3)
                    print(k, rows)


if __name__ == "__main__":
    display()
