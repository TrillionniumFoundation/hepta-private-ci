"""Compare immediate agreement, window waits and fees from published totals alone."""
from collections import Counter
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parent
MAIN = ("gpt", "claude", "o4", "mini")


def load(name):
    return json.loads((ROOT/name).read_text())


def totals(rows):
    s = Counter()
    for row in rows:
        s.update(row)
    return dict(s)


def validation(rows, baseline):
    for width, entries in rows.items():
        current = baseline[width]["preview"]
        initial = baseline["1"]["preview"]
        for mode, row in entries.items():
            assert row["live_wrong"] == row["actual_wrong"] == initial["actual_wrong"]
            assert row["live_missed"] == initial["live_missed"] and row["live_false"] == initial["live_false"]
            assert not row["changed"] and not row["lost"] and not row["gained"]
            assert sum(row["waits"]) == row["events"] == initial["events"]
            assert len(row["waits"]) == int(width)
            wire = row["bytes"]
            assert sum(wire.values()) == row["total"]
            assert wire["menu"] == row["events"] and wire["preview"] == initial["bytes"]["preview"]
            assert wire["payload"]*8 == row["bits"]+row["pad"]
            assert wire["ack"] == row["delivered"] and wire.get("flush", 0) == row["partial"]
            assert row["total"] == (200+row["events"]+wire["preview"]+wire["payload"]
                                    +row["delivered"]+row["partial"]+wire.get("extra", 0))
            if mode == "preflush":
                assert row["hint_bits"] == row["escaped"] == wire.get("extra", 0) == 0
            else:
                assert row["waits"] == current["waits"] and not row["forced"]
                assert row["hint_bits"] == 2*(row["events"]+row["escaped"])
                assert (row["escaped"]+3)//4 <= wire.get("extra", 0) <= row["escaped"]
                assert row["total"] == current["total"]+wire.get("extra", 0)
            if mode == "relay":
                assert row["extra_predictions"] == row["extra_updates"] == 0
            else:
                assert row["extra_updates"] == row["events"]
                assert 0 <= row["extra_predictions"] <= row["events"]
            if width == "1" and mode != "relay":
                assert row["total"] == initial["total"]


def view(data, clocks, base, keys):
    out = {"local": totals(clocks[k]["local"] for k in keys)}
    for w, models in data[keys[0]].items():
        out[w] = {}
        for mode in models:
            values = [data[k][w][mode] for k in keys]
            fields = totals({k: v for k, v in row.items() if k not in ("peak", "peak_events", "bytes", "waits")}
                            for row in values)
            fee = totals(row["bytes"] for row in values)
            waits = [sum(g) for g in zip(*(row["waits"] for row in values), strict=True)]
            saved = {k: base[k]["1"]["preview"]["total"]-data[k][w][mode]["total"] for k in keys}
            cost = totals(clocks[k][w][mode] for k in keys)
            out[w][mode] = dict(**fields, fee=fee, waits=waits, clock=cost,
                                average=round(sum(i*n for i, n in enumerate(waits))/sum(waits), 7),
                                peak=max(row["peak"] for row in values),
                                peak_events=max(row["peak_events"] for row in values),
                                archive_saved=saved, saved=sum(saved.values()),
                                added=sum(data[k][w][mode]["total"]-base[k][w]["preview"]["total"] for k in keys))
    return out


def summary():
    run, clocks, base = load("results.json"), load("runtime.json")["times"], load("../results.json")
    data = run["records"]
    assert len(data) == 18 and set(data) == set(clocks) == set(base)
    for k, rows in data.items():
        validation(rows, base[k])
    return dict(main=view(data, clocks, base, MAIN),
                other=view(data, clocks, base, [k for k in data if k not in MAIN]), faults=run["faults"])


if __name__ == "__main__":
    print(json.dumps(summary(), sort_keys=True, indent=2))
