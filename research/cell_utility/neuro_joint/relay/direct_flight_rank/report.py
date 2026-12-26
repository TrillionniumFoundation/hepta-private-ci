import json
from .run import HERE, RUNS


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def display():
    result = read("results")
    for mode, row in result["ledger"].items():
        print(mode, row["up"], row["down"], row["common"], row["total"], row["confirmed"])
    for name in ("time", "time_repeat"):
        clock = read(name)
        print(name, clock["total"])
        print("backend connect fork_ready root_setup root_data cpu_data codec_cpu p50 p95 p99 close test_end",
              "threshold_vs_legacy vs_ten")
        for variant in RUNS:
            times = clock["runs"][variant]
            trial = times["launch"]
            wall = times["endpoint_data"][0][0]
            values = [trial["socketpairs"][0], trial["forked"][0], times["endpoint_setup"][0][0],
                      wall, times["cpu_data"], times["cpu_codec"]]+times["rounds"][0][:3]+[
                      trial["closed"][0], trial["through_reporting"][0]]
            mode, _, key = variant.partition("_")
            crossovers = []
            for reference in (["legacy", "ten_"+key] if mode == "rank" else ["legacy"] if mode == "ten" else []):
                prior = result["ledger"][reference.split("_")[0]]["total"]
                difference = wall-clock["runs"][reference]["endpoint_data"][0][0]
                saved = prior-result["ledger"][mode]["total"]
                crossovers.append(round(saved*1e9/difference, 2) if difference > 0 else "all")
            print(variant, *(round(v/1e6, 3) for v in values), *crossovers)


if __name__ == "__main__":
    display()
