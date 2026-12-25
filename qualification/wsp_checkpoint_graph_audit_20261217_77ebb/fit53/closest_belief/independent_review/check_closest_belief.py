"""Independent exact verification of one frozen closest-Belief QP artifact.

No SciPy, optimizer, Actor, neural forward, test worlds or random source is
imported. Cached binary64 coefficients are treated as exact real rationals.
"""
import argparse
from collections import Counter
from fractions import Fraction as F
import gzip
import hashlib
import io
import json
from pathlib import Path

import numpy as np

PINS = {
    "CLOSEST_BELIEF_PROTOCOL_FROZEN.json": "71315961a0d09dbb4e700d198e01eaa793d10bb182ca88950303965cd268cf6a",
    "src/solve_closest_belief.py": "787762eb097101d08907fd3d8a398105fa23892f07777543c2948a1cd18a385b",
    "closest_belief_v1/RESULT.json": "52f348ccfc7d5b936c95ad8d564ce0ebbac552219b956ea9b0858f1c206705a4",
    "closest_belief_v1/QP_OUTPUT.npz": "b50bdf2f1c7588f30e60468a408dc7ddb6a7274e9ecdc58de9c3e55ae5f7a987",
    "singleton_safe_signs_v1/GROUPS_PRIVATE.json": "ab2a84c6216fec822022a13a79b68b85e8c53658065bcc2f17d1f8898b601a2f",
    "diagnostics_v1/DESIGN_REPRESENTATIONS.npz": "070c323ee8fe7afcd1d3bbfb664ffb5fb46a5d4aa1fdc81875d87ab876b99235",
    "diagnostics_v1/STATE_METADATA.json": "0917885c74ff40fdb5b456d2212f06b3f35141f94b43d965b87595a6ebf26bb7",
    "results/design33/REPRESENTATION_GROUPS.json": "d3a0dce7c6a4e06856c7574bf94e65fc3c48e5988c527212329e73f768c847f5",
}

def sha(data):
    return hashlib.sha256(data).hexdigest()

