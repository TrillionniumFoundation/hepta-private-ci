"""Independent, exact-rational counterexamples for the published PFT solver."""
import argparse
from decimal import Decimal, localcontext
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import platform
import sys

import numpy as np


def rational(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator)}


def exact_norm_squared(shard, weights):
    delta = [F(float(weights[i, 0])) - F(float(shard.prior[i, 0]))
             for i in range(len(shard.coordinates))]
    return sum(delta[i] * F(float(shard.metric[i, j])) * delta[j]
               for i in range(len(delta)) for j in range(len(delta)))


def decimal_sqrt(value):
    with localcontext() as context:
        context.prec = 60
        return str((Decimal(value.numerator) / Decimal(value.denominator)).sqrt())


def trust_case(ge, name, prior, boundary, metric, target, radius, contract):
    shard = ge.Shard("single", tuple(range(len(prior))), prior, boundary, metric, contract)
    weights, response = ge.solve([shard], target, trust_radius=radius)
    result = {"case": name, "input": {"shard": shard.payload(), "target": target,
              "trust_radius": radius}, "solver_report": response,
              "returned_weights": None if weights is None else weights.tolist(),
              "finding_present": False}
    if weights is not None:
        norm_squared = exact_norm_squared(shard, weights)
        radius_squared = F(radius) ** 2
        result.update(actual_materialized_norm_squared_exact=rational(norm_squared),
                      radius_squared_exact=rational(radius_squared),
                      actual_materialized_norm_decimal=decimal_sqrt(norm_squared),
                      norm_to_radius_squared_ratio=float(norm_squared / radius_squared),
                      finding_present=bool(response["accepted"] and norm_squared > radius_squared))
    return result


def review(repo, output):
    output.mkdir(parents=True, exist_ok=False)
    sys.path.insert(0, str(repo.resolve()))
    from tools.hcsn.direct_programmed_stem_20261227.r2.parameter_field import graph_edit as ge

    source = Path(ge.__file__)
    source_hash = hashlib.sha256(source.read_bytes()).hexdigest()
    contract = ge.identity({"coordinates": "dimensionless declared test coefficients", "version": 1})
    underflow = trust_case(
        ge, "quadratic_norm_underflow", [[0.0]], [[1.0]], [[1e-300]],
        [[1e-20]], 1e-180, contract)
    materialization = trust_case(
        ge, "trust_radius_checked_before_weight_materialization",
        [[float.fromhex("0x1.7d783ffffffffp+26")], [0.0]], [[1.0, 1.0]],
        [[1.0, 0.0], [0.0, 1.0]], [[1e8]], 1.2e-8, contract)

    scaled_shard = ge.Shard("single", (0,), [[0.0]], [[1e-8]], [[1.0]], contract)
    scaled, scaled_report = ge.solve([scaled_shard], [[1e-8]], trust_radius=2.0)
    normalized_shard = ge.Shard("single", (0,), [[0.0]], [[1.0]], [[1.0]], contract)
    normalized, normalized_report = ge.solve([normalized_shard], [[1.0]], trust_radius=2.0)
    exact_candidate = F(1)
    exact_endpoint_error = F(float(scaled_shard.boundary[0, 0])) * exact_candidate - F(1e-8)
    scaling = {
        "case": "absolute_rank_floor_rejects_well_conditioned_feasible_constraint",
        "input": {"shard": scaled_shard.payload(), "target": [[1e-8]], "trust_radius": 2.0},
        "solver_report": scaled_report,
        "returned_weights": None if scaled is None else scaled.tolist(),
        "exact_feasible_candidate": [[1.0]],
        "exact_candidate_endpoint_error": rational(exact_endpoint_error),
        "exact_candidate_metric_norm_squared": rational(F(1)),
        "metric_condition_number": 1.0,
        "scalar_schur_condition_number": 1.0,
        "equivalent_rescaled_response": normalized_report,
        "equivalent_rescaled_weights": None if normalized is None else normalized.tolist(),
        "finding_present": bool(
            scaled is None and not scaled_report["accepted"]
            and scaled_report["reason"] == "incompatible_boundary_constraints"
            and exact_endpoint_error == 0 and normalized_report["accepted"]),
    }
    if hashlib.sha256(source.read_bytes()).hexdigest() != source_hash:
        raise RuntimeError("Reviewed source changed during execution")
    cases = [underflow, materialization, scaling]
    report = {
        "schema": "hepta.hcsn.parameter-field.independent-review.v1",
        "review_completed": True, "finding_count": sum(x["finding_present"] for x in cases),
        "python": platform.python_version(), "numpy": np.__version__,
        "reviewed_source_sha256": source_hash,
        "review_script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "cases": cases,
        "method": "Compare actual returned weights against exact Fraction quadratic norms and an explicit exact feasible scalar solution; no Schur or KKT implementation is reused for the oracle.",
        "scope": "Diagnostic input cases, not authored model weights; no published source or provider database was changed. Local CPU execution only.",
    }
    (output / "REVIEW.json").write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
    print(json.dumps({key: report[key] for key in (
        "review_completed", "finding_count", "reviewed_source_sha256", "review_script_sha256")}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    review(args.repo, args.output)
