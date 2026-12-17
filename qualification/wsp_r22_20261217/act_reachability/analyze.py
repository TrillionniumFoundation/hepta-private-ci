"""One read-only exact/F64 inspection of the original four ACT cache states.

No Torch, encoder, fitting, labels, or candidate writes. Exact rational
certificates and the unrounded nonlinear diagnostic are separate outputs.
"""
from __future__ import annotations
import argparse
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path
import time
import numpy as np

SNAPSHOT = "5e33dafd52c752865bfbee8c49cf90da2f6d3f9a9e907a959dfe8f1d03e53ce3"
RECEIPT = "4b6cfbbe6d53cb444875c9d0d09e22315a16d45446a9d62e5b542bbc6bb5ee68"
LOCK = "8380366b0fa0ef9b14b8afb7759e1733f295851c240c6f0771dde40d764fbbcd"
ADDENDUM = "0368de30bcdd74dd2823ad98ca87dc5e96b2a4128adddb6a535fbcbbd126e058"
NORM_REFERENCE_SHA = "15c6deef8b330261e7c0267fe94c94c00d23b705b8db7931b0dae30918dd0747"
REFS = {
    "p1": "34626e8002429816a0ed25d62edb1598867660fe81e0cce4092f5d35dedc22d4",
    "p3": "e24759b2dfe6a7ebe00455aee6d4a81f533ebf517aa8aec2010ad312c343e929",
    "pa": "1c6eb4f79ccd9167befead4ee916584039d2a58d9551c4965eb01c815d7baff3",
}
UNIT = 1 << 149
UNIT2 = 1 << 298
U = F(1, 1 << 23)
ETA = F(1, 1 << 83)
OPERAND_BOUND = F(1 << 40)
BETA = F(2)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def integers(array):
    """Exactly decode finite F32 values as I*2^-149, including signed zero."""
    a = np.asarray(array)
    if a.dtype != np.float32:
        raise ValueError("F32_REQUIRED")
    result = []
    for raw in a.reshape(-1).view(np.uint32):
        raw = int(raw)
        exponent = (raw >> 23) & 255
        fraction = raw & ((1 << 23) - 1)
        if exponent == 255:
            raise ValueError("NONFINITE_F32")
        magnitude = fraction if exponent == 0 else (fraction + (1 << 23)) << (exponent - 1)
        result.append(-magnitude if raw >> 31 else magnitude)
    return result


def fractions(array):
    return [F(v, UNIT) for v in integers(array)]


def squared_integer(array):
    return sum(v*v for v in integers(array))


def qrecord(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator),
            "float_display_only": float(value)}


