"""Exact finite counterexamples for the audited ASCII feature contract.

This is a mathematical reconstruction, not execution of Rust, native consensus,
training, a benchmark of model quality, or a source-qualification test suite.
Inputs are authored here; no user/provider trace is collected or relabeled.
"""

from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import struct
import time


ROOT = Path(__file__).resolve().parent
PROFILE_SOURCE = ROOT / "source/trillionnium/crates/trnm-mvcc-fee/src/model_task_windows_v1.rs"
EXPECTED_BLOB = "f2f877799b42c6b8d86c2cc7ee24192c203c83ed"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def features(text):
    raw = text.encode("ascii")
    require(raw and len(raw) <= 8192 and b"\0" not in raw, "outside source profile")
    tokens = [token.lower() for token in re.findall(rb"[a-zA-Z_][a-zA-Z_0-9]*", raw)]
    retained = [token for token in tokens
                if not token.startswith(b"trnm") and token not in (b"m00", b"m04", b"m10")][:1024]
    counts = Counter()
    for token in retained:
        digest = hashlib.sha256(token).digest()
        counts[int.from_bytes(digest[:2], "little") % 256] += 1 if digest[2] & 1 else -1
    return [max(-8, min(8, counts[i])) for i in range(256)] + [8]


def collision(kind, first, second):
    require(first != second, "identical authored input")
    a, b = features(first), features(second)
    require(a == b, "not an exact feature collision")
    packed = struct.pack("<257h", *a)
    return {"kind": kind, "inputs": [first, second],
            "input_sha256": [hashlib.sha256(text.encode("ascii")).hexdigest()
                             for text in (first, second)],
            "feature_le_i16_sha256": hashlib.sha256(packed).hexdigest(),
            "nonzero_features": [[i, value] for i, value in enumerate(a) if value],
            "equal_all_257_coordinates": True}


def main():
    wall_start, cpu_start = time.perf_counter(), time.process_time()
    raw = PROFILE_SOURCE.read_bytes()
    blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    require(blob == EXPECTED_BLOB, "audited source identity changed")
    cases = [collision("ordered_action_alias", "open close", "close open"),
             collision("count_clipping_alias", " ".join(["open"] * 8),
                       " ".join(["open"] * 9))]
    seen = {}
    for i in range(513):
        token = "token" + str(i)
        digest = hashlib.sha256(token.encode()).digest()
        key = (int.from_bytes(digest[:2], "little") % 256, digest[2] & 1)
        if key in seen:
            cases.append(collision("same_signed_hash_bucket", seen[key], token))
            break
        seen[key] = token
    require(len(cases) == 3, "513 tokens must collide in 512 signed buckets")

    # This enumerates score-level transitions, not reachable tensor updates or
    # an actual chain. Strict integer improvement on fixed n rows has at most
    # n - max(initial_parent, fixed_controls) successful sequential promotions.
    bounds = []
    for count in range(1, 33):
        for strongest in range(count + 1):
            longest = 0
            for correct in range(strongest + 1, count + 1):
                score = (correct - (strongest + longest)) * 1_000_000 // count
                require(score > 0, "one correct row must yield positive score in this profile")
                longest += 1
            require(longest == count - strongest, "potential bound differs")
            bounds.append((count, strongest, longest))
    result = {"schema": "chain-feature-and-fixed-score-counterexamples-v1",
              "fixed_main": "59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88",
              "feature_source_git_blob": blob,
              "feature_source_sha256": hashlib.sha256(raw).hexdigest(),
              "cases": cases, "score_bound_combinations": len(bounds),
              "fixed_rows_25_control_19_max_strict_promotions": 6,
              "hypothetical_balanced_opposite_first_action_labels_max_accuracy": "1/2",
              "scope": "same feature vector is the only observation; same starting state; no raw-input side channel",
              "native_executed": False, "model_training_executed": False,
              "original_rust_test_pass_claim": False, "measured_model_utility_claim": False,
              "wall_seconds": time.perf_counter() - wall_start,
              "cpu_seconds": time.process_time() - cpu_start}
    destination = ROOT / "REPRESENTATION_COUNTEREXAMPLES.json"
    with destination.open("x", encoding="utf-8") as output:
        output.write(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"cases": len(cases), "score_bound_combinations": len(bounds),
                      "wall_seconds": result["wall_seconds"],
                      "cpu_seconds": result["cpu_seconds"], "native_executed": False}))


if __name__ == "__main__":
    main()
