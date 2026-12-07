"""Exact integer/rational diagnostics for a declared Q24 affine objective.

This checks a numerical relation on supplied bytes; it does not authenticate
data provenance, actual execution, useful outcomes, or an authority grant.
"""
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import sys
import time

Q = 1 << 24

def scalar(value):
    try:
        approximate = float(value)
    except OverflowError:
        approximate = None
    if approximate is not None and not math.isfinite(approximate):
        approximate = None
    return {"numerator": str(value.numerator), "denominator": str(value.denominator),
            "approximate": approximate}

def trunc_div(numerator, denominator):
    return numerator // denominator if numerator >= 0 else -((-numerator) // denominator)

def check(source, parent, candidate, native, *, artifact_relation="native_successor"):
    started = time.perf_counter_ns()
    d, k = source["input_width"], source["action_width"]
    assert type(d) is int and type(k) is int
    assert 1 <= d <= 4096 and 1 <= k <= 16 and 1 <= len(source["train"]) <= 256
    assert type(source["ridge"]) in (int, float) and math.isfinite(source["ridge"])
    ridge = Fraction.from_float(float(source["ridge"]))
    assert 0 < ridge <= 1_000_000
    for artifact in [parent, candidate]:
        assert type(artifact["generation"]) is int and 1 <= artifact["generation"] < 2**64
        assert artifact["input_width"] == d and artifact["action_width"] == k
        assert len(artifact["weights_q24"]) == (k + 2) * d
        assert len(artifact["bias_q24"]) == k + 2
        assert all(type(x) is int and abs(x) <= 8 * Q for x in
                   artifact["weights_q24"] + artifact["bias_q24"])
    assert parent["weights_q24"][:k*d] == source["parent_action_weights_q24"]
    assert parent["bias_q24"][:k] == source["parent_action_bias_q24"]
    assert candidate["weights_q24"][k*d:] == parent["weights_q24"][k*d:]
    assert candidate["bias_q24"][k:] == parent["bias_q24"][k:]
    assert candidate["abstain_threshold_q24"] == parent["abstain_threshold_q24"]
    if artifact_relation == "native_successor":
        assert candidate["generation"] == parent["generation"] + 1
    elif artifact_relation == "standalone_parameter_readback":
        # A separately constructed, actually evaluated head has no successor or
        # ModelUpdate lineage. This explicit mode certifies only its numbers.
        assert candidate["generation"] == parent["generation"]
    else:
        raise AssertionError("unknown numerical artifact relation")
    assert candidate["cell_id"] == parent["cell_id"]
    assert candidate["encoder_digest"] == parent["encoder_digest"]
    for split in ["train", "validation"]:
        assert 1 <= len(source[split]) <= 256
        for row in source[split]:
            assert type(row["action"]) is int
            assert len(row["features_q24"]) == d and 0 <= row["action"] < k
            assert all(type(x) is int and abs(x) <= 8 * Q for x in row["features_q24"])
        for name, artifact in [("parent", parent), ("candidate", candidate)]:
            scores = []
            for row in source[split]:
                full = [trunc_div(sum(x*w for x,w in zip(row["features_q24"],
                    artifact["weights_q24"][r*d:(r+1)*d])) + artifact["bias_q24"][r]*Q, Q)
                    for r in range(k+2)]
                assert all(abs(value) <= 8*Q for value in full), "native output range refusal"
                assert full[-1] >= 0, "native negative uncertainty refusal"
                scores.append(full[:k])
            assert all(type(value) is int for row in native[name+"_"+split] for value in row)
            assert scores == native[name + "_" + split], (name, split, "integer kernel mismatch")
    z = [row["features_q24"] + [Q] for row in source["train"]]
    a, b = ridge.numerator, ridge.denominator
    error_sum = prior_error_sum = delta_sum = residual_square_sum = 0
    for r in range(k):
        coefficients = candidate["weights_q24"][r*d:(r+1)*d] + [candidate["bias_q24"][r]]
        prior = parent["weights_q24"][r*d:(r+1)*d] + [parent["bias_q24"][r]]
        delta = [v-u for v,u in zip(coefficients, prior)]
        errors = []
        for row, features in zip(source["train"], z):
            target = Q*Q if row["action"] == r else 0
            error = sum(x*w for x,w in zip(features, coefficients)) - target
            original = sum(x*w for x,w in zip(features, prior)) - target
            errors.append(error); error_sum += error*error; prior_error_sum += original*original
        delta_sum += sum(x*x for x in delta)
        for j, change in enumerate(delta):
            residual_numerator = b*sum(features[j]*error for features,error in zip(z,errors)) + a*change*Q*Q
            residual_square_sum += residual_numerator*residual_numerator
    objective = Fraction(b*error_sum + a*Q*Q*delta_sum, b*Q**4)
    prior_objective = Fraction(prior_error_sum, Q**4)
    gap_bound = Fraction(residual_square_sum, a*b*Q**6)
    return {"scope":"exact declared affine objective, not provenance or usefulness",
            "artifact_relation":artifact_relation,
            "model_update_lineage_verified":False,
            "objective":scalar(objective), "parent_objective":scalar(prior_objective),
            "improvement":scalar(prior_objective-objective),
            "objective_gap_upper_bound":scalar(gap_bound),
            "optimum_lower_bound":scalar(max(Fraction(0),objective-gap_bound)),
            "absolute_gap_le_one_millionth":gap_bound <= Fraction(1,1_000_000),
            "integer_kernel_all_rows_equal":True, "full_head_output_bounds_checked":True,
            "elapsed_ns":time.perf_counter_ns()-started}

def main():
    root = Path(sys.argv[1]); paths = [root / x for x in ["INPUT.json","PARENT.json","CANDIDATE.json","RESULT.json"]]
    data = [path.read_bytes() for path in paths]
    result = check(*[json.loads(raw) for raw in data])
    result["input_sha256s"] = {path.name:hashlib.sha256(raw).hexdigest() for path,raw in zip(paths,data)}
    with open(root / "EXACT_RELATION.json", "x") as stream:
        json.dump(result,stream,indent=2,allow_nan=False);stream.write("\n")
    print(json.dumps(result,allow_nan=False))

if __name__ == "__main__":
    main()
