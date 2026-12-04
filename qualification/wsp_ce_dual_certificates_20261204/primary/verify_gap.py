"""Bound the exact real primal/dual objectives of pinned binary64 arrays."""
import time
START = time.perf_counter()
CPU_START = time.process_time()
from fractions import Fraction
import json
from pathlib import Path
import sys
from io_contract import array, archive, checked_json, digest, plan, publish
from outward import (BITS, SCALE, TERMS, add, ceildiv, divide_integer,
                      logarithm, logsumexp_loss, ratio, subtract)
import numpy as np


def dyadic_array(values):
    assert values.dtype == np.float64 and np.isfinite(values).all()
    pairs = [float(value).as_integer_ratio() for value in values.ravel()]
    exponents = [denominator.bit_length() - 1 for _, denominator in pairs]
    scale = max(exponents, default=0)
    integers = [int(numerator) << (scale - power)
                for (numerator, _), power in zip(pairs, exponents)]
    return np.array(integers, dtype=object).reshape(values.shape), scale


def exact_feasibility(Q, y, denominator):
    if Q.dtype != np.int64 or Q.ndim != 2 or Q.shape != (len(y), 12):
        raise ValueError("dual integer shape/dtype invalid")
    if not np.all((Q >= 0) & (Q <= denominator)):
        raise ValueError("dual nonnegativity/range invalid")
    if any(sum(int(value) for value in row) != denominator for row in Q):
        raise ValueError("dual row normalization is not exact")
    actual = [sum(int(value) for value in Q[:, k]) for k in range(12)]
    expected = [denominator * int(value) for value in np.bincount(y, minlength=12)]
    if actual != expected:
        raise ValueError("dual unpenalized-intercept column constraint is not exact")


def bound_one(X, y, W, b, Q, denominator, penalty, deadline):
    n, d = X.shape
    assert n == 1845 and y.shape == (n,) and W.shape == (d, 12) and b.shape == (12,)
    assert np.all((y >= 0) & (y < 12)) and penalty > 0
    exact_feasibility(Q, y, denominator)
    XI, sx = dyadic_array(X)
    WI, sw = dyadic_array(W)
    bI, sb = dyadic_array(b)
    # NumPy object arrays invoke Python integer arithmetic for every product
    # and sum. They do not dispatch these dot products to floating BLAS.
    product = XI @ WI
    common_power = max(sx + sw, sb)
    product *= 1 << (common_power - sx - sw)
    product += bI * (1 << (common_power - sb))
    logit_denominator = 1 << common_power
    cross_entropy = (0, 0)
    entropy_low_numerator = entropy_high_numerator = 0
    zero_entries = 0
    for i in range(n):
        if time.perf_counter() > deadline:
            raise TimeoutError("exact CE certificate work deadline")
        logits = [int(value) for value in product[i]]
        cross_entropy = add(cross_entropy, logsumexp_loss(logits, logit_denominator, int(y[i])))
        for entry in Q[i]:
            q = int(entry)
            if q == 0:
                zero_entries += 1
                continue
            log_low, log_high = logarithm(q, denominator)
            entropy_low_numerator -= q * log_high
            entropy_high_numerator -= q * log_low
    cross_entropy = divide_integer(cross_entropy, n)
    entropy = (entropy_low_numerator // (denominator * n),
               ceildiv(entropy_high_numerator, denominator * n))
    squared_weight = sum(int(value) ** 2 for value in WI.ravel())
    regularizer = penalty * Fraction(squared_weight, 2 * (1 << (2 * sw)))
    primal = add(cross_entropy, ratio(regularizer.numerator, regularizer.denominator))
    residual = Q.astype(object)
    for i in range(n):
        residual[i, int(y[i])] -= denominator
    moment = XI.T @ residual
    moment_denominator = (1 << sx) * denominator * n
    squared_moment = sum(int(value) ** 2 for value in moment.ravel())
    dual_quadratic = Fraction(squared_moment, moment_denominator ** 2) / (2 * penalty)
    dual = subtract(entropy, ratio(dual_quadratic.numerator, dual_quadratic.denominator))
    gap_upper = primal[1] - dual[0]
    if gap_upper < 0:
        raise ValueError("weak duality violated by purported outward bounds")
    return {"primal_grid": list(map(str, primal)), "dual_grid": list(map(str, dual)),
        "gap_upper_grid": str(gap_upper), "gap_upper_display": gap_upper / SCALE,
        "primal_display": [value / SCALE for value in primal],
        "dual_display": [value / SCALE for value in dual],
        "primal_interval_width_display": (primal[1] - primal[0]) / SCALE,
        "dual_interval_width_display": (dual[1] - dual[0]) / SCALE,
        "exact_feasible": True, "zero_dual_entries": zero_entries,
        "feature_dyadic_exponent": sx, "weight_dyadic_exponent": sw,
        "bias_dyadic_exponent": sb, "logit_dyadic_exponent": common_power,
        "integer_dot_product_entries": n * 12 + d * 12}


