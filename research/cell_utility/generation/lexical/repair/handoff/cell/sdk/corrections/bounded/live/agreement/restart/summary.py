"""Cross-check the released totals without creating live databases."""
from collections import Counter
import json
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parent
PHASES = ("preview", "before", "after", "finish")


def load(name):
    return json.loads((ROOT/name).read_text())


def distribution(items):
    values = list(items)
    if not values:
        return None
    return dict(count=len(values), minimum=min(values), median=median(values), maximum=max(values),
                total=sum(values))


def collect(records, clocks, names):
    complete, recovered, stop = [], [], []
    for name in names:
        ref = records[name]["none"]
        final = ref["final"]
        assert final["pending"] == 0 and final["receiver_closed"] and final["confirmed"] == final["consumed"]
        assert ref["wire"]["tx"]+ref["wire"]["rx"] == ref["wire"]["total"]
        complete.append(ref)
        for stage, trial in records[name].items():
            assert trial["final"] == final and trial["terminal_repeat"] and trial["wrong"] == ref["wrong"]
            restart = trial["restart"]
            if not restart:
                if stage != "none":
                    stop.append(name)
                continue
            timing = clocks[name][stage]["interruption"]
            assert stage in PHASES and restart["stop_codes"] == [81, 82]
            assert restart["version_refused"] and restart["duplicate_rpc"] == int(stage != "before")
            assert timing["recovery"] == timing["spawn_and_rebuild"]+timing["retry"]
            before, after = restart["before"], restart["after"]
            assert before["pending"] == 1 and after["pending"] == 0
            assert before["confirmed"] <= before["consumed"] <= after["confirmed"] == after["consumed"]
            assert after["confirmed"] <= final["confirmed"]
            assert trial["wire"]["total"] == ref["wire"]["total"]+restart["extra_request_bytes"]
            recovered.append((stage, restart, timing))
    return dict(
        base_cases=len(names), consumed=sum(r["final"]["consumed"] for r in complete),
        wrong=sum(r["wrong"] for r in complete),
        interrupted=Counter(stage for stage, _, _ in recovered), untriggered=stop,
        duplicate_rpc=sum(r["duplicate_rpc"] for _, r, _ in recovered),
        committed_before_ack=sum(r["before"]["consumed"]-r["before"]["confirmed"] for _, r, _ in recovered),
        ready=distribution(clocks[n]["none"]["first_ready"] for n in names),
        control_wall=distribution(clocks[n]["none"]["run_with_probes"] for n in names),
        measurements={k: distribution(t[k] for _, _, t in recovered)
                      for k in ("spawn_and_rebuild", "retry", "recovery")},
        logs={k: distribution(r[k] for _, r, _ in recovered)
              for k in ("extra_request_bytes", "resend_tx", "resend_rx", "sender_replayed", "cached_replies")},
        retained={k: distribution(r["retained"][k] for r in complete)
                  for k in ("sender_bytes", "reader_bytes", "retained", "sender_blobs", "reader_blobs")},
        full_wire=distribution(r["wire"]["total"] for r in complete))


def summary():
    runs = load("results.json")
    times = load("runtime.json")["times"]
    short = sorted(k for k in times if k not in ("synthetic", "long"))
    assert len(short) == 18 and set(times) == set(runs)-{"withdrawal"}
    withdrawn = runs["withdrawal"]
    assert withdrawn["post"]["reader_blobs"] == withdrawn["post"]["sender_blobs"] == 0
    primary = ("gpt", "claude", "o4", "mini")
    return {group: collect(runs, times, names) for group, names in (
        ("synthetic", ["synthetic"]), ("main", primary), ("other", [n for n in short if n not in primary]),
        ("all_short", short), ("long", ["long"]))}


if __name__ == "__main__":
    print(json.dumps(summary(), sort_keys=True, indent=2))
