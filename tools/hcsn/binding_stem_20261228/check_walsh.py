"""Cross-check HIA fast weights and, optionally, paired unlabeled story replays."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from random import Random
import tempfile
from unittest.mock import patch

import numpy as np

from tools.hcsn.binding_stem_20261228 import circuit, interpret
if __package__:
    from .native_walsh import NativeMemory, WalshCore
else:
    from native_walsh import NativeMemory, WalshCore


def require(condition, message):
    if not condition:
        raise ValueError(message)


def replay(core, weights, prepared, predictions, *, receipts=None):
    # Load only the two lists of sentences. Do not access labels or metadata.
    datasets = {}
    for split, filename in (("original", "stories.json"), ("renamed", "renamed_stories.json")):
        stories = json.loads((prepared / filename).read_bytes())
        require(isinstance(stories, list) and stories and all(
            isinstance(row, list) and row and all(
                type(x) is str and x.endswith((".", "?")) for x in row) for row in stories),
            "expected sentence-only story lists")
        datasets[split] = stories
    outputs, measurements, parents = {}, {}, {}
    for size in circuit.SIZES:
        with np.load(weights / (size + ".npz"), allow_pickle=False) as archive:
            parents[size] = str(archive["manifest"].item())
            for key in ("main", "slow", "compact_equal", "reset"):
                scores = archive[key]
                transition = core.decode(scores)
                require(np.array_equal(transition, circuit.table(scores)), "transition mismatch")
                name = size + "_" + key
                info = measurements[name] = {
                    "scores_sha256": sha256(scores.tobytes(order="C")).hexdigest(),
                    "equal_transition_rows": int(transition.size)}
                for split, data in datasets.items():
                    # Use an isolated CLI process. Restore the original parser class after each run.
                    with patch.object(interpret, "Memory", lambda t: NativeMemory(t, core)):
                        answers, stats = interpret.stream(data, transition)
                    require(len(answers) == sum(s.endswith("?") for row in data for s in row)
                            and answers, "incomplete question replay")
                    outputs[split, name] = answers
                    stats.pop("seconds")
                    info[split] = {"stories": len(data), "questions": len(answers), **stats}

    # No Python prediction files are opened until every HIA run is finished.
    for split in datasets:
        reference = json.loads((predictions / split / "summary.json").read_bytes())
        for name, info in measurements.items():
            expected = json.loads((predictions / split / (name + ".json")).read_bytes())
            actual = outputs[split, name]
            require(type(expected) is list and actual == expected, "ordered output mismatch")
            counters = {k: v for k, v in reference[name].items() if k != "seconds"}
            require(counters == {k: v for k, v in info[split].items()
                                 if k not in ("stories", "questions")}, "story counter mismatch")
            info[split]["equal_ordered_outputs"] = len(actual)
            info[split]["equal_counters"] = True
    if receipts is not None:
        rows = [json.loads(line) for line in receipts.read_bytes().splitlines()]
        require([row["preset"] for row in rows] == list(circuit.SIZES), "receipt sizes")
        for row in rows:
            size = row["preset"]
            require(parents[size] == row["parent"], "parent manifest mismatch")
            for key in ("main", "slow", "compact_equal", "reset"):
                digest = row["measurements"][key]["sha256"]
                require(measurements[size + "_" + key]["scores_sha256"] == digest,
                        "transition score fingerprint mismatch")
    return dict(parent_manifests=parents, checked_compilation_receipts=receipts is not None,
                runs=measurements)


def stress(core, dim):
    n = circuit.N
    seed = 20261228 + dim
    rng = Random(seed)
    # Initial writes cover all addresses. Later choices depend on the previous value
    # and sometimes reject. The empty row admits all values so capacity can be filled.
    transition = circuit.dictionary()
    for old in range(n):
        for requested in range(n):
            transition[old, requested] = (7*old + 5*requested + 2) % (n+1)
    ref = circuit.Memory(transition)
    mem = NativeMemory(transition, core)
    shadow = [None]*dim
    scale = 4 if dim == n else 16
    keys = [(k,) if dim == n else divmod(k, n) for k in range(dim)]
    reads = erases = peak = 0

    def verify(index):
        nonlocal reads
        k = keys[index]
        require(mem.get("x", *k) == ref.get("x", *k) == shadow[index], "address read")
        reads += 1

    def step(index, value):
        nonlocal erases, peak
        old = shadow[index]
        k = keys[index]
        ref.put("x", value, *k)
        mem.put("x", value, *k)
        if value is None:
            erases += 1
            shadow[index] = None
        else:
            selected = int(transition[n if old is None else old, value])
            if selected != n:
                shadow[index] = selected
        verify(index)
        a = mem.fields["x"]
        require(np.array_equal(a.T, ref.fields["x"] * scale), "scaled field mismatch")
        peak = max(peak, int(np.abs(a).max()))
        require(peak <= dim, "field magnitude")
        require((mem.count, mem.refused, mem.changed) == (ref.count, ref.refused, ref.changed),
                "event counters")

    for i in range(dim):
        step(i, 0)  # attain the bound at column zero
    require(peak == dim and all(x == 0 for x in shadow), "full capacity")
    for i in range(dim):
        verify(i)
    for i in range(32768):
        index = rng.randrange(dim)
        step(index, None if rng.randrange(8) == 0 else rng.randrange(n))
        verify((index + rng.randrange(1, dim)) % dim)
        if (i+1) % 512 == 0:
            for j in range(dim):
                verify(j)
    for i in range(dim):
        step(i, None)
    for i in range(dim):
        verify(i)
    require(mem.refused > 0 and not mem.fields["x"].any(), "rejection or erase coverage")
    return dict(dim=dim, seed=seed, random_steps=32768, writes=mem.count,
                erases=erases, refused=mem.refused, changed=mem.changed,
                checked_address_reads=reads, exact_whole_field_checks=mem.count,
                peak_abs_integer=peak, final_nonzero=0)


def boundaries(core):
    v = np.float32(.05)
    lower, upper = np.nextafter(v, np.float32(0)), np.nextafter(v, np.float32(1))
    samples = np.array([0, -0., v, -v, lower, -lower, upper, -upper,
                        np.finfo(np.float32).max, -np.finfo(np.float32).max], dtype="<f4")
    scores = np.ones((272, 4), dtype="<f4")
    for col in range(4):
        scores[col*len(samples):(col+1)*len(samples), col] = samples
    require(np.array_equal(core.decode(scores), circuit.table(scores)), "F32 threshold")
    mem = NativeMemory(circuit.dictionary(), core)
    mem.put("x", 0, 5)
    mem.put("x", 0, 5)
    require(mem.count == 2 and mem.changed == 1, "idempotence")
    rejects = [
        lambda: mem.get("x", 5, 0), lambda: mem.get("x"), lambda: mem.get("x", 0, 0, 0),
        lambda: mem.get("x", 16), lambda: mem.get("x", -1), lambda: mem.get("x", 0.5),
        lambda: mem.put("x", True, 0), lambda: mem.put("x", 16, 0),
        lambda: NativeMemory(np.full((17, 16), 17), core),
        lambda: NativeMemory(np.full((17, 16), -1), core),
        lambda: NativeMemory(np.zeros((17, 16)), core),
        lambda: NativeMemory(np.zeros((16, 16), int), core),
        lambda: core.decode(scores[:-1]), lambda: core.decode(scores.astype(np.float64)),
        lambda: core.decode(np.full_like(scores, np.nan)),
        lambda: core.decode(np.full_like(scores, np.inf)),
    ]
    for test in rejects:
        try:
            test()
        except ValueError:
            continue
        raise AssertionError("invalid input accepted")
    require(mem.count == 2 and mem.get("x", 5) == 0, "invalid edit changed field")
    mem._fields["x"][0, 0] += 1  # inject a malformed code for this test only
    try:
        mem.get("x", 5)
    except ArithmeticError:
        return dict(invalid_inputs_rejected=len(rejects), bad_codes_rejected=1,
                    distinct_threshold_cases=4*len(samples), unchanged_repeat=True)
    raise AssertionError("malformed field decoded")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replay", nargs=3, metavar=("WEIGHTS", "PREPARED", "PREDICTIONS"),
                        type=Path)
    parser.add_argument("--receipts", type=Path, help="also verify compiled.jsonl score hashes")
    options = parser.parse_args()
    if options.receipts and not options.replay:
        parser.error("--receipts requires --replay")
    with tempfile.TemporaryDirectory(prefix="hia-walsh-") as tmp:
        core = WalshCore(tmp)
        report = dict(build=core.report, boundaries=boundaries(core),
                      stress=[stress(core, d) for d in (16, 256)])
        if options.replay:
            report["replay"] = replay(core, *options.replay, receipts=options.receipts)
        print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
