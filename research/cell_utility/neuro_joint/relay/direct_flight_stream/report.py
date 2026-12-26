import json
from .run import HERE
from .state import DAYS


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def display():
    trace = read("trajectory")["online"]
    data = read("results")
    print(trace["setup"])
    print(trace["counts"], trace["wire"])
    print("cheap feasible all calls scans wire net")
    results = data["results"]
    for name, row in results["total"].items():
        print(name, *(row[k] for k in ("cheap", "feasible", "all_calls", "all_scans", "wire")),
              row["net_tenths"]/10)
    for d, panel in results["days"].items():
        t = trace["days"][d]
        print(d, t["add"], t["remove"], t["changed_since_open"],
              *(panel[k]["cheap"] for k in ("online", "frozen", "lag", "same", "transfer", "union")))
    comp = data["comparison"]
    print("unserviceable", comp["unserviceable"], "threshold", comp["break_even_fee"], "passed", comp["passed"])
    for k, r in comp["worst"].items():
        print(k, r["cheap"]["worst_served"], r["net"]["worst"], r["net"]["p10"])
    for k, r in comp["versus"].items():
        print("comparison", k,
              *(r["cheap"][i] for i in ("better", "worse", "equal", "worst", "p10")),
              *(r["net"][i] for i in ("better", "worse", "equal", "worst", "p10")),
              *(round(i, 6) for i in r["net_interval"]))
    for phase in ("online", "paired"):
        for suffix in ("", "_repeat"):
            row = read(phase+"_time"+suffix)
            print(phase+suffix, "total", row["total"], "forward", row["online"]["through_trace"],
                  "paired", row.get("paired", {}).get("total"))
            for key in ("decide", "search_0", "search_1", "filter", "observe",
                        "transition", "encode", "decode", "ack"):
                a = [sum(row["online"][d].get(key, [0, 0])[i] for d in DAYS) for i in (0, 1)]
                print(key, *(round(x/1e6, 3) for x in a))


if __name__ == "__main__":
    display()
