"""Pair every completed run with its explicit-receipt baseline."""
import json
from .run import HERE, RUNS


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def display():
    result = read("results")
    for name, row in result["ledger"].items():
        print(name, row["up"], row["down"], row["common"], row["total"], row["confirmed"])
    for name in ("time", "time_repeat"):
        times = read(name)["runs"]
        print(name, "setup fork root_init data cpu codec p50 p95 p99 close reporting, ms")
        for backend in RUNS:
            for kind in ("explicit", "combined"):
                row = times[kind+"_"+backend]
                run = row["launch"]
                duration = row["endpoint_data"][0][0]
                values = [run["socketpairs"][0], run["forked"][0], row["endpoint_setup"][0][0],
                          duration, row["cpu_data"], row["cpu_codec"], *row["rounds"][0][:3],
                          run["closed"][0], run["through_reporting"][0]]
                print(kind, backend, *(round(v/1e6, 3) for v in values))
            old, new = (times[k+"_"+backend] for k in ("explicit", "combined"))
            diff = new["endpoint_data"][0][0]-old["endpoint_data"][0][0]
            print("change ms wall and CPU, bottleneck B/s", round(diff/1e6, 3),
                  round((new["cpu_data"]-old["cpu_data"])/1e6, 3),
                  round(16114e9/diff, 2) if diff > 0 else "all")


if __name__ == "__main__":
    display()
