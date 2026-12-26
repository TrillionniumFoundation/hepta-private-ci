import json
from .run import HERE


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def display():
    output = read("results")
    for name in ("original", "exchanged"):
        result = output[name]
        cases = result["comparison"]["panels"]
        print(name, result["physical"], "exact", sum(v["gap"] == 0 for v in cases))
        print("gaps", [v["gap"] for v in cases])
        print("original / shuffled mean / min / max")
        for key in result["comparison"]["fields"]:
            a = [v["totals"][key] for v in cases]
            print(key, a[0], sum(a[1:])/16, min(a[1:]), max(a[1:]))
    for stem in ("time", "time_repeat"):
        t = read(stem)
        print(stem, t["total"], t["original"]["checks"], t["exchanged"]["checks"])


if __name__ == "__main__":
    display()
