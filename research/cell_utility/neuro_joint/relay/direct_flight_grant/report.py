from .run import HERE
from .grant import POLICIES
import json


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def display():
    data = read("results")
    for name in ("original","exchanged"):
        for group in ("original","reordered"):
            x = data[name][group]
            print(name, group, {k:v for k,v in x.items() if k not in (*POLICIES,"hindsight")})
            print("identical aggregates", x["first"] == x["history"])
            for k in ("first", "history", "hindsight"):
                print(k, x[k])
        for i, p in enumerate(data[name]["observed"]["panels"]):
            if len(p["all_choices"]) > 1:
                print("choice", i, p["options"], [p["policies"][k]["route"] for k in POLICIES])
                for row in p["all_choices"]:
                    print("alternative", row["route"], row["funds"], row["strong"])
    for path in ("time","time_repeat"):
        x = read(path)
        print(path, x["total"])
        for name in ("original", "exchanged"):
            print(name, {k: [round(sum(y)/1e6,5) for y in zip(*x[name][k], strict=True)]
                         for k in ("preparation", "observations", "sensitivity_and_optima")})


if __name__ == "__main__":
    display()
