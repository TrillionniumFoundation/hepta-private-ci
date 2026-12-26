"""Paired costs, deadline-free comparison and conditional restart price."""
from collections import Counter
import json
from pathlib import Path
from statistics import median

from .replay import ROUTES, SIDES, PHASES, FIELDS, SYNTHETIC

HERE = Path(__file__).resolve().parent
CHANNELS = ("ready_bytes", "control", "host", "peer", "shutdown_bytes")


def dist(series):
    return dict(n=len(series), total=sum(series), med=median(series), minimum=min(series),
                maximum=max(series), positive=sum(v > 0 for v in series))


def breakeven(differences, launches):
    budget = sum(differences)
    values = sorted(launches, reverse=True)
    count, running = 0, 0
    for delay in values:
        running += delay
        if running < budget:
            count += 1
    return dict(remaining=budget, extra=sum(values), uniform_threshold=budget/sum(values),
                any_strict_max_count=count if budget > 0 else None)


def metrics(items):
    times = {}
    for name in ROUTES:
        rows = [p[name] for p in items]
        costs = {s: {k: sum(row["costs"][s][k] for row in rows) for k in FIELDS} for s in SIDES}
        channels = {k: sum(row[k] for row in rows) for k in CHANNELS}
        times[name] = dict(ready=dist([row["ready_ns"] for row in rows]),
                           reply=dist([row["reply_ns"] for row in rows]),
                           full=dist([row["full_ns"] for row in rows]),
                           repeat=dist([row["repeat_read_ns"] for row in rows]),
                           wire=channels, no_workers=sum(not row["started"] for row in rows),
                           before=sum(row["first"] for row in rows), after=sum(row["last"] for row in rows),
                           costs=costs)
    reply = [p["regular"]["reply_ns"]-p["direct"]["reply_ns"] for p in items]
    full = [p["regular"]["full_ns"]-p["direct"]["full_ns"] for p in items]
    cold = [p["direct"]["restart"]["ready_ns"] for p in items]
    resumed = [a-b for a, b in zip(reply, cold, strict=True)]
    total = [p["direct"]["reply_ns"]+p["direct"]["restart"]["ready_ns"] for p in items]
    assert all(p["regular"]["first"] == p["regular"]["last"] == p["direct"]["first"]
               == p["direct"]["last"] for p in items)
    restart_wire = {k: sum(p["direct"]["restart"][k] for p in items) for k in CHANNELS}
    return dict(n=len(items), stage=Counter(p["phase"] for p in items),
                original_increment=sum(p["regular"]["first"]-p["initial"] for p in items),
                reply_saved=dist(reply), full_saved=dist(full), continued_saved=dist(resumed),
                continued_total=dist(total), restart=dist(cold), charged=breakeven(reply, cold),
                restart_wire=restart_wire, **times)


def report(observations):
    output = {}
    for panel in ("synthetic", "development"):
        streams = {key: value for key, value in observations["streams"].items()
                   if (key in SYNTHETIC) == (panel == "synthetic")}
        items = [p for stream in streams.values() for p in stream["paired"]]
        result = dict(all=metrics(items), unavailable=sum(len(s["no_window"]) for s in streams.values()),
                      profile={key: v["profile"] for key, v in streams.items()})
        for name, subset in (
            *[(key, stream["paired"]) for key, stream in streams.items()],
            *[(phase, [p for p in items if p["phase"] == phase]) for phase in PHASES],
            *[(key, [p for p in items if bool(p["trial"] % 4) == ordinary])
              for ordinary, key in ((False, "checkpoint"), (True, "ordinary"))],
            *[("first_"+route, [p for p in items if p["first_route"] == route]) for route in ROUTES],
        ):
            if subset:
                result[name] = metrics(subset)
        output[panel] = result
    return output


if __name__ == "__main__":
    print(json.dumps(report(json.loads((HERE/"results.json").read_text())), sort_keys=True, indent=2))
