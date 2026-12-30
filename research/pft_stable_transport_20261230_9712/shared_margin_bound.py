"""Find finite linear-margin witnesses, then independently check a rational one."""

import argparse
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import platform
import time

import numpy as np
import scipy
from scipy.optimize import minimize


def sha(data):
    return hashlib.sha256(data).hexdigest()


def rational(value):
    return Fraction.from_float(float(value))


def fraction_record(value):
    return dict(numerator=str(value.numerator), denominator=str(value.denominator))


def witness_values(matrix, rhs, alpha):
    numerator = float(alpha @ rhs)
    vector = matrix.T @ alpha
    squared_denominator = float(vector @ vector)
    lower = (numerator / math.sqrt(squared_denominator)
             if numerator > 0 and squared_denominator > 0 else 0.0)
    return numerator, squared_denominator, lower


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--inputs", default="/tmp/hepta_pft_stable_9712/private_laya_inputs")
    parser.add_argument("--results", default="/tmp/hepta_pft_stable_9712/laya_qualification/LAYA_RESULTS.json")
    parser.add_argument("--private-output", default="/tmp/hepta_pft_stable_9712/shared_margin_bounds.private")
    args = parser.parse_args()
    started = time.perf_counter()
    here, inputs = Path(__file__).resolve().parent, Path(args.inputs)
    protocol_bytes = (here / "SHARED_MARGIN_BOUND_PROTOCOL.json").read_bytes()
    protocol = json.loads(protocol_bytes)
    binding_bytes = (inputs / "LAYA_SHARED_SCORER_BINDING.private.json").read_bytes()
    binding = json.loads(binding_bytes)
    npz_path = inputs / "LAYA_SHARED_SCORER_MINIMAL.private.npz"
    npz_bytes = npz_path.read_bytes()
    results_bytes = Path(args.results).read_bytes()
    historical = json.loads(results_bytes)
    if sha(npz_bytes) != protocol["required_input_sha256"] or sha(binding_bytes) != protocol["required_binding_sha256"]:
        raise ValueError("Input or binding identity does not match the fixed protocol")
    if historical["input_sha256"] != sha(npz_bytes) or historical["binding_sha256"] != sha(binding_bytes):
        raise ValueError("Budget and feature sources do not share the same binding")
    selected = [row for row in historical["records"]
                if row["id"] == protocol["budget_source_record"]]
    if len(selected) != 1:
        raise ValueError("Budget source record is missing or ambiguous")
    radius, limit = selected[0]["radius"], selected[0]["stored_budget_limit"]
    if not (0 < radius <= limit and math.isfinite(limit)):
        raise ValueError("Invalid declared finite radius")
    with np.load(npz_path, allow_pickle=False) as archive:
        features = [archive[group["prefix"] + "_child_h3"][0].copy()
                    for group in binding["groups"]]
        base = archive["base_scorer3_weight_f32"][0].copy()
        lora_a = archive["child_scorer3_A"].copy()
        lora_b = archive["child_scorer3_B"][0].copy()
    if base.dtype != np.float32 or lora_a.dtype != np.float32 or lora_b.dtype != np.float32:
        raise ValueError("Bound check expects the bound F32 parameter values")
    prior = base.astype(np.float64) + lora_b.astype(np.float64) @ lora_a.astype(np.float64)
    rows, order = [], []
    for g, group in enumerate(binding["groups"]):
        mapping = group["slot_to_semantic"]
        if sorted(mapping) != list(range(7)) or features[g].shape != (7, 768) or features[g].dtype != np.float32:
            raise ValueError("Invalid group or feature contract")
        target = mapping.index(group["target_semantic_class"])
        for competitor in range(7):
            if competitor != target:
                rows.append(features[g][target].astype(np.float64)
                            - features[g][competitor].astype(np.float64))
                order.append((g, target, competitor))
    matrix = np.stack(rows)
    row_norm = np.linalg.norm(matrix, axis=1)
    if np.any(row_norm <= 0) or not np.isfinite(row_norm).all():
        raise ValueError("This fixed QP protocol requires nonzero finite constraint rows")
    normalized = matrix / row_norm[:, None]
    gram = normalized @ normalized.T
    private_output = Path(args.private_output)
    private_output.mkdir(parents=True, exist_ok=True)
    records = []
    for label, margin in (("zero", 0.0), ("log54", math.log(54.0))):
        rhs = margin - matrix @ prior
        c = rhs / row_norm
        scale = max(1.0, float(np.max(np.abs(c))))
        scaled = c / scale
        initial = np.maximum(scaled, 0.0)
        solved = minimize(lambda z: 0.5 * float(z @ gram @ z) - float(scaled @ z),
                          initial, jac=lambda z: gram @ z - scaled, method="SLSQP",
                          bounds=[(0.0, None)] * len(rows),
                          options={"maxiter": 2000, "ftol": 1e-14, "disp": False})
        qp_alpha = np.maximum(np.asarray(solved.x, dtype=np.float64), 0.0) * scale / row_norm
        if not np.isfinite(qp_alpha).all():
            raise ValueError("The fixed QP returned a nonfinite witness")
        single_alpha = np.zeros(len(rows))
        single_index = int(np.argmax(np.maximum(rhs, 0.0) / row_norm))
        if rhs[single_index] > 0:
            single_alpha[single_index] = 1.0
        qp_values = witness_values(matrix, rhs, qp_alpha)
        single_values = witness_values(matrix, rhs, single_alpha)
        chosen = "qp" if qp_values[2] >= single_values[2] else "single_row"
        alpha = qp_alpha if chosen == "qp" else single_alpha
        numerator, denominator_squared, lower = witness_values(matrix, rhs, alpha)
        alpha_path = private_output / ("alpha_" + label + ".private.npy")
        np.save(alpha_path, alpha, allow_pickle=False)
        alpha_bytes = alpha_path.read_bytes()
        hex_bytes = json.dumps([float(x).hex() for x in alpha], separators=(",", ":")).encode()
        record = dict(margin_label=label, margin_float=margin,
            interpretation=("target may tie every competitor" if label == "zero"
                            else "declared uniform log(54) margin; not a general necessary condition for 90% confidence"),
            selected_witness=chosen, nonnegative_alpha=bool(np.all(alpha >= 0)),
            alpha_file_sha256=sha(alpha_bytes), alpha_values_hex_sha256=sha(hex_bytes),
            qp_success=bool(solved.success), qp_status=int(solved.status),
            qp_message=str(solved.message), qp_iterations=int(solved.nit),
            qp_lower_bound_float=qp_values[2], single_constraint_lower_bound_float=single_values[2],
            recomputed_lower_bound_float=lower, numerator_positive_numerically=numerator > 0,
            denominator_squared_positive_numerically=denominator_squared > 0,
            nominal_radius=radius, declared_radius_limit=limit,
            exceeds_declared_limit_numerically=bool(lower > limit),
            interval_rounding_verified=False, exact_inequality=None)
        if label == "zero":
            exact_alpha = [rational(x) for x in alpha]
            exact_prior = [rational(base[j]) + sum(
                (rational(lora_b[k]) * rational(lora_a[k, j]) for k in range(len(lora_b))),
                Fraction(0)) for j in range(len(base))]
            vector = [Fraction(0) for _ in range(len(base))]
            for coefficient, (g, target, competitor) in zip(exact_alpha, order):
                if coefficient:
                    for j in range(len(base)):
                        difference = rational(features[g][target, j]) - rational(features[g][competitor, j])
                        vector[j] += coefficient * difference
            exact_n = -sum((v * w for v, w in zip(vector, exact_prior)), Fraction(0))
            exact_d2 = sum((v * v for v in vector), Fraction(0))
            exact_limit = rational(limit)
            excess = exact_n * exact_n - exact_limit * exact_limit * exact_d2
            proved = all(x >= 0 for x in exact_alpha) and exact_n > 0 and excess > 0
            exact_receipt = dict(schema="hepta.shared-scorer-margin-rational.private.v1",
                input_sha256=sha(npz_bytes), binding_sha256=sha(binding_bytes),
                historical_results_sha256=sha(results_bytes), alpha_file_sha256=sha(alpha_bytes),
                constraint_order=order, metric="identity", margin=0,
                prior_definition="Exact dyadic base_F32 plus exact dyadic B_F32*A_F32",
                numerator=fraction_record(exact_n), denominator_squared=fraction_record(exact_d2),
                radius_limit=fraction_record(exact_limit), strict_squared_excess=fraction_record(excess),
                all_alpha_nonnegative=all(x >= 0 for x in exact_alpha),
                positive_numerator=exact_n > 0, positive_denominator_squared=exact_d2 > 0,
                exact_infeasible_at_declared_limit=proved)
            exact_path = private_output / "margin_zero_exact.private.json"
            exact_path.write_text(json.dumps(exact_receipt, indent=2, allow_nan=False) + "\n")
            record["exact_inequality"] = dict(
                checked_with="fractions.Fraction from actual F32 values and alpha float64 dyadics",
                private_receipt_sha256=sha(exact_path.read_bytes()),
                all_alpha_nonnegative=all(x >= 0 for x in exact_alpha),
                numerator_strictly_positive=exact_n > 0,
                denominator_squared_strictly_positive=exact_d2 > 0,
                numerator_squared_exceeds_radius_squared_times_denominator_squared=excess > 0,
                exact_infeasible_at_declared_limit=proved,
                radius_limit_float_hex=float(limit).hex(),
                scope="Ideal real shared scorer on captured features, identity metric, this exact declared radius including tolerance.")
        records.append(record)

    result = dict(schema="hepta.shared-scorer-margin-bound.v1",
        protocol_sha256=sha(protocol_bytes), source_sha256=sha(Path(__file__).read_bytes()),
        input_sha256=sha(npz_bytes), binding_sha256=sha(binding_bytes),
        historical_results_sha256=sha(results_bytes), budget_source_record=selected[0]["id"],
        constraints=len(rows), groups=len(features),
        unique_historical_samples=binding["unique_historical_samples"],
        features_per_candidate=len(base), metric="identity",
        prior_definition="Ideal real base_F32+B_F32*A_F32, no additional scale",
        constraint_order="binding group order; competitor slot increasing, excluding mapped semantic target",
        python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__,
        records=records, private_alpha_and_exact_values_published=False,
        input_files_unchanged=(sha(npz_path.read_bytes()) == sha(npz_bytes)
                               and sha((inputs / "LAYA_SHARED_SCORER_BINDING.private.json").read_bytes()) == sha(binding_bytes)),
        solver_or_protocol_modified=False, new_model_forward_performed=False,
        wall_seconds=time.perf_counter() - started,
        limits="Conditional finite captured-feature impossibility only; no native-rounded inference, changed encoder, unseen quality, or global training claim.")
    output = here / "shared_margin_bound_results.json"
    output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"records":records,"wall_seconds":result["wall_seconds"]}, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
