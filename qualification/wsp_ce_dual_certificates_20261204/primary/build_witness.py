"""Construct exactly feasible dual witnesses for already saved CE heads."""
import time
START = time.perf_counter()
import io
import json
from pathlib import Path
import sys
from io_contract import array, archive, checked_json, plan, publish
import numpy as np


def feasible_integers(probability, labels, denominator):
    scaled = probability * denominator
    Q = np.floor(scaled).astype(np.int64)
    fractional = scaled - Q
    negative_row_repairs = 0
    for i in range(len(Q)):
        remaining = denominator - sum(int(x) for x in Q[i])
        assert abs(remaining) <= Q.shape[1] + 2
        if remaining >= 0:
            order = np.argsort(-fractional[i], kind="stable")
            for j in range(remaining):
                Q[i, order[j % len(order)]] += 1
        else:
            negative_row_repairs += 1
            order = [int(k) for k in np.argsort(fractional[i], kind="stable") if Q[i, k] > 0]
            assert len(order) >= -remaining
            for k in order[:-remaining]:
                Q[i, k] -= 1
    totals = [sum(int(x) for x in Q[:, k]) for k in range(Q.shape[1])]
    target = [int(x) * denominator for x in np.bincount(labels, minlength=Q.shape[1])]
    excess = [a - b for a, b in zip(totals, target)]
    transfers = 0
    initial_l1 = sum(abs(x) for x in excess)
    while any(x != 0 for x in excess):
        assert transfers < 50000 and sum(excess) == 0
        source = next(k for k, value in enumerate(excess) if value > 0)
        destination = next(k for k, value in enumerate(excess) if value < 0)
        # This choice seeks a tight witness but is not trusted by verification.
        capacity = np.minimum(Q[:, source], Q[:, destination] + 1)
        row = int(capacity.argmax())
        amount = min(excess[source], -excess[destination], int(Q[row, source]))
        assert amount > 0
        Q[row, source] -= amount
        Q[row, destination] += amount
        excess[source] -= amount
        excess[destination] += amount
        transfers += 1
    assert all(sum(int(x) for x in row) == denominator for row in Q)
    assert [sum(int(x) for x in Q[:, k]) for k in range(Q.shape[1])] == target
    assert np.all(Q >= 0)
    return Q, {"transfers": transfers, "initial_column_l1_integer_residual": initial_l1,
               "negative_row_rounding_repairs": negative_row_repairs,
               "maximum_probability_change_display": float(np.max(np.abs(Q / denominator - probability)))}


def run(root, expected):
    contract = plan(root, expected)
    seal = checked_json(contract["prior_v2_selection_seal"])
    fitted = checked_json(seal["fit_report"])
    inputs = checked_json(seal["fit_inputs"])
    fit_rows = {row["key"]: row for row in fitted["rows"]}
    input_rows = {row["key"]: row for row in inputs["rows"]}
    selections = {row["key"]: row for row in seal["selected"] if row["role"] == "primary"}
    keys = [f"{seed}/{arm}/native" for seed in contract["seeds"] for arm in contract["arms"]]
    assert len(keys) == 12
    output = root / "witness_arrays"
    output.mkdir(mode=0o700)
    witnesses = []
    for key in keys:
        assert time.perf_counter() - START < contract["build_wall_cap_seconds"]
        selected, row, source = selections[key], fit_rows[key], input_rows[key]
        cid = selected["candidate_id"]
        assert cid == row["primary_fixed_v1_selection"]
        assert selected["candidate_arrays"] == row["candidate_arrays"]
        chosen = next(candidate for candidate in row["candidates"] if candidate["id"] == cid)
        penalty = float(chosen["parameter"])
        numerator, denominator = penalty.as_integer_ratio()
        assert numerator > 0
        X, y = array(source["fit_features"]), array(source["fit_labels"])
        assert X.shape == (1845, source["dimension"]) and X.dtype == np.float64
        assert y.shape == (1845,) and np.all((y >= 0) & (y < 12))
        saved = archive(selected["candidate_arrays"])
        W, b = saved[cid + "_W"], saved[cid + "_b"]
        assert W.dtype == b.dtype == np.float64 and W.shape == (X.shape[1], 12) and b.shape == (12,)
        z = X @ W + b
        shifted = z - z.max(1, keepdims=True)
        p = np.exp(shifted)
        p /= p.sum(1, keepdims=True)
        assert np.isfinite(p).all()
        Q, construction = feasible_integers(p, y, contract["dual_denominator"])
        buffer = io.BytesIO()
        np.savez(buffer, Q=Q)
        pin = publish(output / (key.replace("/", "__") + ".npz"), buffer.getvalue(), binary=True)
        saved.close()
        witnesses.append({"key": key, "candidate_id": cid, "dimension": X.shape[1],
            "penalty_dyadic": [str(numerator), str(denominator)],
            "features": source["fit_features"], "labels": source["fit_labels"],
            "saved_model": selected["candidate_arrays"], "witness": pin,
            "construction": construction})
    result = {"schema": "frozen_ce_exact_dual_witnesses_v1", "plan_sha256": expected,
        "witnesses": witnesses, "dual_denominator": contract["dual_denominator"],
        "head_count": len(witnesses), "training_affine_applications": len(witnesses),
        "encoder_calls": 0, "gradient_updates": 0, "validation_or_test_arrays_read": 0,
        "primal_model_parameters_modified": False, "fresh_blind_claimed": False,
        "wall_seconds": time.perf_counter() - START}
    pin = publish(root / "WITNESSES.json", result)
    print(json.dumps({"passed": True, "witnesses": pin, "heads": len(witnesses),
                      "wall_seconds": time.perf_counter() - START}), flush=True)


if __name__ == "__main__":
    root, expected = Path(sys.argv[1]), sys.argv[2]
    try:
        run(root, expected)
    except BaseException as error:
        publish(root / "BUILD_FAILURE.json", {"error": repr(error), "no_automatic_retry": True})
        raise
