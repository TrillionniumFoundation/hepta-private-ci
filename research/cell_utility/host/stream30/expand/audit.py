"""A separate aggregate-only checker and price report. No SDK imports."""
from pathlib import Path
import json


def need(value):
    if not value:
        raise ValueError("inconsistent replay")


def load(name):
    return json.loads(Path(__file__).with_name(name+".json").read_bytes())


def validate(doc, train):
    need(doc["sdk"] == "0.30.0" and doc["checks"] == [True]*8)
    need(len(doc["results"]) == 100)
    for key, size in zip("HTUX", (66, 98, 2, 2)):
        data = train["registered"][key]
        need(data["episodes"] == size*51 and data["targets"] == 51)
        need(data["early"] <= data["cells"] <= data["positions"])
    conditions, choices, result = {}, {}, {}
    for name, raw in doc["results"].items():
        stage, contract, order, mode = name.split("_")
        need(stage in ("first", "repeat") and contract in ("min", "all", "none", "half"))
        need(stage == "first" or contract == "min")
        need(order in ("0", "1") and mode in "DLSROIHTUX" and len(mode) == 1)
        r = dict(zip(doc["columns"], raw, strict=True))
        need(all(type(v) is int and v >= 0 for v in raw))
        n, positive, batches = r["n"], r["positive"], r["batches"]
        need((n, positive, batches) == ((53, 32, 32) if stage == "first" else (109, 85, 95)))
        delivery = tuple(r[k] for k in ("need", "filled", "rows"))
        need(conditions.setdefault((stage, contract), delivery) == delivery)
        pattern = tuple(r[k] for k in ("early", "ready", "refs", "spills", "stored", "second"))
        need(choices.setdefault((stage, mode), pattern) == pattern)
        need(r["filled"] == (0 if mode == "S" else r["matched"]) + r["extras"])
        need(r["matched"] <= r["early"] <= n)
        need(r["extra"]+r["expanded"] <= r["extras"] <= positive)
        need(r["max_refs"] <= r["refs"] <= 8*positive and r["max_legs"] <= 2*r["max_refs"])
        need(r["first_cpu"]+r["second_cpu"] <= r["desk_cpu"])
        need(r["count_time"] <= r["delivery_time"] <= r["wall"])
        if contract == "all":
            need(r["need"] == n and r["filled"] == positive)
        if contract == "none":
            need(not any(delivery))
        if contract == "min":
            need(r["filled"] == r["need"] <= batches)
        if mode in "DLS":
            need(r["early"] == n and not r["extra"] and r["filled"] == r["matched"])
        elif mode == "I":
            need(r["extra"] <= r["spills"] and r["extra"] + r["expanded"] == r["filled"])
        else:
            need(r["extra"] == r["extras"] and r["early"] == r["ready"])
        if mode != "I":
            need(not (r["spills"] or r["refs"] or r["expanded"]))
        if mode in "DL":
            need(not r["second"] and r["ready"] == n)
        need(r["second"] <= batches)
        r["bytes"] = r["desk_bytes"]+r["reader_bytes"]
        r["lookup"] = r["first_cpu"]+r["second_cpu"]
        r["cpu"] = r["host_cpu"]+r["desk_cpu"]+r["reader_cpu"]
        r["once"] = r["cpu"]+train["charges"].get(mode, (0, 0))[1]
        r["net"] = 2*r["matched"]-r["early"]
        result[stage, contract, int(order), mode] = r
    need(len(result) == 100)
    return result


def report():
    rows = validate(load("results"), load("training"))
    print("layer choice order policy n filled pred hits reread expanded bytes lookup count served wall cpu cold")
    for k, r in sorted(rows.items()):
        print(*k, *(r[key] for key in ("n", "filled", "early", "matched", "extra", "expanded", "bytes")),
              *(round(r[key]/1e6, 4) for key in ("lookup", "count_time", "delivery_time", "wall", "cpu", "once")))


if __name__ == "__main__":
    report()
