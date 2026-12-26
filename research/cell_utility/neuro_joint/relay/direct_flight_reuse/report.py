import json
from .run import HERE
from .cache import MODES


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def report():
    results = read("results")
    print("pass", results["passed"])
    for name in MODES:
        row = results["modes"][name]
        print(name, row["calls"], row["scans"], row["incremental_calls"], row["incremental_scans"])
        print("counts", row["primary"], row["verifier"], row["distinct"])
        print("cache", row["cache"])
        print("standalone", row["standalone"], "advantage", row["advantage"])
    for name in ("time", "time_repeat"):
        clocks = read(name)
        print(name, "wall/CPU/lookup/search/projection/pack/decode ms")
        for k in MODES:
            row = clocks["modes"][k]
            online = row["online"]
            search = sum(online[name][0] for name in ("search_0", "search_1"))
            extra = [online.get(v, (0, 0))[0] for v in ("projection", "pack", "decode")]
            print(k, *(round(v/1e6, 2) for v in (*row["total"], online["lookup"][0], search, *extra)))


if __name__ == "__main__":
    report()