def sqrt_upper(value, precision=80):
    """Smallest integer/2^precision no smaller than sqrt(exact Fraction)."""
    if value < 0:
        raise ValueError("NEGATIVE_SQRT")
    scaled = value.numerator << (2 * precision)
    k = math.isqrt(scaled // value.denominator)
    if k*k*value.denominator < scaled:
        k += 1
    answer = F(k, 1 << precision)
    assert answer*answer >= value
    return answer


def dot_error(n, absolute_sum):
    # Only the standard paired-product + additive-reduction graph in ADDENDUM.
    count = 2*n + 8
    product = count * U
    assert product < 1 and absolute_sum >= 0
    return product / (1-product) * absolute_sum + count*ETA/(1-product)


def interval_record(center, radius):
    return {"lower": qrecord(center-radius), "upper": qrecord(center+radius)}


def forced_argmax(lower, upper):
    if lower >= 0:
        return 0  # First-channel tie rule.
    if upper < 0:
        return 1
    return None


def exact_last_layer(arrays, pa, qnorms):
    """Configured-parent fixed hidden, all effective ACT-mask matrices in ball."""
    total_q = sum(qnorms.values())
    radius_numerator = min(4*qnorms["act_head.2"], total_q)
    radius_squared = F(radius_numerator, 160000*UNIT2)
    weights = [fractions(pa[i]) for i in range(2)]
    weight_ints = [integers(pa[i]) for i in range(2)]
    bias = fractions(arrays["act_final_base_bias"])
    bias_ints = integers(arrays["act_final_base_bias"])
    aa = arrays["parent_factor__model.act_head.2.A"]
    a = fractions(aa)
    assert aa.shape == (1, 64)
    assert not np.any(arrays["parent_factor__model.act_head.2.B"])
    product_error = [dot_error(1, BETA*abs(v)) for v in a]
    row_results = []
    for state in range(4):
        hv = arrays["act_hidden"][state]
        h = fractions(hv)
        hi = integers(hv)
        prefix_squared_int = sum(v*v for v in hi[:64])
        margin_int = sum((weight_ints[0][j]-weight_ints[1][j])*hi[j]
                         for j in range(256)) + (bias_ints[0]-bias_ints[1])*UNIT
        margin = F(margin_int, UNIT2)
        hidden_norm_squared = F(prefix_squared_int, UNIT2)
        variation_squared = 2*radius_squared*hidden_norm_squared
        variation_upper = sqrt_upper(variation_squared)
        strict_integer = 160000*margin_int*margin_int > (
            2*prefix_squared_int*radius_numerator)
        real_fixed = forced_argmax(margin-variation_upper, margin+variation_upper)
        # The exact inequality removes any finite-precision sqrt conservatism.
        if hidden_norm_squared == 0 or radius_squared == 0:
            real_fixed = 0 if margin >= 0 else 1
        elif margin > 0 and margin*margin >= variation_squared:
            real_fixed = 0
        elif margin < 0 and strict_integer:
            real_fixed = 1
        zero_boundary_squared = (margin*margin/(2*hidden_norm_squared)
                                 if hidden_norm_squared else None)

        # Standard-F32 conditional envelope, only canonical-parent A and |B|<=2.
        inner = sum(a[j]*h[j] for j in range(64))
        inner_abs_sum = sum(abs(a[j]*h[j]) for j in range(64))
        inner_error = dot_error(64, inner_abs_sum)
        outer_error = BETA*inner_error + dot_error(
            1, BETA*(abs(inner)+inner_error))
        errors = []
        qbase = []
        range_checks = [
            all(abs(v) < OPERAND_BOUND for v in a+h+bias+weights[0]+weights[1]),
            BETA < OPERAND_BOUND,
            inner_abs_sum+inner_error < OPERAND_BOUND,
            BETA*(inner_abs_sum+inner_error) + dot_error(
                1, BETA*(inner_abs_sum+inner_error)) < OPERAND_BOUND]
        per_row = []
        for action in range(2):
            exact_base = sum(weights[action][j]*h[j] for j in range(256)) + bias[action]
            absolute_sum = sum(abs(weights[action][j]*h[j]) for j in range(256)) + abs(bias[action])
            base_error = dot_error(256, absolute_sum)
            final_add = U*(abs(exact_base)+BETA*abs(inner)+base_error+outer_error)+ETA
            merge = sum(abs(h[j])*(U*abs(weights[action][j])+U*BETA*abs(a[j]) +
                        (1+U)*product_error[j]+ETA) for j in range(64))
            error = base_error + outer_error + final_add + merge
            errors.append(error)
            qbase.append(exact_base)
            range_checks.extend([
                absolute_sum+base_error < OPERAND_BOUND,
                absolute_sum+base_error+BETA*(inner_abs_sum+inner_error)+outer_error+final_add < OPERAND_BOUND,
                all(abs(weights[action][j])+BETA*abs(a[j])+product_error[j] +
                    U*(abs(weights[action][j])+BETA*abs(a[j])+product_error[j])+ETA
                    < OPERAND_BOUND for j in range(64))])
            per_row.append({"base_dot_error": qrecord(base_error),
                            "LoRA_outer_error": qrecord(outer_error),
                            "final_add_error": qrecord(final_add),
                            "merge_bridge_error": qrecord(merge),
                            "total_error": qrecord(error)})
        assert qbase[0]-qbase[1] == margin
        error_sum = errors[0]+errors[1]
        physical_values = fractions(arrays["act_logits"][state])
        physical_margin = physical_values[0]-physical_values[1]
        parent_point_consistent = abs(physical_margin-margin) <= error_sum
        range_verified = all(range_checks)
        conditional_fixed = forced_argmax(
            margin-variation_upper-error_sum, margin+variation_upper+error_sum)
        if not range_verified or not parent_point_consistent:
            conditional_fixed = None
        actual_argmax = int(np.argmax(arrays["act_logits"][state]))
        row_results.append({
            "state": state, "saved_parent_raw_ACT_argmax": actual_argmax,
            "exact_real_center_margin": qrecord(margin),
            "actual_saved_F32_margin": qrecord(physical_margin),
            "real_center_argmax_matches_saved": (0 if margin >= 0 else 1) == actual_argmax,
            "exact_margin_integer_scaled_2p298": str(margin_int),
            "hidden_prefix_squared_integer_scaled_2p298": str(prefix_squared_int),
            "margin_variation_squared": qrecord(variation_squared),
            "outward_margin_variation_upper": qrecord(variation_upper),
            "exact_strict_integer_separation": bool(strict_integer),
            "real_argmax_fixed": real_fixed is not None,
            "real_fixed_argmax": real_fixed,
            "real_margin_interval": interval_record(margin, variation_upper),
            "single_state_reach_zero_radius_squared": (
                qrecord(zero_boundary_squared) if zero_boundary_squared is not None else None),
            "single_state_real_reach_zero_within_radius": (
                zero_boundary_squared <= radius_squared if zero_boundary_squared is not None else margin == 0),
            "shared_edit_or_serialized_candidate_existence_claim": False,
            "conditional_FP32": {
                "arithmetic_kernel_contract_verified": False,
                "range_checks_exact": range_verified,
                "all_intermediate_operand_bound": "2^40",
                "canonical_A_raw_sha256": sha(aa.tobytes()),
                "B_absolute_limit": 2,
                "parent_B_zero": True,
                "real_vs_saved_parent_margin_residual": qrecord(abs(physical_margin-margin)),
                "parent_point_consistent_with_envelope": parent_point_consistent,
                "error_by_channel": per_row,
                "margin_error_bound": qrecord(error_sum),
                "margin_interval": interval_record(margin, variation_upper+error_sum),
                "argmax_fixed_under_explicit_contract": conditional_fixed is not None,
                "fixed_argmax_under_explicit_contract": conditional_fixed}})
    return {
        "radius_squared": qrecord(radius_squared),
        "radius_scaled_numerator_over_160000_2p298": str(radius_numerator),
        "additional_exact_admission_only": True,
        "parent_reference": "52adec configured parent; all other layers fixed parent",
        "rows": row_results,
        "exact_real_fixed_argmax_count": sum(r["real_argmax_fixed"] for r in row_results),
        "exact_real_strict_separation_count": sum(r["exact_strict_integer_separation"] for r in row_results),
        "conditional_FP32_fixed_argmax_count": sum(r["conditional_FP32"]["argmax_fixed_under_explicit_contract"] for r in row_results),
        "physical_Torch_backend_certified": False}


def gelu_real64(x):
    """F64 diagnostic of x*Phi(x), not an outward transcendental evaluation."""
    return np.fromiter((0.5*float(v)*math.erfc(-float(v)/math.sqrt(2))
                        for v in np.asarray(x).reshape(-1)), dtype=np.float64).reshape(x.shape)


def norm64(x):
    return float(np.linalg.norm(x))


def logsumexp64(values):
    maximum = float(np.max(values))
    return maximum + math.log(float(np.exp(values-maximum).sum()))


def sigmoid64(value):
    if value >= 0:
        e = math.exp(-value)
        return 1/(1+e)
    e = math.exp(value)
    return e/(1+e)


def joint_diagnostic(arrays, p1, p3, pa, qnorms):
    q = {name: float(F(value, UNIT2)) for name, value in qnorms.items()}
    global_radius = math.sqrt(sum(q.values())/160000)
    radii = {name: min(math.sqrt(value/40000), global_radius)
             for name, value in q.items()}
    r1, r3, ra = (radii[n] for n in ("scorer.1", "scorer.3", "act_head.2"))
    x = arrays["post_ln_z"].astype(np.float64)
    hidden = arrays["parent_hidden"].astype(np.float64).copy()
    first_pre = x @ p1.astype(np.float64).T + arrays["base_first4_bias"].astype(np.float64)
    hidden[:, :, :4] = gelu_real64(first_pre)
    w3 = p3.astype(np.float64).reshape(768)
    logits = hidden @ w3 + float(arrays["base_output_bias"][0])
    probabilities = np.exp(logits-np.max(logits, axis=1, keepdims=True))
    probabilities /= probabilities.sum(axis=1, keepdims=True)
    top2 = np.sort(probabilities, axis=1)[:, -2:]
    conf = np.stack([top2[:, 1], top2[:, 1]-top2[:, 0],
                    -np.sum(probabilities*np.log(np.maximum(probabilities, 1e-9)), axis=1)/math.log(7),
                    np.full(4, 7/255)], axis=1)
    pooled = arrays["pooled_h"].astype(np.float64)
    act_input = np.concatenate((pooled, conf), axis=1)
    first_weight = arrays["act_first_weight"].astype(np.float64)
    act_pre = act_input @ first_weight.T + arrays["act_first_bias"].astype(np.float64)
    act_hidden = gelu_real64(act_pre)
    final = pa.astype(np.float64)
    final_bias = arrays["act_final_base_bias"].astype(np.float64)
    act_logits = act_hidden @ final.T + final_bias
    c = final[0]-final[1]
    v = first_weight[:, 768:771]
    vs = v[:64]
    l = 1.25
    c_entropy = -math.log(1e-9)
    rows = []
    for state in range(4):
        price_pair_bounds = []
        for j in range(7):
            for k in range(j+1, 7):
                nx, ny = norm64(x[state,j]), norm64(x[state,k])
                triangle = l*(nx+ny)
                shared = l*norm64(x[state,j]-x[state,k]) + float(
                    np.max(np.abs(first_pre[state,j]-first_pre[state,k]))) * min(nx, ny)
                delta_hidden_pair = r1*min(triangle, shared)
                pair = r3*norm64(hidden[state,j]-hidden[state,k]) + (
                    norm64(w3[:4])+r3)*delta_hidden_pair
                price_pair_bounds.append(pair)
        omega = max(price_pair_bounds)
        tv = math.tanh(omega/4)
        p = probabilities[state]
        lower, upper = [], []
        for option in range(7):
            rest = np.delete(logits[state], option)
            log_odds = float(logits[state,option])-logsumexp64(rest)
            lower.append(sigmoid64(log_odds-omega))
            upper.append(sigmoid64(log_odds+omega))
        maximum_delta = np.maximum(p-np.array(lower), np.array(upper)-p)
        maximum_delta = np.maximum(maximum_delta, 0.)
        dinf = min(tv, float(maximum_delta.max()))
        d1 = min(2*tv, float(maximum_delta.sum()))
        dh = min(1., c_entropy*d1/math.log(7))
        e = np.array([dinf, 2*dinf, dh], dtype=np.float64)
        delta_all = l*min(norm64(v)*norm64(e), sum(norm64(v[:,j])*e[j] for j in range(3)))
        delta_prefix = l*min(norm64(vs)*norm64(e), sum(norm64(vs[:,j])*e[j] for j in range(3)))
        parent_term = min(norm64(c)*delta_all,
                          l*sum(e[j]*float(np.sum(np.abs(c*v[:,j]))) for j in range(3)))
        action_term = math.sqrt(2)*ra*(norm64(act_hidden[state,:64])+delta_prefix)
        bound = parent_term+action_term
        margin = float(c @ act_hidden[state] + final_bias[0]-final_bias[1])
        saved_margin = float(arrays["act_logits"][state,0])-float(arrays["act_logits"][state,1])
        errors = {
            "scorer_hidden": float(np.max(np.abs(hidden[state]-arrays["parent_hidden"][state]))),
            "PRICE_logits": float(np.max(np.abs(logits[state]-arrays["parent_logits"][state]))),
            "PRICE_probabilities": float(np.max(np.abs(probabilities[state]-arrays["parent_probs"][state]))),
            "confidence_features": float(np.max(np.abs(conf[state]-arrays["price_confidence_features"][state]))),
            "ACT_pre_GELU": float(np.max(np.abs(act_pre[state]-arrays["act_pre"][state]))),
            "ACT_hidden": float(np.max(np.abs(act_hidden[state]-arrays["act_hidden"][state]))),
            "ACT_logits": float(np.max(np.abs(act_logits[state]-arrays["act_logits"][state])))}
        rows.append({
            "state": state,
            "saved_parent_raw_ACT_argmax": int(np.argmax(arrays["act_logits"][state])),
            "surrogate_center_raw_ACT_argmax": 0 if margin >= 0 else 1,
            "surrogate_center_margin_F64": margin,
            "saved_parent_margin_F64": saved_margin,
            "center_residuals_F64": errors,
            "PRICE_pair_oscillation_bound_F64": omega,
            "TV_bound_F64": tv, "probability_infinity_bound_F64": dinf,
            "probability_L1_bound_F64": d1,
            "confidence_change_bounds_F64": e.tolist(),
            "ACT_hidden_change_norm_bound_F64": delta_all,
            "ACT_prefix64_change_norm_bound_F64": delta_prefix,
            "fixed_parent_ACT_weight_term_F64": parent_term,
            "ACT_weight_change_and_cross_term_F64": action_term,
            "joint_margin_change_bound_F64": bound,
            "joint_margin_interval_F64": [margin-bound, margin+bound],
            "positive_slack_numeric_diagnostic": abs(margin)>bound,
            "slack_F64": abs(margin)-bound,
            "outward_rounded": False,
            "physical_FP32_or_exact_real_certificate": False})
    return {
        "scope": "Configured-parent merged-F32 operators interpreted as real; cached representation; independent layer radii relax global coupling and ranks",
        "radii_F64": radii, "global_radius_F64": global_radius,
        "parent_full_squared_norms_F64": q,
        "all_markers": 7, "constant_fourth_confidence": "k/255 with k=7",
        "fourth_confidence_column_excluded_by_source_identity": True,
        "rows": rows,
        "positive_slack_numeric_count": sum(x["positive_slack_numeric_diagnostic"] for x in rows),
        "exact_real_or_physical_FP32_certified": False,
        "no_new_holdout_quality_or_NDU_claim": True}


def run(args):
    started = time.perf_counter()
    lock_raw = Path(args.lock).read_bytes()
    assert sha(lock_raw) == LOCK
    assert sha(Path(args.addendum).read_bytes()) == ADDENDUM
    snapshot_bytes = Path(args.snapshot).read_bytes()
    assert sha(snapshot_bytes) == SNAPSHOT
    receipt_bytes = Path(args.capture_receipt).read_bytes()
    assert sha(receipt_bytes) == RECEIPT
    receipt = json.loads(receipt_bytes)
    ref_bytes = Path(args.norm_reference).read_bytes()
    assert sha(ref_bytes) == NORM_REFERENCE_SHA
    reference = json.loads(ref_bytes)
    assert reference["source_sha256"] == "dad27765159a3cf52d84ccb9f84bd5058302124bd1dd24bfa891d4db3ca93d55"
    with np.load(args.snapshot, allow_pickle=False) as archive:
        assert set(archive.files) == set(receipt["arrays"])
        arrays = {name: archive[name].copy() for name in archive.files}
    for name, a in arrays.items():
        pin = receipt["arrays"][name]
        assert list(a.shape) == pin["shape"] and str(a.dtype) == pin["dtype"]
        assert sha(a.tobytes(order="C")) == pin["raw_c_order_sha256"]
        assert np.isfinite(a).all()
    p1 = np.add(arrays["base_first4_weight"], np.matmul(
        arrays["parent_factor__model.scorer.1.B"], arrays["parent_factor__model.scorer.1.A"],
        dtype=np.float32), dtype=np.float32)
    p3 = np.add(arrays["base_output_weight"], np.multiply(
        arrays["parent_factor__model.scorer.3.B"], arrays["parent_factor__model.scorer.3.A"],
        dtype=np.float32), dtype=np.float32)
    pa = arrays["act_final_base_weight"].copy()
    pa[:, :64] = np.add(pa[:, :64], np.matmul(
        arrays["parent_factor__model.act_head.2.B"], arrays["parent_factor__model.act_head.2.A"],
        dtype=np.float32), dtype=np.float32)
    for key, value in (("p1", p1), ("p3", p3), ("pa", pa)):
        assert sha(value.tobytes()) == REFS[key]
    qnorms = {name: int(value["denominator_scaled_2p298"])
              for name, value in reference["exact_squared_norms"].items()}
    assert squared_integer(pa) == qnorms["act_head.2"]
    assert squared_integer(p3) == qnorms["scorer.3"]
    assert squared_integer(p1) <= qnorms["scorer.1"]
    exact = exact_last_layer(arrays, pa, qnorms)
    joint = joint_diagnostic(arrays, p1, p3, pa, qnorms)
    result = {
        "schema": "wsp.r22.ACT-budget-reachability.v1",
        "protocol_sha256": LOCK, "arithmetic_addendum_sha256": ADDENDUM,
        "source_sha256": sha(Path(__file__).read_bytes()),
        "snapshot_sha256": SNAPSHOT, "capture_receipt_sha256": RECEIPT,
        "norm_reference_sha256": sha(ref_bytes),
        "configured_parent_sha256": reference["configured_parent_sha256"],
        "source94a_full_ACT_forward_claim": False,
        "data": "FOUR_ORIGINAL_ALREADY_USED_CONFIGURED_PARENT_TRAINING_STATES",
        "numpy": np.__version__, "python": __import__("sys").version,
        "input_identity_all_27_arrays_verified": True,
        "three_parent_reference_matrix_raw_SHA_match": True,
        "full_ACT_and_output_norm_exact_integer_match": True,
        "exact_fixed_hidden": exact, "joint_real_operator_diagnostic": joint,
        "execution": {"new_encoder_or_Torch_model_runs": 0,
                      "cached_head_matrix_GELU_softmax_arithmetic_performed": True,
                      "gradient_or_optimizer_steps": 0,
                      "candidate_or_production_weights_written": False,
                      "labels_or_quality_metrics_computed": False,
                      "seconds": time.perf_counter()-started}}
    raw = (json.dumps(result, indent=2, sort_keys=True, allow_nan=False)+"\n").encode()
    target = Path(args.output)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("xb") as stream:
        stream.write(raw)
    print(json.dumps({
        "sha256": sha(raw), "bytes": len(raw),
        "exact_real_fixed_ACT_argmax_count": exact["exact_real_fixed_argmax_count"],
        "conditional_standard_FP32_fixed_ACT_argmax_count": exact["conditional_FP32_fixed_argmax_count"],
        "joint_F64_positive_slack_count": joint["positive_slack_numeric_count"],
        "physical_Torch_backend_certified": False,
        "seconds": result["execution"]["seconds"]}, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("snapshot", "capture-receipt", "norm-reference", "lock", "addendum", "output"):
        parser.add_argument("--"+name, required=True)
    run(parser.parse_args())
