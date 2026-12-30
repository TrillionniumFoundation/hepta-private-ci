"""Deterministic finite oracle panel and a bounded HIA workload."""
from __future__ import annotations
import argparse
from collections import Counter
import hashlib
import itertools
import json
from pathlib import Path
import random
import struct
import sys
from gate import U64_MAX, M_CAP, gate_u64, oracle, split_norm

M_VALUES = (1, 2, 3, 15, 16, 255, 256, 65535, 65536, 2**20,
            2**27, M_CAP-2, M_CAP-1, M_CAP)
NORM_SHA = "131ac544156fa2b639e9d4117bc3a57409617582c2e7d99af4e7b6e12c129f82"
HANDOFF_SHA = "5914f4f4d11c019ca14b2c063eed4b3274371bfd0e13b57e97f346ffe9a3dbac"
PROTOCOL_SHA = "1b3bc1346b9a7f94ef885edd3a527f8d0f824283fd0fd55f8918446ba04a5b60"

def digest(b):
    return hashlib.sha256(b).hexdigest()

def threshold(m, h):
    return (256*m*m-1)//(2*h)

def low_case(m, h, a, b):
    return (m, h, 0, a, 0, b)

def generated_cases():
    for m, h in itertools.product(M_VALUES, range(1, 129)):
        t = threshold(m, h)
        vals = sorted({0, 1, max(t-1, 0), t, min(t+1, U64_MAX),
                       2**63-1, 2**63, U64_MAX})
        for a, b in itertools.product(vals, repeat=2):
            yield "low_grid", low_case(m, h, a, b)
        for a, b in ((0, t), (t, 0), (t//2, t-t//2)):
            for da, db in itertools.product((-1, 0, 1), repeat=2):
                if 0 <= a+da <= U64_MAX and 0 <= b+db <= U64_MAX:
                    yield "threshold_split", low_case(m, h, a+da, b+db)
        for hi, lo in itertools.product((1, 2**63, U64_MAX), (0, U64_MAX)):
            yield "high_limb_left", (m, h, hi, lo, 0, 0)
            yield "high_limb_right", (m, h, 0, 0, hi, lo)
            yield "high_limb_both", (m, h, hi, lo, hi, lo)
    for m, h in itertools.product((0, M_CAP+1, 2**63, U64_MAX),
                                  (0, 1, 128, 129, 2**63, U64_MAX)):
        yield "bad_domain", (m, h, 0, 0, 0, 0)
    for m, h in itertools.product((1, M_CAP),
                                  (0, 129, 2**63, U64_MAX)):
        yield "bad_domain", (m, h, 0, 0, 0, 0)
    rng = random.Random(17019)
    for _ in range(10000):
        yield "random_full", tuple(rng.getrandbits(64) for _ in range(6))
    for _ in range(10000):
        m = rng.randrange(1, M_CAP+1)
        h = rng.randrange(1, 129)
        t = threshold(m, h)
        a = rng.randrange(t+1)
        b = max(0, min(U64_MAX, t-a+rng.choice((-2, -1, 0, 1, 2))))
        yield "random_near", low_case(m, h, a, b)

def native_cases():
    # Priority cases are all members of the declared grid/split/high/domain
    # generators. The tail comes from that generator's seeded groups.
    chosen = []
    seen = set()
    def add(label, args):
        if args not in seen and len(chosen) < 128:
            seen.add(args)
            chosen.append((label, args))
    for m, h in itertools.product((1, M_CAP-1, M_CAP), (1, 128)):
        t = threshold(m, h)
        for a, b in ((0, 0), (0, t), (0, t+1), (t, 0), (t+1, 0),
                     (t//2, t-t//2), (t//2, t-t//2+1)):
            add("native_threshold", low_case(m, h, a, b))
    for m, h in itertools.product((1, M_CAP), (1, 128)):
        for hi in (1, U64_MAX):
            add("native_high_left", (m, h, hi, U64_MAX, 0, 0))
            add("native_high_right", (m, h, 0, 0, hi, U64_MAX))
    for label, args in generated_cases():
        if label == "bad_domain":
            add(label, args)
    for label, args in generated_cases():
        if label.startswith("random_"):
            add(label, args)
            if len(chosen) == 128:
                break
    if len(chosen) != 128:
        raise RuntimeError("native case selection did not fill exactly 128")
    return chosen

def workload():
    selected = native_cases()
    return {
        "schema": "hepta.hia.agent.workload.v1",
        "cases": [{"function": "two_norm_gate", "arguments": list(args),
                   "expected": {"status": "returned", "values": [oracle(*args)]}}
                  for _, args in selected],
        "repetitions": 1, "warmup_iterations": 0,
    }

def read_checked(path, expected):
    data = path.read_bytes()
    if digest(data) != expected:
        raise ValueError("input SHA mismatch: " + str(path))
    return json.loads(data)

def fixed_panel(norm_path, handoff_path):
    norm = read_checked(norm_path, NORM_SHA)
    handoff = read_checked(handoff_path, HANDOFF_SHA)
    norms = [int(v) for v in norm["norms_decimal"]]
    binding = norm["snapshot_binding"]
    if binding["ridge"] != 16 or binding["denominator"] != 2**24:
        raise ValueError("wrong fixed numeric profile")
    if binding["source_handoff_sha256"] != HANDOFF_SHA:
        raise ValueError("snapshot/handoff mismatch")
    if len(norms) != 27 or len(norm["queries"]) != 256:
        raise ValueError("wrong fixed panel shape")
    counts = Counter()
    pairs_hash = hashlib.sha256()
    for i, query in enumerate(norm["queries"]):
        if query["index"] != i:
            raise ValueError("query order mismatch")
        x = handoff["queries_binary"][i] + [1]
        if any(v not in (0, 1) for v in x):
            raise ValueError("fixed query is not binary")
        xbytes = b"".join(struct.pack("<q", v) for v in x)
        if digest(xbytes) != query["input_i64le_sha256"]:
            raise ValueError("query bytes mismatch")
        h = sum(v*v for v in x)
        if h != query["squared_query_norm"]:
            raise ValueError("query norm mismatch")
        logits = handoff["expected_logits_q24"][i]
        if any(abs(v) > 8*2**24 for v in logits):
            raise ValueError("native logit outside profile")
        a = query["proposed"]
        if a != handoff["expected_first_argmax"][i]:
            raise ValueError("candidate action mismatch")
        blocked = []
        for b in range(27):
            if b == a:
                continue
            m = logits[a] - logits[b]
            counts["pairs"] += 1
            if m < 0:
                counts["negative_gap"] += 1
                got = False
            else:
                args = (m, h, *split_norm(norms[a]), *split_norm(norms[b]))
                got = gate_u64(*args)
                if got != oracle(*args):
                    raise RuntimeError("fixed pair oracle mismatch")
                pairs_hash.update(json.dumps([i, a, b, *args, got],
                                             separators=(",", ":")).encode()+b"\n")
                if m == 0:
                    counts["zero_gap"] += 1
                if not (1 <= m <= M_CAP and 1 <= h <= 128):
                    counts["outside_strict_kernel_domain"] += 1
            # The previous fixed result has zero tie/zero-input overrides.
            # If future inputs have them, do not claim drop-in equality.
            expected_strict = m > 0 and 2*h*(norms[a]+norms[b]) < 256*m*m
            if got != expected_strict:
                raise RuntimeError("fixed strict pair disagreement")
            if not got:
                blocked.append(b)
            counts["accepted_pairs" if got else "refused_pairs"] += 1
        if blocked != query["blockers"]["two_norm"]:
            raise RuntimeError("fixed original two-norm blockers differ")
        if (not blocked) != query["accepted"]["two_norm"]:
            raise RuntimeError("fixed original query decision differs")
        counts["accepted_queries" if not blocked else "refused_queries"] += 1
    return {"counts": dict(counts), "pair_records_sha256": pairs_hash.hexdigest(),
            "snapshot_sha256": norm["snapshot_sha256"], "snapshot_binding": binding,
            "norm_results_sha256": NORM_SHA, "handoff_sha256": HANDOFF_SHA}

def locate(root, candidates):
    for rel in candidates:
        p = root.parent / rel
        if p.exists():
            return p
    raise FileNotFoundError(str(candidates))

def run(root, output, norm_path=None, handoff_path=None):
    if digest((root/"PROTOCOL.md").read_bytes()) != PROTOCOL_SHA:
        raise ValueError("protocol changed")
    frozen = json.loads((root/"FROZEN_IMPLEMENTATION.json").read_text())
    for name, sha in frozen["sources"].items():
        if digest((root/name).read_bytes()) != sha:
            raise ValueError("frozen source changed: "+name)
    counts = Counter()
    accepted = Counter()
    case_hash = hashlib.sha256()
    for label, args in generated_cases():
        expected = oracle(*args)
        observed = gate_u64(*args)
        if observed != expected:
            raise RuntimeError("oracle disagreement: "+repr((label, args)))
        counts[label] += 1
        accepted[label] += int(observed)
        case_hash.update(json.dumps([label, *args, observed],
                                    separators=(",", ":")).encode()+b"\n")
    selected = native_cases()
    native_count = 0
    for _, args in selected:
        if gate_u64(*args) != oracle(*args):
            raise RuntimeError("native selection mismatch")
        native_count += 1
    invalid_count = 0
    for position in range(6):
        for bad in (-1, 2**64, 0.0, True, "0"):
            args = [1, 1, 0, 0, 0, 0]
            args[position] = bad
            try:
                gate_u64(*args)
            except ValueError:
                invalid_count += 1
            else:
                raise RuntimeError("non-u64 Python input admitted")
    norm_path = norm_path or locate(root, ("r17_norm_bridge/results/results.json",
                                          "norm_bridge/results/results.json"))
    handoff_path = handoff_path or locate(root, ("r17_fast/native_handoff.json",
                                                 "fast/native_handoff.json",
                                                 "native/native_handoff.json"))
    fixed = fixed_panel(norm_path, handoff_path)
    result = {"schema": "hepta.r17.hia-u64-gate.oracle.v1",
              "protocol_sha256": PROTOCOL_SHA,
              "sources": frozen["sources"], "python": sys.version,
              "case_counts": dict(counts), "accepted_by_group": dict(accepted),
              "total_generated_cases": sum(counts.values()),
              "generated_disagreements": 0, "generated_cases_sha256": case_hash.hexdigest(),
              "native_workload_cases": native_count,
              "python_non_u64_rejections": invalid_count,
              "fixed_panel": fixed,
              "finite_tests_are_universal_proof": False,
              "native_execution_performed_by_this_script": False}
    output.mkdir(parents=True, exist_ok=True)
    result_bytes = (json.dumps(result, indent=2, sort_keys=True)+"\n").encode()
    (output/"oracle_results.json").write_bytes(result_bytes)
    wb = (json.dumps(workload(), sort_keys=True, separators=(",", ":"))+"\n").encode()
    # Python integer JSON serialization; the transport must preserve this text,
    # never parse it through an IEEE-754 JS Number.
    if any(type(v) is not int for c in json.loads(wb)["cases"] for v in c["arguments"]):
        raise RuntimeError("workload integer serialization changed")
    (output/"workload.json").write_bytes(wb)
    (output/"native_case_labels.json").write_text(
        json.dumps([label for label, _ in selected], indent=2)+"\n")
    print(json.dumps({"total": result["total_generated_cases"],
                      "accepted": sum(accepted.values()),
                      "fixed": fixed["counts"],
                      "oracle_sha256": digest(result_bytes),
                      "workload_sha256": digest(wb), "workload_bytes": len(wb)},
                     sort_keys=True))

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    parser.add_argument("--norm-results", type=Path)
    parser.add_argument("--handoff", type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    run(root, args.output or root/"results", args.norm_results, args.handoff)

