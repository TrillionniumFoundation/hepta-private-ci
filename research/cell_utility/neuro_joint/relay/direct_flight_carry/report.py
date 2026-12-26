import json
from statistics import mean
from .experiment import METHODS
from .run import HERE


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def display():
    result = read("results")
    for name in ("original", "exchanged"):
        data = result[name]
        print(name, data["physical"])
        for kind in METHODS:
            details = data["score"]["methods"][kind]
            rows = [v[kind] for v in data["observed"]["panels"][1:]]
            print(kind, "mean", list(map(mean, zip(*rows, strict=True))))
            print(details)
            _, c, s, t, w, _ = details["total"]
            if c:
                print("break-even bytes and wait with no sweep", .9*c/w, (.9*c-.0001*w)/t, s)
        for run in ("time", "time_repeat"):
            times = read(run)
            print(run, times["total"], times[name]["rollout"], times[name]["cycles"])


if __name__ == "__main__":
    display()
