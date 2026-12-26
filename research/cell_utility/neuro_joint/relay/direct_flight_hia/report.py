import json
from .build import HERE


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def display():
    print(read("results"))
    print("timings in milliseconds")
    for name in ("time", "time_repeat"):
        run = read(name)
        print(name, "startup", {k: round(v[0]/1e6, 4) for k, v in run["build"].items()})
        print("warm", {k: [round(v/1e6, 5) for v in pair] for k, pair in run["warm"]["median"].items()})
        print("prepare", run["warm"]["prepare"])
        for key, row in run["online"].items():
            print(key, "wall/cpu", *(round(v/1e6, 2) for v in row["total"]),
                  "apply", round(row["bitsets"][0]/1e6, 3),
                  "adapter", {k: round(v[0]/1e6, 3) for k, v in row["gateway"].items()})
        print("eligible warm", all(run["warm"]["median"]["hia_batch"][0] < run["warm"]["median"][k][0]
                                   for k in ("python_objects", "c_batch")))
        print("eligible online", all(run["online"]["hia"]["total"][0] < run["online"][k]["total"][0]
                                     for k in ("python", "c")))


if __name__ == "__main__":
    display()
