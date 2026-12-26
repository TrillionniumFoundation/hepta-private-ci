"""Pair each recovery against the first-attempt prefix of its own run."""
from collections import Counter
import json
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parent


def read(name):
    return json.loads((ROOT/name).read_text())


def timing(values):
    if not values:
        return {}
    return dict(n=len(values), minimum=min(values), median=median(values), maximum=max(values), total=sum(values))


def wire(steps):
    total = Counter()
    for step in steps:
        total.update(step["wire"])
    return dict(total)


def summarize(rows):
    first = [v["first"] for v in rows]
    retries = [v["retry"] for v in rows if v["retry"]]
    unconfirmed = [v for v in rows if not v["first"]["reply_seen"]]
    pending = [v for v in rows if v["stage"] == "consumed"]
    transitions = Counter(f'{v["stage"]}/{v["last"]}' for v in rows)
    metrics = dict(n=len(rows), first=dict(Counter(k["outcome"] for k in first)),
                   status=dict(Counter(v["stage"] for v in rows)), last=dict(Counter(v["last"] for v in rows)),
                   transitions=dict(transitions), first_seen=sum(k["reply_seen"] for k in first),
                   retries=len(retries), retry_outcome=dict(Counter(k["outcome"] for k in retries)),
                   resubmit=sum(k["issued"] for k in retries), submitted=sum(k["issued"] for k in first+retries),
                   deferred=sum(k["old_alive"] for k in first+retries), peer_exits=sum(k["reader_exited"] for k in first),
                   timely=sum(v["timely"] for v in rows), received=sum(v["received"] for v in rows),
                   recovered=sum(v["timely"] for v in unconfirmed), hidden_done=sum(
                       v["last"] == "done" and not v["received"] for v in rows),
                   consumed=len(pending), pending_timely=sum(v["timely"] for v in pending),
                   replayed=sum(k["reused"] for k in retries), over=sum(bool(v["exceeded_ns"]) for v in rows),
                   first_wire=wire(first), retry_wire=wire(retries))
    for name in ("setup_ns", "elapsed_ns", "charged_ns", "full_ns", "audit_ns", "exceeded_ns"):
        metrics[name] = timing([v[name] for v in rows])
    for name in ("remaining_ns", "available_ns", "progress_ns"):
        metrics[name] = timing([v[name] for v in unconfirmed])
    metrics["first_ns"] = timing([k["elapsed_ns"] for k in first])
    metrics["retry_ns"] = timing([k["elapsed_ns"] for k in retries])
    metrics["recovery_boot_ns"] = timing([k["launch_ns"] for k in retries])
    metrics["spent_on_second_ns"] = sum(v["elapsed_ns"]-v["first"]["elapsed_ns"] for v in unconfirmed)
    return metrics


def summary():
    runs = read("results.json")["runs"]
    rows = [v for group in runs.values() for values in group.values() for v in values]
    return dict(total=summarize(rows),
                arms={k: summarize([v for values in group.values() for v in values]) for k, group in runs.items()},
                cells={k: {m: summarize(values) for m, values in group.items()} for k, group in runs.items()})


if __name__ == "__main__":
    print(json.dumps(summary(), indent=2, sort_keys=True))
