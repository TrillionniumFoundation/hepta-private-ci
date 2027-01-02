"""Build reviewable Core/workload inputs; execution and independent proof are external."""
import argparse
import hashlib
import json
from math import isqrt
from pathlib import Path
import random

from .native_q15_bucket import (FUNCTION, MAX_BITS, MAX_K, MAX_N, MAX_T, PARAMETERS,
                         SCALE, WORD_MAX, bucket_bits, core_program, reference)


def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode()


def workload():
    rows, seen = [], set()

    def add(row):
        if tuple(row) not in seen:
            seen.add(tuple(row))
            rows.append(row)

    def threshold(k, n):
        rhs = 3 * k * n * SCALE * SCALE
        gap = isqrt((rhs + 1) // 2)
        return gap + (2 * gap * gap < rhs)

    # Reachable Q values on both sides of every internal bucket boundary.
    seeds = ((1, 1), (3, 1), (1, 7), (13, 18), (40, 2),
             (3916, 14), (2675, 30), (MAX_T, MAX_K))
    for t, comparisons in seeds:
        k = bucket_bits(20 * t * (t + 1) * comparisons)
        for n in (1, 6 * k, MAX_N):
            for delta in (0, SCALE, 2 * SCALE):
                boundary = n * delta + threshold(k, n)
                totals = {0, n * delta, 2 * n * SCALE,
                          boundary - 1, boundary, boundary + 1}
                for total in sorted(totals):
                    if 0 <= total <= 2 * n * SCALE:
                        add([t, comparisons, n, total, delta])
    base = [1, 1, 48, 24 * SCALE, 0]
    limits = (MAX_T, MAX_K, MAX_N, 96 * SCALE, 2 * SCALE)
    for column, limit in enumerate(limits):
        for value in (0, 1, limit, limit + 1, 1 << 63, WORD_MAX):
            row = base.copy()
            row[column] = value
            add(row)
    add([WORD_MAX] * 5)
    add([1, 1, 4, 6 * SCALE, 0])
    rng = random.Random(2027010203)
    while len(rows) < 512:
        t, comparisons, n = rng.randint(1, MAX_T), rng.randint(1, MAX_K), rng.randint(1, MAX_N)
        k = bucket_bits(20 * t * (t + 1) * comparisons)
        delta = rng.randrange(2 * SCALE + 1)
        total = rng.randrange(2 * n * SCALE + 1)
        if len(rows) % 3 == 0:
            total = min(2 * n * SCALE, n * delta + threshold(k, n) + rng.choice((-1, 0, 1)))
        if len(rows) % 11 == 0:
            total = 2 * n * SCALE + 1
        add([t, comparisons, n, total, delta])
    assert len(rows) == 512
    return {"schema": "hepta.hia.agent.workload.v1", "warmup_iterations": 0,
            "repetitions": 1, "cases": [{"function": FUNCTION, "arguments": row,
                                        "expected": reference(row)} for row in rows]}


def build(output):
    output.mkdir(parents=True, exist_ok=False)
    program, cases = core_program(), workload()
    documents = {
        "rsi_acceptance_q15_bucket.core.json": program,
        "workload.json": cases,
        "objective.json": {
            "schema": "hepta.hia.agent.objective.v1",
            "allow_unchanged": True, "metric": "artifact_bytes", "min_improvement_ratio": 0,
            "required_claims": ["core_admission", "behavior_equivalence",
                                "encoding_check", "lowering_refinement"]},
        "cost_policy.json": {
            "schema": "hepta.hia.agent.cost-policy.v1", "expected_invocations": "0",
            "external_costs_complete": False,
            "external_costs": {"discovery_wall_ns": None, "model_tokens": None,
                               "model_wall_ns": None}},
        "CONTRACT.json": {
            "schema": "hepta.rsi.acceptance-q15-bucket.v1", "function": FUNCTION,
            "parameters": list(PARAMETERS), "argument_type": "u64", "return_type": "u64",
            "alpha": "1/20", "scale": SCALE, "round_max": MAX_T,
            "comparisons_max": MAX_K, "sample_max": MAX_N, "log_bound_max": MAX_BITS,
            "sum_plus": "sum(floor(32768*lower_i))+n*32768",
            "delta_plus": "ceil(32768*minimum_gain)+32768",
            "bucket_rule": "Q<=2^8:8; Q<=2^16:16; Q<=2^32:32; otherwise43",
            "formula": "2*max(0,sum_plus-n*delta_plus)^2>=3*kbar*n*32768^2",
            "q_max": 20 * MAX_T * (MAX_T + 1) * MAX_K,
            "lhs_max": 2 * (2 * MAX_N * SCALE) ** 2,
            "rhs_max": 3 * MAX_BITS * MAX_N * SCALE * SCALE,
            "log_bound": "ln(q)<=kbar*ln(2)<=3*kbar/4; kbar>=ceil(log2(q))",
            "invalid_bounded_input": "trap",
            "outside_u64_abi": "reject before invocation",
            "sample_validation": "prepare validates every frozen interval and rejects duplicate labels",
            "trust_boundary": "five scalars do not authenticate frozen samples, independence or costs",
            "scope": "numerical condition only; no adoption, runtime integration, performance or RSI claim",
            "lowering_limit": "operator subset is compatible; independent native proof remains an external obligation"},
    }
    identities = {}
    for name, value in documents.items():
        data = encode(value)
        (output / name).write_bytes(data)
        identities[name] = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    source_names = ("native_q15_bucket.py", "test_native_q15_bucket.py", "build_native_q15_bucket.py",
                    "native_q15.py", "test_native_q15.py", "build_native_q15.py",
                    "reference.py", "RSI_ACCEPTANCE_SEQUENCE_THEORY_ZH.md")
    sources = {name: hashlib.sha256((Path(__file__).parent / name).read_bytes()).hexdigest()
               for name in source_names}
    ops = program["functions"][0]["blocks"][0]["ops"]
    manifest = {
        "schema": "hepta.rsi.acceptance-q15-bucket-inputs.v1", "files": identities,
        "source_sha256": sources, "baseline_commit": "7793fef9df928a396c66a1069e90c6e85d68b4f3",
        "reference_blob": "9fa3307b712d7ea02a2f211458d4f7f6e2aa712e",
        "theory_blob": "f0b9255d3d5181bedf03c487f25fcef76bf840a9",
        "operation_count": len(ops), "operators": sorted({o["op"] for o in ops}),
        "case_counts": {s: sum(c["expected"]["status"] == s for c in cases["cases"])
                        for s in ("returned", "trapped")},
        "accepted_cases": sum(c["expected"].get("values") == [1] for c in cases["cases"]),
        "native_admitted": False, "native_executed": False,
        "independent_lowering_proved": False, "authorizes_adoption": False}
    (output / "SOURCE_MANIFEST.json").write_bytes(encode(manifest))
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    print(json.dumps(build(parser.parse_args().output), indent=2))
