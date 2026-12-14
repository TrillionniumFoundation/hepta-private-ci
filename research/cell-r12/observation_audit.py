"""Independent full-log audit. Imports no experiment, Owner, HIA or shared helpers.

Usage: python3 -B observation_audit.py ARTIFACT_DIR --report independent_audit.json
Reads frozen full-run artifacts; computes scores from closed-form matured sets,
not the implementation's event queue. Does not rewrite any collected artifact.
"""
import argparse
import collections
import gzip
import hashlib
import itertools
import json
import time
from pathlib import Path

MODES = ("observation_now", "both_delayed", "mixed")
STREAMS, POINTS = 64, 256
SOURCE_HASHES = {
    "PROTOCOL.md": "d19ba91a598283751c6c49e36d9b8dd4f37274cd83a4fc400e8fce83d9528b19",
    "experiment.py": "026a271e137048b1510ac49e86ea7ae4b0bf11c979846c778fdc680dd4b2f689",
    "checks.py": "dc186ac6db48b18cea8dcf525e8701309de8857890758df2304e001d6643079f",
    "run.py": "d0b61af2e570a2c004eed07bdac2587687e23dea6546a5dd087e3032b79993b0",
    "pack.py": "17de3c0010269c9993087419b39e6cd404f6b58dadb05154c3287b8fcb264c0e",
    "../delayed_learning/owner.py": "b9bd4c8a41ad70e53d214142fbecdeb1e56556121cf3f7be4cb404de4069087e",
    "../delayed_learning/native.py": "eb05be002aaf08fdafae37d56dbf63e0f7d135a77641eed8da59564eb01a4139",
}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def compact(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def digest(value):
    return hashlib.sha256(value).hexdigest()


def h(series, index, purpose):
    text = f"observation-v1/{series}/{index}/{purpose}"
    return hashlib.sha256(text.encode()).digest()


def world(series):
    period = (8, 16, 24)[series % 3]
    increments = []
    for i in range(1, POINTS + 1):
        cycle = 3 * (1 if (i + series) % period < period / 2 else -1)
        increments.append(cycle + (i // 64 + series) % 3 - 1
                          + h(series, i, "noise")[0] % 5 - 2)
    values = list(itertools.accumulate(increments, initial=0))
    labels = [None] + [int(change > 0) for change in increments]
    return values, labels


def calendar(series, mode):
    observations, credits = [0], [None]
    for i in range(1, POINTS + 1):
        b = h(series, i, "observation")
        if mode == "mixed":
            at = None if b[0] < 26 else i + 1 + (40 if b[0] < 52 else b[1] % 11)
        else:
            at = i + (1 if mode == "observation_now" else 13)
        observations.append(at)
    for i in range(1, POINTS + 1):
        b = h(series, i, "credit")
        absent = mode == "mixed" and b[0] < 26
        nominal = i + (2 + b[1] % 24 if mode == "mixed" else 13)
        dependencies = observations[i - 1:i + 1]
        credits.append(None if absent or None in dependencies else max(nominal, *dependencies))
    return observations, credits


def check_series(rows, series, mode):
    values, labels = world(series)
    observations, credits = calendar(series, mode)
    totals, ties = collections.Counter(), collections.Counter()
    for tick, row in enumerate(rows, 1):
        where = f"{mode}/series={series}/tick={tick}"
        seen = [i for i, at in enumerate(observations) if at is not None and at <= tick]
        recent = seen[-8:]
        first, last = recent[0], recent[-1]
        prior = recent[-2] if len(recent) > 1 else last
        season = {tick - 9, tick - 8}
        available = season.issubset(seen)
        votes = [int(values[last] > values[prior]), int(values[last] > values[first]),
                 int(sum(values[i] for i in recent) > len(recent) * values[last]),
                 int(values[tick - 8] > values[tick - 9]) if available else 0, 0, 1]
        sources = [[i, observations[i], values[i]] for i in sorted(set(recent) | (season if available else set()))]
        matured = [i for i in range(1, tick) if credits[i] is not None and credits[i] <= tick]
        scores = [sum(rows[i - 1]["votes"][j] == labels[i] for i in matured) for j in range(6)]
        require(all(i < tick and at <= tick for i, at, _ in sources), where + ": future source")
        require(all(observations[i] <= credits[i] and observations[i - 1] <= credits[i]
                    for i in matured), where + ": credit source not closed")
        winner = min(range(6), key=lambda j: (-scores[j], j))
        action = votes[winner]
        expected = dict(series=series, mode=mode, tick=tick, frontier=seen[-1],
                        observed_count=len(seen), sources=sources, votes=votes,
                        scores=scores, action=action)
        require(compact(row) == compact(expected), where + ": decision/provenance mismatch")
        top = [j for j in range(6) if scores[j] == scores[winner]]
        if len(top) > 1:
            ties["tied_maximum"] += 1
            ties["observable_disagreement" if len({votes[j] for j in top}) > 1
                 else "same_action_internal_index_unobservable"] += 1
        totals["hits"] += action == labels[tick]
        totals["last_direction_hits"] += votes[0] == labels[tick]
        majority = int(sum(votes) > 3) if sum(votes) != 3 else votes[0]
        totals["majority_hits"] += majority == labels[tick]
    admitted = [i for i in range(1, POINTS + 1) if credits[i] is not None]
    for i in admitted:
        totals["late" if credits[i] - i >= 32 else "applied"] += 1
    totals.update(points=POINTS, streams=1, observations=sum(t is not None for t in observations),
                  missing_observations=sum(t is None for t in observations),
                  missing_labels=POINTS - len(admitted))
    final = [sum(rows[i - 1]["votes"][j] == labels[i] for i in admitted) for j in range(6)]
    require(len(admitted) + totals["missing_labels"] == POINTS, "label partition")
    return dict(totals=dict(totals), final_scores=final,
                decisions_sha256=digest(compact(rows))), ties, POINTS + 12 * len(admitted)


def audit(directory):
    published = json.loads((directory / "results.json").read_text())
    require(published["schema"] == "hepta.observation-visible.v1", "schema")
    require(published["sanity"] is False, "only a full run is accepted")
    require((published["streams"], published["points_per_stream"]) == (STREAMS, POINTS), "size")
    require(published["sources"] == SOURCE_HASHES, "frozen source identity")
    require(set(published["modes"]) == set(MODES), "mode coverage")
    modes, actions, expected_calls, log_hashes = {}, {}, {}, {}
    for mode in MODES:
        require(len(published["modes"][mode]["series"]) == STREAMS, mode + ": series coverage")
        path = directory / (mode + ".jsonl.gz")
        with gzip.open(path, "rt") as handle:
            rows = [json.loads(line) for line in handle]
        require(len(rows) == STREAMS * POINTS, mode + ": missing/extra decision rows")
        totals, ties, operations = collections.Counter(), collections.Counter(), 0
        for series in range(STREAMS):
            group = rows[series * POINTS:(series + 1) * POINTS]
            record, local_ties, calls = check_series(group, series, mode)
            require(record == published["modes"][mode]["series"][series], mode + ": series result")
            totals.update(record["totals"])
            ties.update(local_ties)
            operations += calls
        require(dict(totals) == published["modes"][mode]["totals"], mode + ": total result")
        modes[mode] = dict(totals=dict(totals), tie_checks=dict(ties))
        actions[mode] = [row["action"] for row in rows]
        expected_calls[mode] = operations
        log_hashes[path.name] = digest(path.read_bytes())
    differences = {mode: sum(a != b for a, b in zip(actions[MODES[0]], sequence, strict=True))
                   for mode, sequence in actions.items()}
    require(differences == published["comparisons"], "cross-mode decision differences")
    measurements = json.loads((directory / "measurements.json").read_text())
    pairs = [(r["mode"], r["backend"]) for r in measurements["runs"]]
    require(set(pairs) == set(itertools.product(MODES, ("native", "scalar"))) and len(pairs) == 6,
            "measurement coverage")
    for run in measurements["runs"]:
        require(run["operation_calls"] == expected_calls[run["mode"]], "reported operation count")
    return dict(schema="hepta.observation-independent-audit.v1", verified=True,
                native_decisions=STREAMS * POINTS * len(MODES), modes=modes,
                differences=differences, expected_operation_calls_per_backend=expected_calls,
                log_sha256=log_hashes, source_sha256=digest(Path(__file__).read_bytes()),
                limits=["No HIA/backend-execution attestation from logs alone",
                        "Equal-action ties do not reveal the internal selected index",
                        "Timing values are reported measurements, not independently timed here"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    wall, cpu = time.perf_counter(), time.process_time()
    result = audit(args.directory)
    result["audit_cost"] = dict(wall_seconds=time.perf_counter()-wall,
                                cpu_seconds=time.process_time()-cpu)
    encoded = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.report:
        args.report.write_text(encoded)
    print(encoded, end="")


if __name__ == "__main__":
    main()
