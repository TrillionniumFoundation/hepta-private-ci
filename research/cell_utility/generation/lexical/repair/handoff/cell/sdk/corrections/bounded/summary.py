"""Totals over the retained aggregate counts and per-branch clocks."""
from collections import Counter
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
PRIMARY = ("gpt", "claude", "o4", "mini")


def total(items):
    out = Counter()
    for item in items:
        out.update(item)
    return dict(out)


def group(data, clocks, keys):
    result = {}
    for pace, names in data[keys[0]].items():
        arms = {}
        for name in names:
            rows = [data[k][pace][name] for k in keys]
            counts = total({k: v for k, v in r.items() if k not in ("parts", "largest")} for r in rows)
            parts = total(r["parts"] for r in rows)
            timers = total(clocks[k][pace][name] for k in keys)
            assert counts["cold"] == sum(parts.values())
            assert counts["warm"] == counts["payload"]+counts["packets"]+31*len(keys)
            assert counts["with_length"] == counts["warm"]+2*counts["packets"]
            assert counts["bits"]+counts["pad"] == 8*counts["payload"]
            assert counts["packets"] == parts["acks"]
            arms[name] = dict(counts, largest=max(r["largest"] for r in rows), fees=parts, timing=timers)
        result[pace] = arms
    return result


def read(path):
    return json.loads((HERE/path).read_text())


def summary():
    data, clocks = read("results.json"), read("runtime.json")["times"]
    old = read("../results.json")["targets"]
    assert set(data) == set(clocks) == set(old) and len(data) == 18
    for k, methods in data.items():
        for schedule, models in methods.items():
            for name, info in models.items():
                ref = old[k]["main"][name.removeprefix("a")]
                assert all(info[v] == ref[v] for v in ("events", "errors", "wrong"))
                assert info["payload"] <= models["raw"]["payload"]
                assert info["bits"] <= info["ceiling"] == models["raw"]["bits"]
                assert info["warm"] <= models["raw"]["warm"]
                assert info["online_menu"] == info["events"]+2*info["packets"]
                assert info["cold"]-info["warm"] == ref["wire"]["cold"]-ref["wire"]["warm"]
                if schedule == "task" and not name.startswith("a"):
                    assert info["payload"] == ref["payload"]
                    assert info["warm"]+info["packets"] == ref["wire"]["warm"]
    return dict(main=group(data, clocks, PRIMARY), other=group(data, clocks, [k for k in data if k not in PRIMARY]))


if __name__ == "__main__":
    print(json.dumps(summary(), indent=2, sort_keys=True))
