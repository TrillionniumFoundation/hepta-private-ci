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
        print(name, "setup fork root_init data cpu codec p50 p95 p99 close reporting, ms, crossover B/s")
        for mode, backend in RUNS:
            row = times[mode+"_"+backend]
            run = row["launch"]
            duration = row["endpoint_data"][0][0]
            values = [run["socketpairs"][0], run["forked"][0], row["endpoint_setup"][0][0],
                      duration, row["cpu_data"], row["cpu_codec"], *row["rounds"][0][:3],
                      run["closed"][0], run["through_reporting"][0]]
            diff = duration-times["rank_"+backend]["endpoint_data"][0][0]
            saved = result["ledger"]["rank"]["total"]-result["ledger"][mode]["total"]
            print(mode, backend, *(round(v/1e6, 3) for v in values), round(saved*1e9/diff, 2) if diff > 0 else "all")


if __name__ == "__main__":
    display()
