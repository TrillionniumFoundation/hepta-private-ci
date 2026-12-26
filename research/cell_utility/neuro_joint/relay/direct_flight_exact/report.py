import json
from .run import HERE


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def display():
    out = read("results")
    for role in ("original", "exchanged"):
        table = out[role]["comparison"]
        rows = table["profiles"]
        print(role, out[role]["physical"], table["fields"])
        for x in rows:
            improved = [(d+1, a[0], a[1], a[3], a[4]) for d, a in enumerate(x["days"]) if a[0] != a[1]]
            print(x["order"], x["witness"], x["lower"], x["old_upper"], x["withheld"],
                  x["records"]["global"], sum(v is not None for v in x["records"]["per_peer"]),
                  sum(v is not None for v in x["records"]["local"]), improved)
        print("work", sum(v["transitions"] for v in rows), max(v["peak_states"] for v in rows))
        for mode in ("global", "per_peer", "local"):
            runs = [u for v in rows for u in v["records"][mode]]
            accept = [v for v in runs if v is not None]
            print(mode, len(accept), len(runs), min(accept or [-1]), max(accept or [-1]))
    for label in ("time", "time_repeat"):
        t = read(label)
        print(label, t["total"], t["original"]["solve_verify"], t["exchanged"]["solve_verify"])


if __name__ == "__main__":
    display()
