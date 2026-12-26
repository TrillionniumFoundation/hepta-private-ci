"""Summaries from aggregate measurements only."""
from collections import Counter
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MAIN = ("gpt", "claude", "o4", "mini")


def load(name):
    return json.loads((ROOT/name).read_text())


def aggregate(rows):
    s = Counter()
    for row in rows:
        s.update(row)
    return dict(s)


def percentile(hist, q):
    cum = 0
    for delay, events in enumerate(hist):
        cum += events
        if 100*cum >= q*sum(hist):
            return delay
    raise ValueError("invalid histogram")


def measured(rows, times):
    totals = aggregate({k: v for k, v in row.items() if k not in ("waits", "bytes", "peak_events", "peak")}
                       for row in rows)
    total_waits = [sum(x) for x in zip(*(r["waits"] for r in rows), strict=True)]
    count = totals["events"]
    assert count == sum(total_waits)
    fees = aggregate(r["bytes"] for r in rows)
    assert sum(fees.values()) == totals["total"]
    assert fees["payload"]*8 == totals["bits"]+totals["pad"]
    backward = sum(fees.get(k, 0) for k in ("catalogue_ack", "start_ack", "preview", "ack", "receipt"))
    totals.update(waits=total_waits, average_wait=round(sum(i*n for i, n in enumerate(total_waits))/count, 7),
                  p95_wait=percentile(total_waits, 95), peak=max(r["peak"] for r in rows),
                  peak_events=max(r["peak_events"] for r in rows), fees=fees, backward=backward,
                  forward=totals["total"]-backward, per_event=round(totals["total"]/count, 7),
                  wall=aggregate(times))
    return totals


def verify(rows):
    initial = rows["1"]["preview"]
    assert initial["changed"] == 0
    for width, arms in rows.items():
        for name, row in arms.items():
            assert row["actual_wrong"] == initial["actual_wrong"]
            assert row["actual_wrong"]+row["lost"]-row["gained"] == row["live_wrong"]
            assert row["lost"]+row["gained"] <= row["changed"]
            assert row["live_missed"]+row["live_false"] <= row["live_wrong"]
            assert len(row["waits"]) == int(width)
            assert row["bits"] <= row["ceiling"]
            fees = row["bytes"]
            assert row["delivered"] == fees["ack"]
            assert row["events"] == sum(row["waits"])
            assert row["delivered"] <= row["batches"] <= row["delivered"]*int(width)
            if name == "attached":
                assert row["total"] == fees["payload"]+row["delivered"]
            else:
                assert fees["menu"] == row["events"]
                assert fees.get("flush", 0) == row["partial"]
                assert row["total"] == (200+row["events"]+row["partial"]+row["delivered"]
                                        +fees.get("preview", 0)+fees["payload"])
        assert arms["direct"]["peak"] >= arms["subscribe"]["peak"]
        assert arms["subscribe"]["total"] <= arms["direct"]["total"]
        assert arms["preview"]["total"] == arms["subscribe"]["total"]+arms["preview"]["bytes"]["preview"]


def group(keys, records, clocks):
    results = {}
    for width, arms in records[keys[0]].items():
        views = {}
        for name in arms:
            views[name] = measured([records[k][width][name] for k in keys], [clocks[k][width][name] for k in keys])
        views["archive_delta"] = {k: dict(
            wrong=records[k][width]["preview"]["live_wrong"]-records[k]["1"]["preview"]["live_wrong"],
            saved=records[k]["1"]["preview"]["total"]-records[k][width]["preview"]["total"])
            for k in keys}
        results[width] = views
    return results


def summary():
    records = load("results.json")
    clocks = load("runtime.json")["times"]
    assert len(records) == 18 and set(clocks) == set(records)
    for rows in records.values():
        verify(rows)
    return dict(main=group(MAIN, records, clocks),
                other=group([k for k in records if k not in MAIN], records, clocks))


if __name__ == "__main__":
    print(json.dumps(summary(), sort_keys=True, indent=2))