def exact(value):
    return F.from_float(float(value))

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    records = {}
    raw_inputs = {}
    def read(name, pin):
        if name in raw_inputs:
            assert records[name]["sha256"] == pin
            return raw_inputs[name]
        raw = (args.input_root/name).read_bytes()
        assert sha(raw) == pin, name
        records[name] = {"sha256":pin,"bytes":len(raw)}
        raw_inputs[name] = raw
        return raw
    for name,pin in PINS.items():
        read(name,pin)
    protocol = json.loads(raw_inputs["CLOSEST_BELIEF_PROTOCOL_FROZEN.json"])
    assert protocol["source_sha256"] == PINS["src/solve_closest_belief.py"]
    for name,pin in protocol["input_and_code_pins"].items():
        read(name,pin)
    result = json.loads(raw_inputs["closest_belief_v1/RESULT.json"])
    parent = json.loads(gzip.decompress(raw_inputs["private/source/private/fit_53_A.json.gz"]))
    with np.load(io.BytesIO(raw_inputs["closest_belief_v1/QP_OUTPUT.npz"]),allow_pickle=False) as z:
        assert set(z.files) == {"belief","parent_belief","initial","multipliers"}
        b_np = z["belief"].copy()
        c_np = z["parent_belief"].copy()
        initial = z["initial"].copy()
        mult = z["multipliers"].copy()
    assert b_np.shape == c_np.shape == initial.shape == (49,)
    assert mult.shape == (5290,)
    for arr in (b_np,c_np,initial,mult):
        assert arr.dtype == np.float64 and np.isfinite(arr).all()
    original_center = np.asarray(parent["network"]["w2"][3]+[parent["network"]["b2"][3]],dtype=np.float64)
    assert original_center.tobytes() == c_np.tobytes()
    A = np.load(io.BytesIO(raw_inputs["singleton_safe_signs_v1/SINGLETON_SAFE_SIGNED_H.npy"]),allow_pickle=False)
    assert A.dtype == np.float64 and A.shape == (5290,49) and np.isfinite(A).all()
    b = tuple(map(exact,b_np))
    c = tuple(map(exact,c_np))
    lam = tuple(max(F(0),exact(v)) for v in mult)
    target = F(protocol["minimum_signed_logit"])
    score_margin = F(protocol["score_margin"])
    robust = F(protocol["solver_robustness_margin"])
    radius = F(protocol["head_radius"])
    assert radius == 4 and target == 4*score_margin and score_margin>0

    values = []
    g = [F(0)]*49
    for row,y in zip(A,lam):
        row_f = tuple(map(exact,row))
        values.append(sum((a*x for a,x in zip(row_f,b)),F(0)))
        if y:
            for j,a in enumerate(row_f):
                g[j] += y*a
    exact_min = min(values)
    assert exact_min >= target
    delta = tuple(x-y for x,y in zip(b,c))
    norm_sq = sum((x*x for x in delta),F(0))
    assert norm_sq <= radius*radius
    primal = norm_sq/2
    # Independent grouping: lambda^T t - c^T(A^T lambda) - ||A^T lambda||^2/2.
    dual = target*sum(lam,F(0)) - sum((x*y for x,y in zip(c,g)),F(0)) - sum((x*x for x in g),F(0))/2
    gap = primal-dual
    stationarity = sum(((x-y)**2 for x,y in zip(delta,g)),F(0))/2
    complementarity = sum((y*(value-target) for y,value in zip(lam,values)),F(0))
    assert gap == stationarity+complementarity
    assert gap>=0 and stationarity>=0 and complementarity>=0
    reported = result["exact_dual_bound"]
    assert dual == F(reported["dual_lower_bound_exact"])
    assert primal == F(reported["primal_objective_exact"])
    assert gap == F(reported["optimality_gap_upper_bound_exact"])
    assert norm_sq == F(result["exact_norm"]["squared_norm_exact"])
    assert exact_min == F(result["exact_minimum_signed_logit"])
    assert result["passed"] is True
    distance_upper = F(2437,10**9)  # 0.000002437, rounded upward and checked exactly.
    assert distance_upper**2 >= 2*gap
    # For x>=0, tanh(x)>=x-x^3/3, since tanh(x)<=x.
    x = target/2
    tanh_lower = x-x*x*x/3
    assert tanh_lower>score_margin

    groups_doc = json.loads(raw_inputs["results/design33/REPRESENTATION_GROUPS.json"])
    meta = json.loads(raw_inputs["diagnostics_v1/STATE_METADATA.json"])
    row_names = json.loads(raw_inputs["singleton_safe_signs_v1/GROUPS_PRIVATE.json"])
    with np.load(io.BytesIO(raw_inputs["diagnostics_v1/DESIGN_REPRESENTATIONS.npz"]),allow_pickle=False) as z:
        H = z["hidden49"]
        masks = z["masks"]
    assert H.shape == (len(meta),49) and masks.shape == (len(meta),6)
    first = {}
    indices = {}
    for i,m in enumerate(meta):
        first.setdefault(m["old_group"],i)
        indices.setdefault(m["old_group"],[]).append(i)
    selected = [g for g in groups_doc["groups"] if len(g["joint_safe"])==1 and g["joint_safe"][0] in (4,5)]
    assert len(selected)==len(row_names)==len(A)==5290
    checked_members = 0
    required_actions = Counter()
    for row,group,name in zip(A,selected,row_names):
        group_id = group["group"]
        action = group["joint_safe"][0]
        assert name == {"group":group_id,"required_action":action}
        sign = -1 if action==4 else 1
        i0 = first[group_id]
        assert row.tobytes() == (sign*H[i0]).tobytes()
        shared = None
        for i in indices[group_id]:
            assert H[i].tobytes()==H[i0].tobytes()
            assert masks[i].tobytes()==masks[i0].tobytes()
            assert bool(masks[i,0]) and bool(masks[i,action])
            safe = set(meta[i]["safe"])
            shared = safe if shared is None else shared & safe
            checked_members += 1
        assert shared=={action}
        required_actions[action] += 1
    phase_counts = dict(Counter(m["phase"] for m in meta))
    assert set(phase_counts).issubset({"old","train","validation"})

    output = {
        "schema":"closest-belief-independent-exact-verification.v1",
        "status":"PASS",
        "checker_sha256":sha(Path(__file__).read_bytes()),
        "inputs":records,
        "parent_center_exact_bytes_match":True,
        "matrix_shape":[5290,49],
        "nonzero_dual_multipliers":sum(y!=0 for y in lam),
        "negative_raw_multipliers":int(np.count_nonzero(mult<0)),
        "all_declared_margin_constraints_exactly_feasible":True,
        "target_exact":str(target),
        "minimum_signed_logit_exact":str(exact_min),
        "original_target_min_slack_exact":str(exact_min-target),
        "tightened_target_min_slack_exact":str(exact_min-target-robust),
        "primal_exact":str(primal),
        "dual_lower_bound_exact":str(dual),
        "gap_exact":str(gap),
        "gap_float_for_display":float(gap),
        "gap_decomposition":{
            "half_squared_stationarity_residual_exact":str(stationarity),
            "complementarity_exact":str(complementarity),
            "identity_exact":True},
        "head_delta_squared_norm_exact":str(norm_sq),
        "remaining_joint196_Q_budget_squared_exact":str(radius*radius-norm_sq),
        "unique_fixed_margin_QP_minimizer_distance_upper_exact":str(distance_upper),
        "tanh_score_lower_bound_from_polynomial_exact":str(tanh_lower),
        "minimum_declared_score_margin_exact":str(score_margin),
        "row_scope":{
            "groups":len(selected),"member_states_checked":checked_members,
            "required_action_counts":dict(required_actions),
            "cached_phase_counts":phase_counts,
            "signed_H_exact_byte_mapping":True,
            "same_group_hidden_and_legal_masks_identical":True,
            "STOP_and_required_terminal_legal_for_each_member":True,
            "metadata_common_safe_intersection_singleton":True,
            "safe_sets_recomputed_from_worlds":False},
        "qualifications":[
            "The bound and near-optimality concern the fixed positive-margin QP Ab>=4*score_margin.",
            "Strict sign Ab>0 is necessary for singleton terminal selection against legal lower-ID STOP; the declared positive margin is a stronger sufficient design condition.",
            "Cached binary64 H and coefficients are exact real rationals here; no end-to-end floating-point forward or argmax certification.",
            "Singleton all-state necessary signs do not establish continuation-Q feasibility, complete policy safety, calibration or NDU quality.",
            "The common-safe sets are reused from pinned design metadata, not recomputed from worlds.",
            "The norm concerns the 49 edited Belief coordinates within the fixed 196-head family, with the declared upstream charge-column deletion held fixed."
        ],
        "scope":{
            "Actor_calls":0,"optimizer_calls":0,"new_seed_draws":0,
            "original32test_read":False,"new_worlds_read":False,
            "model_weights_written":False,"new_quality_measurement":False}
    }
    args.output.parent.mkdir(parents=True,exist_ok=True)
    with args.output.open("x") as f:
        json.dump(output,f,sort_keys=True,indent=2)
        f.write("\n")
    print(json.dumps({"status":"PASS","gap":float(gap),"source_matrix_rows":len(A),
                      "member_states_checked":checked_members,"nonzero_duals":sum(y!=0 for y in lam),
                      "distance_to_unique_QP_optimizer_upper":float(distance_upper),
                      "output_sha256":sha(args.output.read_bytes())},sort_keys=True))

if __name__=="__main__":
    main()
