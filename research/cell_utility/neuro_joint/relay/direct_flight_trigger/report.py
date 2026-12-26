import json
from .run import HERE


def read(k):
    return json.loads((HERE/(k+".json")).read_bytes())


def display():
    result = read("results")
    print("fixtures", result["fixtures"])
    print("frames", result["original"], result["exchanged"])
    for mode in ("time", "time_repeat"):
        costs = read(mode)
        print(mode, costs["build"])
        for role in ("original", "exchanged"):
            group = costs[role]
            print(role, {name: group[name]["total"] for name in ("python", "hia", "c", "traced")})
            print(group["warm"]["medians"])


if __name__ == "__main__":
    display()
