import json
from .run import HERE
from .codec import MODES


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def display():
    result = read("results")
    for name in ("original", "exchanged"):
        x = result[name]
        print(name, x["physical"])
        for group, n in (("original", 1), ("reordered", 16)):
            y = x[group]
            print(group, y["counts"], y["bits"], y["depth"], y["baseline"])
            for key in MODES:
                print(key, y["lengths"][key], [v/(n*10000) for v in y["charged"][key]])
    for path in ("time", "time_repeat"):
        t = read(path)
        print(path, "total", t["total"])
        for name in ("original", "exchanged"):
            times = t[name]
            print(name, {k: [round(sum(y)/1e6, 4) for y in zip(*times[k], strict=True)]
                         for k in ("separate", "public", "directory", "verify", "preparation",
                                   *(m+suffix for m in MODES for suffix in ("_split","_joined")))})


if __name__ == "__main__":
    display()
