#!/usr/bin/env python3
"""Post-hoc exact parameter checks. Never import or execute the source model.

Read the completed archive and all five arms' before/after Float64 parameters.
Treat each finite Float64 as its exact dyadic rational. There is no tanh, exp,
softmax, recurrent step, model construction, forward, gradient or optimizer call.
The only new numerical operations are exact rational parameter arithmetic and
decimal formatting of its results. Original evidence files are read-only.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
from decimal import Decimal, localcontext
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path, PurePosixPath
import platform
import sys
import tarfile

import numpy as np


ARMS = (
    "active_zero",
    "active_effective",
    "active_public",
    "balanced_zero",
    "balanced_effective",
)
PARAMETERS = ("Wz", "Uz", "bz", "Wr", "Ur", "br", "Wn", "Un", "bn", "Wh", "bh", "Wy", "by")
ARCHIVE_SHA256 = "6a7d337e1e77c90fa9cb7f1b60f112dbc0e3ba354b87c463786b0ed7beef4799"
ARRAYS_SHA256 = "b48938621adb6de2e7bdd99f6409ca52bfca36c8a0e628011c434973054b5a96"
MODEL_SOURCE_SHA256 = "cc0ede61a20e7b37cfa45ce375068395670da2166c8a3aec7a3a9a27dbf993aa"
ZERO = Fraction(0)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def rational(value: float) -> Fraction:
    # Fraction(float) is exact; decimal spelling and Float64 subtraction are
    # deliberately not used to compute any mathematical coefficient or delta.
    number = float(value)
    if not math.isfinite(number):
        raise ValueError("Non-finite parameter")
    return Fraction.from_float(number)


def exact(value: Fraction) -> dict:
    with localcontext() as context:
        context.prec = 40
        approximation = str(Decimal(value.numerator) / Decimal(value.denominator))
    return {
        "numerator": str(value.numerator),
        "denominator": str(value.denominator),
        "decimal_display_only": approximation,
    }


def write_json(path: Path, value: object) -> dict:
    data = (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()
    path.write_bytes(data)
    return {"path": path.name, "bytes": len(data), "sha256": sha256(data)}


def verify_originals(evidence: Path, archive: Path) -> dict:
    archive_bytes = archive.read_bytes()
    if sha256(archive_bytes) != ARCHIVE_SHA256:
        raise ValueError("Original compressed archive SHA-256 mismatch")
    members = {}
    with tarfile.open(archive, mode="r:gz") as handle:
        for item in handle.getmembers():
            path = PurePosixPath(item.name)
            if path.is_absolute() or ".." in path.parts:
                raise ValueError("Unsafe original archive path")
            if item.isdir():
                continue
            if not item.isfile() or item.name in members:
                raise ValueError("Non-regular or duplicate original archive member")
            reader = handle.extractfile(item)
            if reader is None:
                raise ValueError("Unreadable archive member")
            members[item.name] = reader.read()
    manifest_bytes = (evidence / "ARCHIVE_MEMBERS.json").read_bytes()
    manifest = json.loads(manifest_bytes)
    prefix = evidence.name + "/"
    if members[prefix + "ARCHIVE_MEMBERS.json"] != manifest_bytes:
        raise ValueError("Archive-member manifest differs from original tar bytes")
    verified = []
    for item in manifest["files"]:
        path = item["path"]
        part = PurePosixPath(path)
        if part.is_absolute() or ".." in part.parts:
            raise ValueError("Unsafe manifest path")
        original = members[prefix + path]
        local = (evidence / path).read_bytes()
        if original != local or len(local) != item["bytes"] or sha256(local) != item["sha256"]:
            raise ValueError("Original/member/local mismatch: " + path)
        verified.append(item)
    expected = {prefix + item["path"] for item in manifest["files"]}
    expected.add(prefix + "ARCHIVE_MEMBERS.json")
    if set(members) != expected:
        raise ValueError("Original archive contains unaccounted file members")
    for relative, digest in (
        ("output/arrays.npz", ARRAYS_SHA256),
        ("vendor/scripts/hepta_pred1/models.py", MODEL_SOURCE_SHA256),
    ):
        if sha256((evidence / relative).read_bytes()) != digest:
            raise ValueError("Pinned analysis input mismatch: " + relative)
    return {
        "archive_path": str(archive),
        "archive_bytes": len(archive_bytes),
        "archive_sha256": ARCHIVE_SHA256,
        "archive_manifest_sha256": sha256(manifest_bytes),
        "verified_original_file_members": len(members),
        "all_listed_local_files_equal_original_archive_bytes": True,
        "files": verified,
    }


def load_parameters(data: np.lib.npyio.NpzFile, prefix: str, inventory: list) -> dict:
    expected = {prefix + "__p__" + name for name in PARAMETERS}
    present = {key for key in data.files if key.startswith(prefix + "__p__")}
    if expected != present:
        raise ValueError("Unexpected or missing parameter arrays: " + prefix)
    result = {}
    for name in PARAMETERS:
        key = prefix + "__p__" + name
        array = data[key]
        if array.dtype.kind != "f" or array.dtype.itemsize != 8:
            raise ValueError("Parameter is not Float64: " + key)
        flat = [float(value) for value in array.flat]
        values = [rational(value) for value in flat]
        result[name] = (array.shape, values)
        inventory.append({
            "key": key,
            "shape": list(array.shape),
            "dtype": array.dtype.str,
            "raw_c_order_sha256": sha256(array.tobytes(order="C")),
            "finite_float64_count": len(values),
            "float_hex_c_order": [value.hex() for value in flat],
        })
    return result


def scalar_head(parameters: dict, width: int) -> tuple[list[dict], Fraction]:
    wh_shape, wh = parameters["Wh"]
    bh_shape, bh = parameters["bh"]
    wy_shape, wy = parameters["Wy"]
    by_shape, by = parameters["by"]
    if (wh_shape, bh_shape, wy_shape, by_shape) != ((width + 2, width), (width,), (width, 3), (3,)):
        raise ValueError("Head dimension mismatch")
    units = []
    for index in range(width):
        units.append({
            "index": index,
            "w": wh[width * width + index],  # Wh[hidden_dim, index]: first action coordinate.
            "b": bh[index],
            "a": wy[index * 3] - wy[index * 3 + 1],
            "output_row": wy[index * 3:index * 3 + 3],
        })
    return units, by[0] - by[1]


def reduce_head(units: list[dict], constant: Fraction) -> dict:
    pairs = []
    groups = defaultdict(lambda: {"coefficient": ZERO, "members": []})
    zero_coefficients = []
    zero_inputs = []
    constants = []
    for unit in units:
        index, w, b, a = (unit[key] for key in ("index", "w", "b", "a"))
        for earlier in units[:index]:
            if (w, b) == (earlier["w"], earlier["b"]):
                pairs.append({"left": earlier["index"], "right": index, "relation": "equal"})
            elif (w, b) == (-earlier["w"], -earlier["b"]):
                pairs.append({"left": earlier["index"], "right": index, "relation": "opposite"})
        if a == 0:
            zero_coefficients.append(index)
        if w == 0:
            zero_inputs.append(index)
            if a != 0 and b != 0:
                constants.append({"index": index, "a": exact(a), "b": exact(b), "term": "a*tanh(b); not numerically evaluated"})
        if a == 0 or w == 0:
            continue
        sign = 1 if w > 0 else -1
        group = groups[(sign * w, sign * b)]
        group["coefficient"] += sign * a
        group["members"].append({"index": index, "orientation": sign})
    normalized = []
    for (w, b), group in sorted(groups.items()):
        normalized.append({
            "w": exact(w), "b": exact(b), "a": exact(group["coefficient"]),
            "members": group["members"], "cancelled_exactly": group["coefficient"] == 0,
        })
    width = sum(group["coefficient"] != 0 for group in groups.values())
    nonconstant_l1 = sum((abs(group["coefficient"]) for group in groups.values()), ZERO)
    return {
        "raw_width": len(units),
        "constant_output_bias_contrast": exact(constant),
        "raw_units": [{"index": u["index"], **{key: exact(u[key]) for key in ("w", "b", "a")}} for u in units],
        "zero_contrast_coefficient_indices": zero_coefficients,
        "zero_input_slope_indices": zero_inputs,
        "zero_input_constant_terms": constants,
        "all_exact_equal_or_opposite_affine_pairs": pairs,
        "normalized_nonzero_input_groups": normalized,
        "minimal_single_tanh_layer_width_real_arithmetic": width,
        "nonconstant_absolute_coefficient_sum": exact(nonconstant_l1),
        "theorem_conditions_after_reduction": {
            "finite_real_parameters": True,
            "retained_input_slopes_strictly_positive": all(w > 0 for w, b in groups),
            "distinct_normalized_affine_pairs": len(groups) == len(set(groups)),
            "retained_output_coefficients_nonzero": True,
            "equality_domain": "any nonempty real open interval; real-analytic continuation",
            "excludes_floating_program_equality_and_approximation_claims": True,
        },
    }


def paired_four_unit_approximation(units: list[dict]) -> dict:
    slope_bound = ZERO
    bias_bound = ZERO
    terms = []
    for index in range(4):
        top, bottom = units[index], units[index + 4]
        delta_w = bottom["w"] - top["w"]
        delta_b = bottom["b"] - top["b"]
        slope_bound += abs(bottom["a"]) * abs(delta_w)
        bias_bound += abs(bottom["a"]) * abs(delta_b)
        terms.append({
            "pair": [index, index + 4], "w": exact(top["w"]), "b": exact(top["b"]),
            "merged_a": exact(top["a"] + bottom["a"]),
            "bottom_a": exact(bottom["a"]), "delta_w": exact(delta_w), "delta_b": exact(delta_b),
        })
    return {
        "construction": "Keep top affine unit, merge both contrast coefficients, preserve output contrast bias",
        "bound": "sup_{|t|<=R}|f(t)-surrogate4(t)| <= slope_bound*R+bias_bound",
        "reason": "real tanh is globally 1-Lipschitz; no function values are evaluated",
        "terms": terms,
        "slope_bound": exact(slope_bound), "bias_bound": exact(bias_bound),
        "radius_one_bound": exact(slope_bound + bias_bound),
        "global_uniform_bound_if_slopes_identical": exact(bias_bound) if slope_bound == 0 else None,
    }


def tangent(before: list[dict], after: list[dict], c0: Fraction, c1: Fraction, parent: list[dict]) -> dict:
    conditions = {
        "all_before_head_biases_zero": all(u["b"] == 0 for u in before),
        "paired_before_input_slopes_equal": all(before[j]["w"] == before[j + 4]["w"] for j in range(4)),
        "before_pair_contrasts_cancel": all(before[j]["a"] + before[j + 4]["a"] == 0 for j in range(4)),
        "before_slopes_equal_parent": all(before[j]["w"] == parent[j]["w"] for j in range(4)),
        "parent_slopes_nonzero": all(u["w"] != 0 for u in parent),
    }
    if not all(conditions.values()):
        return {"applicable": False, "conditions": conditions, "conclusion": "The stated paired parity argument does not apply."}
    terms = []
    evens = []
    second_moment = ZERO
    lower_bound = ZERO
    for index in range(4):
        top0, bottom0 = before[index], before[index + 4]
        top1, bottom1 = after[index], after[index + 4]
        da = (top1["a"] - top0["a"]) + (bottom1["a"] - bottom0["a"])
        pw = top0["a"] * (top1["w"] - top0["w"]) + bottom0["a"] * (bottom1["w"] - bottom0["w"])
        eb = top0["a"] * (top1["b"] - top0["b"]) + bottom0["a"] * (bottom1["b"] - bottom0["b"])
        w = top0["w"]
        evens.append(eb)
        second_moment += eb * w * w
        lower_bound += eb * (abs(w) / (1 + abs(w))) ** 2 / 2
        terms.append({
            "pair": [index, index + 4], "w": exact(w),
            "before_contrast_top": exact(top0["a"]), "before_contrast_bottom": exact(bottom0["a"]),
            "delta_bias_top": exact(top1["b"] - top0["b"]),
            "delta_bias_bottom": exact(bottom1["b"] - bottom0["b"]),
            "A_tanh": exact(da), "P_t_sech_squared": exact(pw), "B_sech_squared": exact(eb),
        })
    positive = all(value > 0 for value in evens)
    return {
        "applicable": True, "conditions": conditions,
        "path": "theta(s)=before+s*(after-before), exact dyadic parameter displacement; D=d(log_odds)/ds at s=0",
        "delta_c": exact(c1 - c0), "terms": terms,
        "even_coefficients_all_strictly_positive": positive,
        "even_coefficients_all_exactly_zero": all(value == 0 for value in evens),
        "even_coefficients_each_greater_than_1_over_1000": all(value > Fraction(1, 1000) for value in evens),
        "Q_identity": "D(t)+D(-t)-2D(0)=2*sum_j B_j*(sech(w_j*t)^2-1)",
        "Q_strictly_negative_for_every_nonzero_real_t": positive,
        "Q_second_derivative_at_zero": exact(-4 * second_moment),
        "outside_specified_parent_jacobian_range_by_even_test": positive,
        "radius_one_parent_tangent_distance_lower_bound": exact(lower_bound) if positive else None,
        "lower_bound_derivation": "||D-g||infinity[-1,1] >= |Q_D(1)|/4 = sum B*tanh(w)^2/2 >= sum B*(abs(w)/(1+abs(w)))^2/2; g is constant+odd; no tanh evaluation",
        "scope": "Specified parent checkpoint and first parameter-direction derivative only; not finite-step or arbitrary narrow-network approximation error.",
    }


def main() -> None:
    here = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence-root", type=Path, default=here.parent / "kaggle_collected/head-symmetry-release-attempt")
    parser.add_argument("--archive", type=Path, default=here.parent / "kaggle-evidence.tar.gz")
    parser.add_argument("--output-dir", type=Path, default=here)
    args = parser.parse_args()
    evidence, archive, output = args.evidence_root.resolve(), args.archive.resolve(), args.output_dir.resolve()
    if output == evidence or evidence in output.parents:
        raise ValueError("Analysis outputs must remain outside original evidence")
    output.mkdir(parents=True, exist_ok=True)
    origin = verify_originals(evidence, archive)
    inventory = []
    analyses = []
    with np.load(evidence / "output/arrays.npz", allow_pickle=False) as data:
        parent_parameters = load_parameters(data, "parent", inventory)
        parent_final = load_parameters(data, "parent_final", inventory)
        parent, parent_c = scalar_head(parent_parameters, 4)
        parent_conditions = {
            "all_parent_contrast_coefficients_zero": all(u["a"] == 0 for u in parent),
            "all_parent_head_biases_zero": all(u["b"] == 0 for u in parent),
            "parent_contrast_bias_zero": parent_c == 0,
            "all_parent_action_slopes_nonzero": all(u["w"] != 0 for u in parent),
            "parent_absolute_slopes_pairwise_distinct": len({abs(u["w"]) for u in parent}) == 4,
            "parent_final_parameters_unchanged": parent_parameters == parent_final,
        }
        for arm in ARMS:
            before_parameters = load_parameters(data, arm + "__before", inventory)
            after_parameters = load_parameters(data, arm + "__after", inventory)
            before, c0 = scalar_head(before_parameters, 8)
            after, c1 = scalar_head(after_parameters, 8)
            direction = tangent(before, after, c0, c1, parent)
            if not all(parent_conditions.values()):
                direction["applicable"] = False
                direction["outside_specified_parent_jacobian_range_by_even_test"] = False
                direction["reason"] = "Specified parent checkpoint prerequisites failed."
            analyses.append({
                "arm": arm,
                "before": reduce_head(before, c0), "after": reduce_head(after, c1),
                "after_four_unit_pair_merge_approximation": paired_four_unit_approximation(after),
                "archived_update_direction": direction,
            })
    inventory_file = write_json(output / "PARAMETER_HEX_INVENTORY.json", {
        "schema": "hepta.head-symmetry-posthoc-parameter-inventory.v1",
        "original_arrays_npz_sha256": ARRAYS_SHA256,
        "encoding": "Exact Float64.hex values in original C order; signed zero preserved. Coefficients use Fraction.from_float before any subtraction.",
        "parameter_array_count": len(inventory),
        "parameter_scalar_count": sum(item["finite_float64_count"] for item in inventory),
        "all_five_arms_before_after_parameters_read": True,
        "arrays": inventory,
    })
    result = {
        "schema": "hepta.head-symmetry-posthoc-functional-analysis.v1",
        "status": "posthoc_exact_parameter_analysis_completed",
        "not_a_frozen_experiment_acceptance_item": True,
        "source_ref": "60f4d38498221be8083edd5e7ab19b8c7fcc8de8",
        "function": "empty history h=0, action=(t,0); log(p0/p1)=logit0-logit1=c+sum a_j*tanh(w_j*t+b_j)",
        "arithmetic_scope": "Stored finite Float64 parameters interpreted as exact dyadic reals. All contrasts, deltas, signs, equality classes and bounds use exact Fraction arithmetic. The real tanh function is not evaluated.",
        "theorem_scope": "Single hidden tanh layer with real parameters and free constant output; exact equality on a nonempty open interval. Not an IEEE-program or approximation theorem.",
        "origin": origin,
        "parameter_inventory": inventory_file,
        "analysis_script_sha256": sha256(Path(__file__).read_bytes()),
        "python": sys.version, "numpy_reader_version": np.__version__, "platform": platform.platform(),
        "parent": {"conditions": parent_conditions, "scalar_head": reduce_head(parent, parent_c)},
        "arms": analyses,
        "new_model_imports": 0, "new_model_constructions": 0, "new_forward_calls": 0,
        "new_transcendental_function_evaluations": 0, "new_gradient_calls": 0,
        "new_optimizer_updates": 0, "new_independent_scientific_tasks": 0,
        "original_evidence_modified": False, "product_source_changes": 0,
        "global_narrow_approximation_lower_bound_claim": False,
        "task_benefit_retention_recurrent_capacity_or_RSI_claim": False,
    }
    result_file = write_json(output / "EXACT_RESULTS.json", result)
    summary = {
        "result": result_file, "parameter_inventory": inventory_file,
        "original_file_members_verified": origin["verified_original_file_members"],
        "summary": [{
            "arm": item["arm"],
            "before_width": item["before"]["minimal_single_tanh_layer_width_real_arithmetic"],
            "after_width": item["after"]["minimal_single_tanh_layer_width_real_arithmetic"],
            "positive_even_direction": item["archived_update_direction"]["even_coefficients_all_strictly_positive"],
            "four_unit_approximation_R1_bound": item["after_four_unit_pair_merge_approximation"]["radius_one_bound"]["decimal_display_only"],
        } for item in analyses],
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
