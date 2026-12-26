import json
from .run import HERE


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def display():
    out = read("results")
    ex = out["experiment"]
    rows = ex["rows"]
    print("supply", ex["supply"], sum(ex["supply"]), out["physical"])
    print("graphs", [(v["seed"], v["graph"]["nodes"], v["graph"]["omitted_paths"],
                      v["replay"]["checked"]) for v in rows])
    for i, rate in enumerate(ex["rates"]):
        print("rate", rate, "original", rows[0]["rates"][i])
        panel = [v["rates"][i] for v in rows[1:]]
        print("min / mean / max")
        for k, v in panel[0].items():
            if not isinstance(v, int):
                continue
            vals = [p[k] for p in panel]
            unit = 10000 if k in ("net", "upper", "fixed_net", "gap", "verified_net",
                                  "extra_after_commands", "gap_less_signal", "actual_signal_fee"
                                  ) or k.startswith("gain_") else (640000 if k == "worst_640000" else 1)
            print(k, *(round(x/unit, 6) for x in (min(vals), sum(vals)/len(vals), max(vals))))
        print("can cover measurements", sum(v["gap_less_signal"] > 0 for v in panel))
    for name in ("time", "time_repeat"):
        t = read(name)
        print(name, t["total"], t["verify"], [sum(x) for x in zip(*t["deployment_graph"])],
              [sum(x) for x in zip(*t["solve_check"])])


if __name__ == "__main__":
    display()