def run(root, expected, witness_sha):
    contract = plan(root, expected)
    witness_doc = checked_json({"path": str(root / "WITNESSES.json"), "sha256": witness_sha})
    assert witness_doc["plan_sha256"] == expected and len(witness_doc["witnesses"]) == 12
    assert contract["fractional_bits"] == BITS and contract["series_terms"] == TERMS
    denominator = contract["dual_denominator"]
    assert witness_doc["dual_denominator"] == denominator
    target = Fraction(*contract["gap_target_rational"])
    assert target == Fraction(1, 10000000)
    # Rebind every candidate and lambda against the pre-existing sealed
    # baseline, not merely against the newly proposed witness document.
    prior_seal = checked_json(contract["prior_v2_selection_seal"])
    prior_fit = checked_json(prior_seal["fit_report"])
    original_inputs = checked_json(prior_seal["fit_inputs"])
    original_rows = {row["key"]: row for row in original_inputs["rows"]}
    prior_rows = {row["key"]: row for row in prior_fit["rows"]}
    primary = {row["key"]: row for row in prior_seal["selected"] if row["role"] == "primary"}
    keys = [f"{seed}/{arm}/native" for seed in contract["seeds"] for arm in contract["arms"]]
    assert [row["key"] for row in witness_doc["witnesses"]] == keys
    results = []
    deadline = START + contract["verify_wall_cap_seconds"]
    for witness in witness_doc["witnesses"]:
        before = time.perf_counter()
        key, cid = witness["key"], witness["candidate_id"]
        selected = primary[key]
        assert cid == selected["candidate_id"] and witness["saved_model"] == selected["candidate_arrays"]
        assert witness["features"] == original_rows[key]["fit_features"]
        assert witness["labels"] == original_rows[key]["fit_labels"]
        chosen = next(row for row in prior_rows[key]["candidates"] if row["id"] == cid)
        penalty = Fraction(*map(int, witness["penalty_dyadic"]))
        assert penalty == Fraction.from_float(float(chosen["parameter"]))
        X, y = array(witness["features"]), array(witness["labels"])
        model = archive(witness["saved_model"])
        W, b = model[cid + "_W"], model[cid + "_b"]
        saved = archive(witness["witness"])
        Q = saved["Q"]
        result = bound_one(X, y, W, b, Q, denominator, penalty, deadline)
        result.update(key=key, candidate_id=cid, penalty_dyadic=witness["penalty_dyadic"],
            bound_meets_target=int(result["gap_upper_grid"]) * target.denominator <= SCALE * target.numerator,
            wall_seconds=time.perf_counter() - before)
        results.append(result)
        model.close()
        saved.close()
        print(json.dumps({"key": key, "gap_upper_display": result["gap_upper_display"],
                          "meets_target": result["bound_meets_target"],
                          "wall_seconds": result["wall_seconds"]}), flush=True)
    result = {"schema": "exact_frozen_ce_dual_gap_v1", "execution_complete": True,
        "plan_sha256": expected, "witnesses_sha256": witness_sha,
        "fractional_bits": BITS, "series_terms": TERMS, "head_count": 12,
        "target_rational": contract["gap_target_rational"], "rows": results,
        "all_heads_meet_target": all(row["bound_meets_target"] for row in results),
        "maximum_gap_upper_display": max(row["gap_upper_display"] for row in results),
        "validation_or_test_arrays_read": 0, "gradient_updates": 0,
        "model_parameters_modified": False, "production_admission": False,
        "wall_seconds": time.perf_counter() - START,
        "cpu_seconds": time.process_time() - CPU_START}
    pin = publish(root / "CERTIFIED_GAPS.json", result)
    print(json.dumps({"execution_complete": True, "result": pin,
        "all_heads_meet_target": result["all_heads_meet_target"],
        "maximum_gap_upper_display": result["maximum_gap_upper_display"],
        "wall_seconds": time.perf_counter() - START}), flush=True)


if __name__ == "__main__":
    root, expected, witness_sha = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
    try:
        run(root, expected, witness_sha)
    except BaseException as error:
        publish(root / "VERIFY_FAILURE.json", {"error": repr(error), "no_automatic_retry": True})
        raise
