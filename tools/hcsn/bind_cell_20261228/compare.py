"""Compare real compiled transitions to the original Memory on generated requests."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from .symbols import BoundCell
from .qualify import require, address, ROOT
from ..binding_stem_20261228 import circuit

N_REQUESTS = 2048
SEED = 441591
PATHS = ("main", "slow", "reset", "compact_equal")


def f32_digest(array):
    return sha256(np.asarray(array, dtype="<f4").tobytes()).hexdigest()


def policy(scores):
    require(scores.dtype == np.float32 and scores.shape == (272, 4) and np.isfinite(scores).all(), "scores")
    out = []
    for vector in scores:
        if any(abs(x) < np.float32(.05) for x in vector):
            out.append(16)
        else:
            out.append(int("".join("1" if x > 0 else "0" for x in vector[::-1]), 2))
    return np.array(out, dtype=int).reshape(17, 16)


def run(owner, transition):
    ref = circuit.Memory(transition)
    candidate = BoundCell(owner, transition)
    rng = np.random.default_rng(SEED)
    counts = Counter()
    for k in range(N_REQUESTS):
        d = (16, 256)[k % 2]
        addr = address(d, int(rng.integers(d)))
        requested = None if k % 13 == 0 else int(rng.integers(16))
        old = candidate.version
        response = candidate.put(old, addr, requested)
        counts[response.status] += 1
        if response.status != "changed":
            require(candidate.version == old, "spurious generation")
        key = str(d)
        ref.put(key, requested, *addr)
        require(ref.get(key, *addr) == candidate.get(addr), "read mismatch")
        require(ref.fields[key].tobytes() == candidate.weights(d).tobytes(), "weight mismatch")
    require(ref.changed == counts["changed"] and ref.refused == counts["refused"], "counts")
    require(candidate.version.generation == 1 + ref.changed, "generation mismatch")
    return dict(changed=ref.changed, refused=ref.refused,
                unchanged=counts["unchanged"], payload=candidate.version.payload,
                transition_sha256=sha256(transition.astype("u1").tobytes()).hexdigest(),
                weight_mismatches=0)


def compare(folder, compiled):
    pins = {r["preset"]: r for r in map(json.loads, compiled.read_text().splitlines())}
    results = {}
    for size in ("0.1B", "0.5B", "1B"):
        pin = pins[size]
        record = dict(parent=pin["parent"], paths={})
        with np.load(folder / f"{size}.npz", allow_pickle=False) as cached:
            require(str(cached["manifest"]) == pin["parent"], "parent")
            require(f32_digest(cached["weight"]) == pin["readout"], "readout weights")
            for path in PATHS:
                scores = cached[path]
                require(f32_digest(scores) == pin["measurements"][path]["sha256"], "score hash")
                oracle = policy(scores)
                require(np.array_equal(oracle, circuit.table(scores)), "transition mismatch")
                record["paths"][path] = run(f"generated.{size}.{path}", oracle)
        results[size] = record
    return dict(seed=SEED, requests_per_path=N_REQUESTS, source="cached F32 score tables",
                requests=N_REQUESTS * len(results) * len(PATHS), results=results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("weights", type=Path)
    parser.add_argument("--compiled", type=Path, default=ROOT.parent / "hcsn_binding_20261228/compiled.jsonl")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    report = ROOT / "COMPARISON.json"
    text = json.dumps(compare(args.weights, args.compiled), indent=2, sort_keys=True, allow_nan=False) + "\n"
    if args.check:
        require(report.read_text() == text, "comparison changed")
    else:
        report.write_text(text)
    print(text, end="")
