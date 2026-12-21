"""Exhaustive action-pair checks; no model, RNG, payload sample or native call."""
import argparse
import gzip
import hashlib
import itertools
import json
from pathlib import Path
import sys
import time

PAIRS = ((0, 0), (1, 1), (1, 0), (2, 2), (2, 0))


def state(actions):
    first = latest = None
    writes = resets = accepted = 0
    for index, action in enumerate(actions):
        if action == 1:
            writes += 1
            if first is None:
                first = index
                accepted += 1
            latest = index
        elif action == 2:
            resets += 1
            first = latest = None
        elif action != 0:
            raise ValueError("action domain")
    assert (first is None) == (latest is None)
    return {"first": first, "latest": latest, "empty": first is None,
            "writes": writes, "resets": resets, "accepted": accepted,
            "microcommands": accepted + 2*writes + 2*resets + 2}


def check_pair(base, masked):
    b = state(base)
    m = state(masked)
    ib, im = base[0] == 1, masked[0] == 1
    assert not im or ib
    result = {}
    for slot in ("first", "latest"):
        survival = (lambda sequence: all(a != 2 for a in sequence[1:])) if slot == "first" else (
            lambda sequence: all(a == 0 for a in sequence[1:]))
        sb, sm = survival(base), survival(masked)
        cb, cm = b[slot] == 0, m[slot] == 0
        assert cb == (ib and sb) and cm == (im and sm)
        assert not sb or sm
        saved = int(im and sm and not sb)
        lost = int(ib and not im and sb)
        assert int(cm)-int(cb) == saved-lost
        result[slot] = {"base_correct": cb, "masked_correct": cm,
                        "saved_later": saved, "lost_initial": lost}
    assert not (b["latest"] == 0) or b["first"] == 0
    assert not (m["latest"] == 0) or m["first"] == 0
    for key in ("writes", "resets", "accepted", "microcommands"):
        assert m[key] <= b[key]
    return {"base": b, "masked": m, "comparison": result}


def main():
    if sys.flags.optimize:
        raise RuntimeError("assertion-enabled finite checks required")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    counts, aggregate = {}, {"first_saved": 0, "first_lost": 0,
                              "latest_saved": 0, "latest_lost": 0,
                              "strict_microcommand_reductions": 0}
    trace = args.out / "PATHS.jsonl.gz"
    total = 0
    with trace.open("xb") as raw:
        with gzip.GzipFile(fileobj=raw, filename="", mode="wb", mtime=0) as out:
            for n in range(1, 8):
                count = 0
                for pairs in itertools.product(PAIRS, repeat=n):
                    base = tuple(p[0] for p in pairs)
                    masked = tuple(p[1] for p in pairs)
                    result = check_pair(base, masked)
                    for slot in ("first", "latest"):
                        aggregate[slot+"_saved"] += result["comparison"][slot]["saved_later"]
                        aggregate[slot+"_lost"] += result["comparison"][slot]["lost_initial"]
                    aggregate["strict_microcommand_reductions"] += (
                        result["masked"]["microcommands"] < result["base"]["microcommands"])
                    out.write((json.dumps({"n": n, "base": base, "masked": masked,
                                          "result": result}, separators=(",", ":"))+"\n").encode())
                    total += 1
                    count += 1
                assert count == 5**n
                counts[str(n)] = count
    assert total == 97655
    report = {"status": "PASS_PATHWISE_FINITE_CHECKS", "paths": total,
              "counts_by_length": counts, "aggregate_enumeration_counts_not_probabilities": aggregate,
              "trace_sha256": hashlib.sha256(trace.read_bytes()).hexdigest(),
              "trace_bytes": trace.stat().st_size, "fits": 0, "rng_draws": 0,
              "native_calls": 0, "wall_ns": time.perf_counter_ns()-wall,
              "process_cpu_ns": time.process_time_ns()-cpu}
    (args.out/"RESULT.json").write_text(json.dumps(report, indent=2)+"\n")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
