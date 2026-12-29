#!/usr/bin/env python3
"""Exact finite-model credit checks; no sampling, training, or Hepta execution."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import itertools
import json
from fractions import Fraction
from pathlib import Path


F = Fraction
ATOMS = tuple(itertools.product((0, 1), repeat=2))
MAX_BLOB_BYTES = 512_000


class CheckFailure(ValueError):
    """A frozen mathematical specification or exact identity did not hold."""


class MissingSupport(ValueError):
    """A target-positive event has no behavior-policy support."""


def require(condition: bool, label: str) -> None:
    if not condition:
        raise CheckFailure(label)


def equal(left, right, label: str) -> None:
    require(left == right, f"{label}: {left!s} != {right!s}")


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def joint(p: F, q: F) -> dict[tuple[int, int], F]:
    return {
        (a, b): (p if a else 1 - p) * (q if b else 1 - q)
        for a, b in ATOMS
    }


def expectation(probability, value) -> F:
    return sum((probability[x] * value[x] for x in probability), F(0))


def variance(probability, value) -> F:
    mean = expectation(probability, value)
    return expectation(probability, {x: (value[x] - mean) ** 2 for x in value})


def validate_inputs(spec: dict) -> tuple[dict, dict]:
    equal(spec["schema"], "hepta.research.credit-identifiability-inputs.v1", "schema")
    pg, qg = spec["probability_grids"]["p"], spec["probability_grids"]["q"]
    equal(len(pg), 5, "p grid size")
    equal(len(qg), 5, "q grid size")
    require(all(0 < F(x) < 1 for x in pg + qg), "finite nondegenerate logits")
    equal(len(set(pg)), 5, "distinct p grid")
    equal(len(set(qg)), 5, "distinct q grid")
    rewards = {x["id"]: x for x in spec["reward_tables"]}
    costs = {x["id"]: x for x in spec["cost_pairs"]}
    equal(len(rewards), 8, "reward table count")
    equal(len(costs), 3, "cost pair count")
    equal(len(spec["baseline_offsets"]), 4, "baseline offset count")
    for reward in rewards.values():
        equal(set(reward["r_ab"]), {"00", "01", "10", "11"}, "reward cells")
        for value in reward["r_ab"].values():
            F(value)
    require(
        all(F(c["c1"]) >= 0 and F(c["c2"]) >= 0 for c in costs.values()),
        "nonnegative declared action costs",
    )
    expected = [
        {
            "id": f"case_{i:04d}",
            "p": p,
            "q": q,
            "reward_id": reward["id"],
            "cost_id": cost["id"],
        }
        for i, (p, q, reward, cost) in enumerate(
            itertools.product(pg, qg, spec["reward_tables"], spec["cost_pairs"])
        )
    ]
    equal(spec["cases"], expected, "complete ordered Cartesian input freeze")
    equal(len(expected), 600, "case count")
    return rewards, costs


def check_case(case: dict, reward_spec: dict, cost_spec: dict, offsets: list[str]):
    label = case["id"]
    p, q = F(case["p"]), F(case["q"])
    probability = joint(p, q)
    equal(sum(probability.values()), 1, label + " normalized mass")
    r = {(a, b): F(reward_spec["r_ab"][f"{a}{b}"]) for a, b in ATOMS}
    c1, c2 = F(cost_spec["c1"]), F(cost_spec["c2"])
    net = {(a, b): r[a, b] - c1 * a - c2 * b for a, b in ATOMS}
    analytic = (
        p * (1 - p) * ((1 - q) * (r[1, 0] - r[0, 0]) + q * (r[1, 1] - r[0, 1]) - c1),
        q * (1 - q) * ((1 - p) * (r[0, 1] - r[0, 0]) + p * (r[1, 1] - r[1, 0]) - c2),
    )
    cells = []
    for index, target in enumerate(analytic):
        score = {x: F(x[index]) - (p if index == 0 else q) for x in ATOMS}
        equal(expectation(probability, score), 0, f"{label} cell {index + 1} score mean")
        enumerated = expectation(probability, {x: net[x] * score[x] for x in ATOMS})
        equal(enumerated, target, f"{label} cell {index + 1} gradient")
        score_second = expectation(probability, {x: score[x] ** 2 for x in ATOMS})
        require(score_second > 0, label + " positive score second moment")
        bstar = expectation(probability, {x: net[x] * score[x] ** 2 for x in ATOMS}) / score_second
        optimal_values = {x: (net[x] - bstar) * score[x] for x in ATOMS}
        optimal_variance = variance(probability, optimal_values)
        equal(expectation(probability, optimal_values), target, label + " optimal baseline mean")
        baseline_rows = []
        for raw_offset in offsets:
            offset = F(raw_offset)
            baseline = bstar + offset
            values = {x: (net[x] - baseline) * score[x] for x in ATOMS}
            mean = expectation(probability, values)
            actual_variance = variance(probability, values)
            excess = actual_variance - optimal_variance
            predicted = score_second * (baseline - bstar) ** 2
            equal(mean, target, f"{label} cell {index + 1} baseline {raw_offset} mean")
            equal(excess, predicted, f"{label} cell {index + 1} baseline {raw_offset} variance")
            require(excess >= 0, label + " baseline variance minimum")
            baseline_rows.append(
                {
                    "offset": str(offset),
                    "baseline": str(baseline),
                    "gradient_mean": str(mean),
                    "variance": str(actual_variance),
                    "variance_excess": str(excess),
                    "predicted_excess": str(predicted),
                }
            )
        cells.append(
            {
                "cell": index + 1,
                "analytic_gradient": str(target),
                "enumerated_gradient": str(enumerated),
                "score_mean": "0",
                "score_second_moment": str(score_second),
                "optimal_baseline": str(bstar),
                "optimal_variance": str(optimal_variance),
                "baseline_checks": baseline_rows,
            }
        )
    return {"case_id": label, "expected_net_return": str(expectation(probability, net)), "cells": cells}


def structural_distribution(model: int, latent_p: F, interventions=None):
    interventions = interventions or {}
    result = {}
    for latent in (0, 1):
        mass = latent_p if latent else 1 - latent_p
        a, b = interventions.get("A", latent), interventions.get("B", latent)
        y = a if model == 1 else b
        state = (a, b, y)
        result[state] = result.get(state, F(0)) + mass
    return result


def distribution_rows(distribution):
    return [
        {"A": a, "B": b, "Y": y, "probability": str(mass)}
        for (a, b, y), mass in sorted(distribution.items())
    ]


def check_observational_counterexample(spec: dict) -> dict:
    p = F(spec["latent_probability"])
    equal(p, F(1, 2), "counterexample fair latent")
    equal(spec["observational_actions"], "A=B=latent", "counterexample actions")
    equal(spec["model_1"], "Y=A", "counterexample first mechanism")
    equal(spec["model_2"], "Y=B", "counterexample second mechanism")
    observed_1 = structural_distribution(1, p)
    observed_2 = structural_distribution(2, p)
    equal(observed_1, observed_2, "observational indistinguishability")
    equal(spec["intervention"], {"A": 1, "B": 0}, "declared intervention")
    do_1 = structural_distribution(1, p, spec["intervention"])
    do_2 = structural_distribution(2, p, spec["intervention"])
    y1 = sum((F(state[2]) * mass for state, mass in do_1.items()), F(0))
    y2 = sum((F(state[2]) * mass for state, mass in do_2.items()), F(0))
    equal(y1, 1, "first intervention outcome")
    equal(y2, 0, "second intervention outcome")
    return {
        "observational_distribution_model_1": distribution_rows(observed_1),
        "observational_distribution_model_2": distribution_rows(observed_2),
        "intervention": spec["intervention"],
        "interventional_expected_Y_model_1": str(y1),
        "interventional_expected_Y_model_2": str(y2),
        "conclusion": "Observationally identical logs do not identify this intervention; provenance alone does not add the missing causal assumption.",
    }


def importance_weights(target, behavior):
    result = {}
    for atom in ATOMS:
        if behavior[atom] == 0:
            if target[atom] > 0:
                raise MissingSupport(f"target-positive atom {atom}")
            result[atom] = F(0)
        else:
            result[atom] = target[atom] / behavior[atom]
    return result


def check_off_policy(spec: dict, rewards: dict, costs: dict) -> dict:
    pt, qt = F(spec["target_p"]), F(spec["target_q"])
    pb, qb = F(spec["behavior_p"]), F(spec["behavior_q"])
    equal((pt, qt, pb, qb), (F(3, 4), F(1, 2), F(1, 4), F(1, 2)), "off-policy parameters")
    target, behavior = joint(pt, qt), joint(pb, qb)
    reward_spec, cost_spec = rewards[spec["reward_id"]], costs[spec["cost_id"]]
    reward = {
        (a, b): F(reward_spec["r_ab"][f"{a}{b}"]) - F(cost_spec["c1"]) * a - F(cost_spec["c2"]) * b
        for a, b in ATOMS
    }
    equal(reward, {(a, b): F(a) for a, b in ATOMS}, "off-policy R=A")
    score = {(a, b): F(a) - pt for a, b in ATOMS}
    values = {x: reward[x] * score[x] for x in ATOMS}
    unweighted = expectation(behavior, values)
    true_gradient = pt * (1 - pt)
    weighted = importance_weights(target, behavior)
    importance = expectation(behavior, {x: weighted[x] * values[x] for x in ATOMS})
    equal(unweighted, F(1, 16), "unweighted behavior expectation")
    equal(true_gradient, F(3, 16), "target derivative")
    equal(expectation(target, values), true_gradient, "target score identity")
    equal(importance, true_gradient, "importance correction")
    cap = F(spec["importance_clip_cap"])
    clipped = expectation(behavior, {x: min(cap, weighted[x]) * values[x] for x in ATOMS})
    equal(cap, 1, "declared clipping cap")
    equal(clipped, F(1, 16), "clipped expectation")
    equal(clipped - true_gradient, F(-1, 8), "clipping bias")
    try:
        importance_weights(target, joint(F(spec["missing_support_behavior_p"]), qb))
    except MissingSupport:
        support_rejected = True
    else:
        support_rejected = False
    require(support_rejected, "missing support must be refused, not epsilon-filled")
    return {
        "target_p": str(pt),
        "target_q": str(qt),
        "behavior_p": str(pb),
        "behavior_q": str(qb),
        "unweighted_target_score_under_behavior": str(unweighted),
        "true_target_gradient": str(true_gradient),
        "importance_weighted_gradient": str(importance),
        "importance_weights": {f"{a}{b}": str(weighted[a, b]) for a, b in ATOMS},
        "clip_cap": str(cap),
        "clipped_gradient": str(clipped),
        "clipping_bias": str(clipped - true_gradient),
        "target_positive_behavior_zero_rejected": support_rejected,
    }


def verified_sources(freeze_path: Path, input_path: Path) -> tuple[dict, str]:
    raw = freeze_path.read_bytes()
    freeze = json.loads(raw)
    sources = {x["path"]: x for x in freeze["sources"]}
    equal(set(sources), {"INPUTS.json", "INPUT_FREEZE.json", "THEORY.md", "exact_check.py"}, "source inventory")
    for path, pin in sources.items():
        content = (freeze_path.parent / path).read_bytes()
        equal(len(content), pin["bytes"], path + " byte identity")
        equal(sha256(content), pin["sha256"], path + " source identity")
    equal(sha256(input_path.read_bytes()), sources["INPUTS.json"]["sha256"], "selected input identity")
    equal(sha256(Path(__file__).read_bytes()), sources["exact_check.py"]["sha256"], "executing checker identity")
    input_freeze = json.loads((freeze_path.parent / "INPUT_FREEZE.json").read_bytes())
    equal(input_freeze["input"]["sha256"], sources["INPUTS.json"]["sha256"], "prior input freeze")
    require(input_freeze["frozen_before_checker_execution"] is True, "pre-execution input record")
    return sources, sha256(raw)


def main() -> int:
    base = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, default=base / "INPUTS.json")
    parser.add_argument("--freeze", type=Path, default=base / "SOURCE_FREEZE.json")
    parser.add_argument("--output-dir", type=Path, default=base)
    args = parser.parse_args()
    sources, freeze_digest = verified_sources(args.freeze, args.inputs)
    spec = json.loads(args.inputs.read_bytes())
    rewards, costs = validate_inputs(spec)
    observations = check_observational_counterexample(spec["special_checks"]["observational_counterexample"])
    off_policy = check_off_policy(spec["special_checks"]["off_policy"], rewards, costs)
    rows = [
        check_case(case, rewards[case["reward_id"]], costs[case["cost_id"]], spec["baseline_offsets"])
        for case in spec["cases"]
    ]
    counts = {
        "cases": len(rows),
        "gradient_identities": sum(len(row["cells"]) for row in rows),
        "variance_identities": sum(len(cell["baseline_checks"]) for row in rows for cell in row["cells"]),
        "baseline_mean_identities": sum(len(cell["baseline_checks"]) for row in rows for cell in row["cells"]),
    }
    equal(counts, spec["expected_counts"], "complete declared coverage")
    raw = b"".join((json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n").encode() for row in rows)
    buffer = io.BytesIO()
    with gzip.GzipFile(filename="", mode="wb", fileobj=buffer, mtime=0, compresslevel=9) as stream:
        stream.write(raw)
    compressed = buffer.getvalue()
    result = {
        "schema": "hepta.research.credit-identifiability-exact-result.v1",
        "status": "passed",
        "arithmetic": "stdlib fractions.Fraction, exact finite sums, no floating-point tolerance",
        "checks": counts,
        "observational_counterexample": observations,
        "off_policy_counterexample": off_policy,
        "sources": sources,
        "source_freeze_sha256": freeze_digest,
        "detailed_rows": {
            "path": "EXACT_CHECKS.jsonl.gz",
            "rows": len(rows),
            "compressed_bytes": len(compressed),
            "compressed_sha256": sha256(compressed),
            "uncompressed_bytes": len(raw),
            "uncompressed_sha256": sha256(raw),
        },
        "execution_scope": {
            "finite_model_specification_only": True,
            "sampling_calls": 0,
            "model_forward_calls": 0,
            "training_steps": 0,
            "hepta_runtime_calls": 0,
            "signatures_created": 0,
            "current_hepta_credit_unbiasedness_certified": False,
            "rsi_evidence": False,
        },
    }
    encoded = (json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()
    require(len(compressed) <= MAX_BLOB_BYTES and len(encoded) <= MAX_BLOB_BYTES, "output blob limit")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for name in ("RESULT.json", "EXACT_CHECKS.jsonl.gz"):
        require(not (args.output_dir / name).exists(), "refuse overwrite of " + name)
    with (args.output_dir / "EXACT_CHECKS.jsonl.gz").open("xb") as stream:
        stream.write(compressed)
    with (args.output_dir / "RESULT.json").open("xb") as stream:
        stream.write(encoded)
    print(json.dumps({"status": "passed", "checks": counts, "result_sha256": sha256(encoded)}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
