from statistics import mean
import json
from .run import HERE, RUNS
from .bucket import CODES


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def display():
    result = read("results")
    for name in ("original", "exchanged"):
        data = result[name]
        print(name, data["physical"])
        print("mean up down tiny_up tiny_down total original savings_vs_full min max")
        rows = [v for order in data["report"]["reordered"] for v in order]
        for k in CODES:
            work = [v[k] for v in rows]
            original = mean(v[k][-1] for v in data["report"]["original"])
            diff = [r["full"][-1]-r[k][-1] for r in rows]
            print(k, *map(mean, zip(*work, strict=True)), original, mean(diff), min(diff), max(diff))
        print("links", {k: (v["up"], v["down"], v["total"]) for k, v in data["ledger"].items()})
        for run in ("time", "time_repeat"):
            times = read(run)
            local = times[name]
            print(run, times["total"], "cycles wall CPU ns", local["cycles"])
            print("case socketpairs fork setup data cpu codec p50 p95 p99 close reporting, ms and crossover B/s")
            for mode, op in RUNS:
                key = mode+"_"+op
                sample = local["process"][key]
                trial = sample["launch"]
                wall = sample["endpoint_data"][0][0]
                values = [trial["socketpairs"][0], trial["forked"][0], sample["endpoint_setup"][0][0],
                          wall, sample["cpu_data"], sample["cpu_codec"], *sample["rounds"][0][:3],
                          trial["closed"][0], trial["through_reporting"][0]]
                diff = wall-local["process"]["full_"+op]["endpoint_data"][0][0]
                saved = data["ledger"]["full"]["total"]-data["ledger"][mode]["total"]
                print(key, *(round(v/1e6, 3) for v in values), round(saved*1e9/diff, 3) if diff > 0 else "all")


if __name__ == "__main__":
    display()
