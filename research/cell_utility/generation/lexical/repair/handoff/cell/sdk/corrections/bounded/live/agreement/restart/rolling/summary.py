"""Cost envelopes for all measured trial prefixes. No private event data."""
from collections import Counter
from fractions import Fraction
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PERIODS = ("1", "4", "16", "64", "0")


def load(name):
    return json.loads((ROOT/name).read_text())


def envelope(lines):
    """Nonempty open rate-ratio intervals in which a line beats every distinct other line."""
    winners = {}
    for k, (intercept, slope) in lines.items():
        low, high, possible = Fraction(0), None, True
        for other, rate in lines.values():
            a, b = slope-rate, other-intercept
            if a == 0:
                if b < 0:
                    possible = False
                continue
            bound = Fraction(b, a)
            if a > 0:
                high = bound if high is None else min(high, bound)
            else:
                low = max(low, bound)
        if possible and (high is None or low < high):
            winners[k] = dict(minimum=str(low), maximum=str(high) if high is not None else None)
    return winners


def add(rows):
    counts = Counter()
    for row in rows:
        counts.update(row)
    return dict(counts)


def check(owner):
    assert set(owner) == set(PERIODS)
    for cadence, block in owner.items():
        interval = int(cadence)
        assert block["trials"] == block["restore_ns"]["count"] == 148
        assert block["suffix"]["maximum"] == (interval-1 if interval else 148)
        assert block["suffix"]["total"] == sum(i % interval if interval else i for i in range(1, 149))
        sender = block["work"]["sender"]
        assert sender["snapshots"] == (148//interval if interval else 0)
        assert sender["logical"] == sender["snapshot_size"]+sender["intents"]+sender["acks"]
        assert all(owner["0"][k] == block[k] for k in ("windows", "events", "cross_ops", "wrong"))
        assert block["work"]["reader"]["commits"] == block["cross_ops"]
        for location in ("64", "127", "148"):
            stop = block["restarts"][location]
            assert stop["suffix"] == (int(location) % interval if interval else int(location))
            assert stop["elapsed"] >= stop["ready"]


def summarize(rows):
    sender = add(x["work"]["sender"] for x in rows)
    reader = add(x["work"]["reader"] for x in rows)
    trials = sum(x["trials"] for x in rows)
    service = sender["cpu"]+reader["cpu"]
    writing = sender["write_bytes"]+reader["write_bytes"]
    local = sum(x["restore_ns"]["total"] for x in rows)
    return dict(
        sender=sender, reader=reader, service_cpu=service, writing=writing, rebuild_cpu=local,
        trials=trials, events=sum(x["events"] for x in rows), wrong=sum(x["wrong"] for x in rows),
        restore_clock=sum(x["wall_ns"]["total"] for x in rows),
        wall_restarts={n: [x["restarts"][n]["elapsed"] for x in rows] for n in ("64", "127", "148")},
        retained=add(x["final"] for x in rows),
        max_history=max(x["input_replay"]["maximum"] for x in rows),
        max_tail=max(x["peak"]["tail"] for x in rows),
        max_checkpoint=max(x["peak"]["checkpoint"] for x in rows),
        max_live_files=max(x["peak"]["retained"] for x in rows),
        max_suffix=max(x["suffix"]["maximum"] for x in rows))


def price(groups, penalty):
    return envelope({k: (row["service_cpu"]+penalty*row["writing"], row["rebuild_cpu"])
                     for k, row in groups.items()})


def summary():
    stored = load("results.json")
    source = stored["streams"]
    keys = ("gpt", "claude", "o4", "mini")
    assert set(keys) == set(source)
    for owner in source.values():
        check(owner)
    groups = {k: summarize([source[owner][k] for owner in keys]) for k in PERIODS}
    all_rates = {str(b): price(groups, b) for b in (0, 1, 10)}
    per_owner = {key: price({k: summarize([row]) for k, row in values.items()}, 0)
                 for key, values in source.items()}
    return dict(combined=groups, best=all_rates, separate=per_owner)


if __name__ == "__main__":
    print(json.dumps(summary(), indent=2, sort_keys=True))
