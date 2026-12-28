"""Freeze exact unsigned HIA risk-weighted row inputs; no model training."""
import csv
import hashlib
import json
from fractions import Fraction
from pathlib import Path
import random

ROOT = Path(__file__).resolve().parent
NAME = "ndu_risk_weighted_row_q24_q16"
M = 2**32 - 1
K = 2**24
SENTINEL = 2**64 - 1


def reference(args):
    m0, m1, k0, k1 = args
    if k0 > K or k1 > K:
        return SENTINEL
    exact = (Fraction(m0, 2**24) * Fraction(k0, 2**16)
             + Fraction(m1, 2**24) * Fraction(k1, 2**16))
    scaled = exact * 2**40
    assert scaled.denominator == 1
    return scaled.numerator


def main():
    cases = []
    seen = set()
    def add(args, kind):
        args = tuple(args)
        if args in seen:
            return
        seen.add(args)
        cases.append((args, kind, reference(args)))

    # Complete boundary combinations for mass and admitted kernel coordinates.
    for m0 in (0, 1, M):
        for m1 in (0, 1, M):
            for k0 in (0, 1, K):
                for k1 in (0, 1, K):
                    add((m0, m1, k0, k1), "boundary")
    # Exact two-observation counterexample and identity/superunit kernels.
    half = 2**23
    for args in [(half, half, 2**15, 0), (half, half, 0, 2**13),
                 (half, half, 2**13, 0), (half, half, 0, 2**15),
                 (half, half, 2**16, 0), (half, half, 0, 2**16),
                 (half, half, 2**17, 2**16)]:
        add(args, "risk_filter_example")
    for bad in (K + 1, M):
        for mass in (0, 1, M):
            add((mass, mass, bad, 0), "kernel_rejection")
            add((mass, mass, 0, bad), "kernel_rejection")
            add((mass, mass, bad, bad), "kernel_rejection")
    rng = random.Random(20261227)
    for _ in range(64):
        add((rng.randrange(2**32), rng.randrange(2**32),
             rng.randrange(K + 1), rng.randrange(K + 1)), "frozen_random")

    workload = {
        "schema": "hepta.hia.agent.workload.v1",
        "cases": [{"function": NAME, "arguments": list(args),
                   "expected": {"status": "returned", "values": [value]}}
                  for args, _, value in cases],
        "warmup_iterations": 0,
        "repetitions": 1,
    }
    objective = {
        "schema": "hepta.hia.agent.objective.v1",
        "metric": "artifact_bytes",
        "required_claims": ["core_admission", "encoding_check"],
        "allow_unchanged": True, "min_improvement_ratio": 0.0,
    }
    cost = {
        "schema": "hepta.hia.agent.cost-policy.v1",
        "expected_invocations": "0", "external_costs_complete": False,
        "external_costs": {"model_tokens": None, "model_wall_ns": None,
                           "discovery_wall_ns": None},
    }
    for name, value in [("workload.json", workload), ("objective.json", objective),
                        ("cost_policy.json", cost)]:
        (ROOT / name).write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")
    with (ROOT / "oracle_cases.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(["case", "kind", "m0", "m1", "k0", "k1", "expected_u64"])
        for index, (args, kind, result) in enumerate(cases):
            writer.writerow([index, kind, *args, result])
    names = ["risk_weighted_row.hia", "workload.json", "objective.json",
             "cost_policy.json", "oracle_cases.csv", "build_inputs.py"]
    pins = {name: {"bytes": len((ROOT / name).read_bytes()),
                   "sha256": hashlib.sha256((ROOT / name).read_bytes()).hexdigest()}
            for name in names}
    manifest = {
        "schema": "hepta.ndu.hia-risk-row-frozen-inputs.v1",
        "function": NAME, "cases": len(cases),
        "reference": "independent Python Fraction with declared real scales",
        "mass_scale": 2**24, "kernel_scale": 2**16, "numerator_scale": 2**40,
        "max_valid_numerator": 2 * M * K, "rejection_sentinel": SENTINEL,
        "categories": {kind: sum(row[1] == kind for row in cases)
                       for kind in sorted({row[1] for row in cases})},
        "files": pins,
    }
    (ROOT / "INPUT_MANIFEST.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"cases": len(cases), "categories": manifest["categories"],
                      "manifest": str(ROOT / "INPUT_MANIFEST.json")}, sort_keys=True))


if __name__ == "__main__":
    main()
