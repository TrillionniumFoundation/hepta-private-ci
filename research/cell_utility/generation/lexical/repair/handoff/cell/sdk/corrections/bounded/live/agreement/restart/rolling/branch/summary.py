"""Paired latency, caller results and consumed events, including unmatched deadlines."""
from collections import Counter
import json
from pathlib import Path
from statistics import median

from .replay import CEILING
from .timing import DIRECT, ROUTES, PHASES

HERE = Path(__file__).resolve().parent


def stats(rows):
    return dict(n=len(rows), med=median(rows) if rows else None, total=sum(rows),
                low=min(rows, default=None), high=max(rows, default=None))


def ledger(row, route):
    common = dict(first=row["first_timely"], before=row["events"])
    if not row["eligible"]:
        return dict(common, timely=row["first_timely"], seen=row["first"]["reply_seen"],
                    elapsed=row["first_ns"] if row["first"]["reply_seen"] else row["overhead_ns"],
                    all_in=row["wall_ns"], stopped=row["overhead_ns"], events=row["events"],
                    last=row["stage"], mode="skipped", started=0, sent=False, wire=0, shutdown=0,
                    reused=False, workers=0)
    item = row[route]
    charged = (row["setup_ns"]+row["overhead_ns"]+row["remove_ns"]+row["original_verify_ns"]
               +sum(row["copy"][field] for field in ("snapshot_ns", "copy_ns", "verify_ns"))
               +item["origin_check_ns"]+item["measured_ns"])
    return dict(common, timely=item["timely"], seen=item["seen"], elapsed=item["total_ns"],
                all_in=charged, stopped=item["stop_ns"], events=item["events"], last=item["last"],
                mode=item["mode"], started=bool(item["started"]), workers=item["started"],
                sent=item["sent"], reused=item["reused"], wire=item["observed_bytes"],
                shutdown=item["closing_bytes"])


def group(rows):
    result = dict(n=len(rows), before=Counter(r["stage"] for r in rows),
                  eligible=sum(r["eligible"] for r in rows),
                  direct=sum(r["eligible"] and r["stage"] in DIRECT for r in rows))
    pairs = []
    for route in ROUTES:
        bills = [ledger(r, route) for r in rows]
        item = {k: sum(v[k] for v in bills) for k in
                ("first", "before", "events", "timely", "seen", "sent", "started",
                 "workers", "wire", "shutdown", "reused")}
        item.update(last=Counter(v["last"] for v in bills),
                    full_timely=sum(v["seen"] and v["all_in"] <= CEILING for v in bills),
                    stopped_timely=sum(v["timely"] and v["stopped"] <= CEILING for v in bills),
                    elapsed=stats([v["elapsed"] for v in bills]),
                    full=stats([v["all_in"] for v in bills]))
        result[route] = item
        pairs.append(bills)
    ordinary, split = pairs
    result["paired"] = Counter("both" if a["timely"] and b["timely"] else
                               "regular" if a["timely"] else "split" if b["timely"] else "neither"
                               for a, b in zip(ordinary, split, strict=True))
    result["saved"] = stats([a["elapsed"]-b["elapsed"] for a, b in zip(ordinary, split, strict=True)])
    return result


def summary(raw):
    rows = raw["rows"]
    active = [r for r in rows if r["eligible"]]
    times = {k: stats([r[k] for r in rows]) for k in ("setup_ns", "first_ns", "first_cleanup_ns",
                                                        "first_audit_ns", "wall_ns", "remove_ns")}
    times.update({k: stats([r["copy"][k] for r in active])
                  for k in ("snapshot_ns", "copy_ns", "verify_ns", "bytes_per_copy")})
    times["original_verify_ns"] = stats([r["original_verify_ns"] for r in active])
    for route in ROUTES:
        times[route] = {k: stats([r[route][k] for r in active])
                        for k in ("elapsed_ns", "origin_check_ns", "close_ns", "verify_ns")}
    views = dict(all=rows, attempts=active,
                 direct=[r for r in active if r["stage"] in DIRECT],
                 fallback=[r for r in active if r["stage"] not in DIRECT])
    views.update({phase: [r for r in active if r["stage"] == phase] for phase in PHASES})
    for route in ROUTES:
        views["first_"+route] = [r for r in active if r["stage"] in DIRECT and r["order"] == route]
    choices = sorted({(r["arm"], r["first_ms"]) for r in rows})
    for arm, first in choices:
        views[arm+"_"+str(first)] = [r for r in rows if r["arm"] == arm and r["first_ms"] == first]
    return dict(timing=times, metrics={k: group(v) for k, v in views.items()})


if __name__ == "__main__":
    print(json.dumps(summary(json.loads((HERE/"results.json").read_text())), indent=2, sort_keys=True))
