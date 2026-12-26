"""Frozen artificial cases with independent analytic expectations. Zero model calls."""
import copy
from fractions import Fraction as F
import exact_metrics as M
import exact_learning as L
import fixed_schedule as S

Q = 1 << 24

def check(value, message):
    if not value:
        raise AssertionError(message)

def fixture(role="V1", counts=None, offset=0):
    subjects = list(range(1, 10 if role == "E" else 4))
    counts = counts or [16] * (2 * len(subjects))
    ids, labels, predictions = [], [], []
    for group, (subject, target) in enumerate((s, y) for s in subjects for y in (0, 1)):
        for _ in range(counts[group]):
            key = ("test:" if role == "E" else "train:") + str(offset + 2 * len(ids)).zfill(5)
            ids.append(key)
            labels.append({"id": key, "subject": subject, "target": target,
                           "original_label": 2 if target else 3})
            predictions.append({"id": key, "reader_score_q24": target * Q,
                                "committed_score_q24": target * Q})
    return {"role": role, "expected_ids": ids, "expected_subjects": subjects,
            "labels": labels, "predictions": predictions}

def set_scores(data, fn):
    for i, (label, pred) in enumerate(zip(data["labels"], data["predictions"])):
        value = fn(i, label)
        pred["reader_score_q24"] = value
        pred["committed_score_q24"] = value
    return data

def measure(data):
    return M.measure(**data)

def rejection(fn):
    try:
        fn()
    except (M.InvalidEvidence, ValueError) as exc:
        return {"rejected": True, "type": type(exc).__name__, "message": str(exc)}
    raise AssertionError("expected rejection")

def threshold_boundary():
    candidate = fixture()
    c = measure(candidate)
    rows = []
    for offset, expected in ((-1, "NUMERIC_REJECT"), (0, "NUMERIC_REJECT"), (1, "NUMERIC_ADMISSIBLE")):
        parent = set_scores(fixture(), lambda i, r: Q if r["target"] else Q // 16 + offset)
        p = measure(parent)
        decision = M.numeric_selection(p, c)
        check(decision["status"] == expected, "strict 1/512 boundary")
        if offset == 0:
            check(p.brier == F(1, 512), "analytic exact boundary")
        rows.append({"offset_lsb": offset, "parent": parent, "metric": p.to_json(),
                     "expected": expected, "actual": decision})
    return {"candidate": candidate, "rows": rows}

def accuracy_boundary():
    parent = set_scores(fixture(counts=[25] * 6), lambda i, r: Q // 2 if r["target"] else Q // 2 - 1)
    p = measure(parent)
    negative = [i for i, r in enumerate(parent["labels"]) if r["target"] == 0]
    rows = []
    for wrong_count, expected in ((3, "NUMERIC_ADMISSIBLE"), (4, "NUMERIC_REJECT")):
        chosen = set(negative[:wrong_count])
        candidate = set_scores(fixture(counts=[25] * 6),
                               lambda i, r: Q // 2 if i in chosen else r["target"] * Q)
        c = measure(candidate)
        result = M.numeric_selection(p, c)
        check(result["status"] == expected, "inclusive 1/50 balanced accuracy drop")
        check(p.balanced_accuracy - c.balanced_accuracy == F(wrong_count, 150), "analytic BA")
        check(p.brier - c.brier > F(1, 512), "Brier independently passes")
        rows.append({"candidate": candidate, "metric": c.to_json(), "actual": result, "expected": expected})
    return {"parent": parent, "metric": p.to_json(), "rows": rows}

def macro_weighting():
    data = set_scores(fixture(counts=[16, 32, 32, 32, 32, 32]),
                      lambda i, r: Q if r["subject"] == 1 and r["target"] == 0 else r["target"] * Q)
    result = measure(data)
    check(result.brier == F(1, 6) and result.balanced_accuracy == F(5, 6), "equal subject/class weights")
    check(result.brier != F(16, 176), "not pooled window score")
    reordered = copy.deepcopy(data)
    reordered["predictions"].reverse()
    reordered["labels"].reverse()
    check(measure(reordered) == result, "join by frozen ID, not input order")
    return {"input": data, "expected_brier": F(1, 6), "expected_accuracy": F(5, 6),
            "pooled_brier_not_used": F(1, 11), "result": result.to_json(), "reordered_equal": True}

def malformed_evidence():
    base = fixture()
    variants = []
    def add(name, change):
        data = copy.deepcopy(base)
        change(data)
        variants.append({"name": name, "input": data, "actual": rejection(lambda: measure(data))})
    add("missing_prediction", lambda d: d["predictions"].pop())
    add("duplicate_prediction", lambda d: d["predictions"].__setitem__(0, dict(d["predictions"][1])))
    add("foreign_window", lambda d: d["predictions"][0].__setitem__("id", "train:99998"))
    add("float_score", lambda d: d["predictions"][0].__setitem__("reader_score_q24", 0.0))
    add("boolean_target", lambda d: d["labels"][0].__setitem__("target", False))
    add("wrong_class_mapping", lambda d: d["labels"][0].__setitem__("original_label", 2))
    add("changed_commit", lambda d: d["predictions"][0].__setitem__("committed_score_q24", 1))
    add("odd_frozen_row", lambda d: d["expected_ids"].__setitem__(0, "train:00001"))
    add("unexpected_subject", lambda d: d["labels"][0].__setitem__("subject", 30))
    add("boolean_subject", lambda d: d["labels"][0].__setitem__("subject", True))
    add("hidden_schema_field", lambda d: d["predictions"][0].__setitem__("repaired", True))
    add("negative_score", lambda d: d["predictions"][0].__setitem__("reader_score_q24", -1))
    check(len(variants) == 12, "twelve predetermined rejections")
    return {"cases": variants, "expected_rejections": 12}

def e_states():
    base = set_scores(fixture("E"), lambda i, r: Q // 2)
    first = set_scores(fixture("E"), lambda i, r: 3 * Q // 4 if r["target"] else Q // 4)
    second = fixture("E")
    return (base, first, second), tuple(measure(x) for x in (base, first, second))

def complete_e_denominator():
    inputs, states = e_states()
    result = M.complete_seed_chain_gains({s: states for s in M.SEEDS})
    check(result["status"] == "COMPLETE_DESCRIPTIVE" and result["complete_seeds"] == 8, "eight chains")
    check(result["mean_gain01"] == M.ratio(F(3, 16)) and result["mean_gain12"] == M.ratio(F(1, 16)),
          "analytic paired improvements")
    return {"artificial_inputs": inputs, "expected_mean_gains": [F(3, 16), F(1, 16)], "actual": result}

def incomplete_e_denominator():
    _, states = e_states()
    rows = {s: states for s in M.SEEDS}
    rows[M.SEEDS[-1]] = None
    result = M.complete_seed_chain_gains(rows)
    check(result["status"] == "INCOMPLETE" and result["complete_seeds"] == 7, "failure stays planned")
    check(result["planned_seeds"] == 8 and result["mean_gain01"] is None and result["mean_gain12"] is None,
          "no survivor mean")
    missing_key = dict(rows)
    del missing_key[M.SEEDS[-1]]
    reject = rejection(lambda: M.complete_seed_chain_gains(missing_key))
    return {"missing_seed": M.SEEDS[-1], "actual": result, "missing_key": reject}

def identity_and_e_separation():
    original = measure(fixture())
    other = measure(fixture(offset=10000))
    wrong_set = rejection(lambda: M.numeric_selection(original, other))
    _, states = e_states()
    e_selection = rejection(lambda: M.numeric_selection(states[0], states[1]))
    other_e = measure(fixture("E", offset=10000))
    rows = {s: states for s in M.SEEDS}
    rows[M.SEEDS[-1]] = (other_e, other_e, other_e)
    changed_e = rejection(lambda: M.complete_seed_chain_gains(rows))
    return {"wrong_validation_set": wrong_set, "E_used_for_selection": e_selection, "changed_E": changed_e}

def lattice_projection():
    values = [F() for _ in range(24)] + [F(2)]
    values[:8] = [F(1, 2 * Q), F(3, 2 * Q), F(5, 2 * Q),
                  F(-1, 2 * Q), F(-3, 2 * Q), F(-5, 2 * Q), F(2), F(-2)]
    expected = [0, 2, 2, 0, -2, -2, Q, -Q] + [0] * 16 + [3 * Q // 4]
    result = L.project(values)
    from_float = L.project_float64([float(x) for x in values])
    check(result == expected and from_float == expected, "ties-to-even and bounded grid")
    invalid = [0.0] * 24 + [float("nan")]
    reject = rejection(lambda: L.project_float64(invalid))
    return {"input": values, "expected": expected, "actual": result, "float64_actual": from_float,
            "NaN_rejected": reject}

def geometric_weights():
    return [Q // (1 + (8 * (i - j)) // 5) for i in range(16) for j in range(i + 1)]

def exact_affine_feature():
    x, w = [[8] * 12 for _ in range(16)], geometric_weights()
    result = L.exact_phi_from_retained_weights(x, w)
    expected = [F(4, Q)] * 24 + [F(1)]
    check(result == expected, "constant input convex weighted mean")
    return {"x": x, "weights": w, "expected": expected, "actual": result}

def last_row_double_round():
    x, w = [[0] * 12 for _ in range(15)] + [[4] * 12], geometric_weights()
    result = L.last_row_credit_from_retained_weights(x, w)
    expected = [0] * 12 + [2] * 12 + [Q]
    check(result == expected, "RNE(mu)/2 then RNE differs from one rounded division")
    exact_mu = F(4 * Q, sum(w[-16:]))
    check(round(exact_mu) == 1 and round(exact_mu / 2) == 1, "independent Fraction witness")
    check(round(F(round(exact_mu), 2)) == 0, "independent nested RNE")
    return {"x": x, "weights": w, "exact_mu_q24_units": exact_mu,
            "wrong_single_round": 1, "expected": expected, "actual": result}

def shuffled_dual_provenance():
    rows = [
        {"id": "artificial:" + str(i), "score_q24": (i + 1) * Q // 32,
         "target": i % 2, "phi_q24": [i - 8] * 24 + [Q]}
        for i in range(16)
    ]
    result = L.shifted_credit(rows)
    for i, row in enumerate(result):
        j = (i + 1) % 16
        check(row["residual_source_id"] == rows[i]["id"] and row["credit_source_id"] == rows[j]["id"],
              "two actual source identities")
        check(row["score_q24"] == rows[i]["score_q24"] and row["target"] == rows[i]["target"],
              "residual never shuffled")
        check(row["phi_q24"] == rows[j]["phi_q24"], "fixed +1 credit shift")
    return {"input": rows, "actual": result, "opposite_class_pairs_descriptive": 16}

def two_sided_analytic_step():
    theta = [0] * 24 + [Q // 2]
    direction = [1] * 25
    plus, minus = L.two_sided_points(theta, direction)
    outputs = []
    for target, expected_sign in ((1, 1), (0, -1)):
        plus_scores, minus_scores = [plus[-1]] * 16, [minus[-1]] * 16
        lp = L.half_squared_objective(plus_scores, [target] * 16, plus, theta)
        lm = L.half_squared_objective(minus_scores, [target] * 16, minus, theta)
        check(lp - lm == F(-expected_sign, 128), "symmetric regularizer cancels")
        result = L.two_sided_update(theta, direction, lp, lm)
        expected = [expected_sign * Q // 16] * 24 + [Q // 2 + expected_sign * Q // 16]
        check(result == expected, "eta/c exact step both signs")
        outputs.append({"target": target, "artificial_plus_scores": plus_scores,
                        "artificial_minus_scores": minus_scores, "plus_loss": lp, "minus_loss": lm,
                        "expected": expected, "actual": result})
    return {"theta": theta, "direction": direction, "plus": plus, "minus": minus, "rows": outputs,
            "real_reader_calls": 0}

def boundary_asymmetry():
    theta = [Q] * 24 + [3 * Q // 4]
    plus, minus = L.two_sided_points(theta, [1] * 25)
    check(plus == theta, "positive side clipped at bounds")
    check(minus == [x - Q // 128 for x in theta], "negative side inside")
    check(any(a + b != 2 * t for a, b, t in zip(plus, minus, theta)), "projection is asymmetric")
    return {"theta": theta, "plus": plus, "minus": minus, "unbiased_gradient_claim": False}

def fixed_random_streams():
    snapshots = [S.schedule(seed) for seed in S.SEEDS]
    for result in snapshots:
        initial = result["initial"]
        check(all(abs(x) == Q // 2 for x in initial["query_q24"] + initial["key_q24"]), "QK endpoint")
        check(all(abs(x) == Q // 64 for x in initial["theta_q24"][:24]), "theta endpoint")
        check(initial["theta_q24"][-1] == Q // 2, "fixed bias")
        for generation in result["generations"]:
            check(all(sorted(p) == list(range(256)) for p in generation["permutations"]), "permutation")
            check(len(generation["two_sided_directions"]) == 2, "two epochs")
            for epoch in generation["two_sided_directions"]:
                check(len(epoch) == 16 and all(len(row) == 25 for row in epoch), "direction shape")
                check(all(x in (-1, 1) for row in epoch for x in row), "direction signs")
        check(S.initial_head(result["seed"]) == initial, "no shared mutable generator state")
    check(rejection(lambda: S.schedule(S.SEEDS[0] - 1))["rejected"], "no replacement seed")
    return {"full_schedules": snapshots, "scope": "fixed stream structure, not RNG quality or task performance"}

def malformed_learning_inputs():
    theta = [0] * 24 + [Q // 2]
    cases = [
        ("bad_theta", lambda: L.theta_values([0] * 25)),
        ("bad_direction", lambda: L.two_sided_points(theta, [True] * 25)),
        ("missing_score", lambda: L.half_squared_objective([0] * 15, [0] * 16, theta, theta)),
        ("float_target", lambda: L.half_squared_objective([0] * 16, [0.0] * 16, theta, theta)),
        ("zero_weight", lambda: L.exact_phi_from_retained_weights([[0] * 12 for _ in range(16)], [0] * 136)),
        ("large_coordinate", lambda: L.last_row_credit_from_retained_weights([[Q] * 12 for _ in range(16)], geometric_weights())),
    ]
    return {"cases": [{"name": name, "actual": rejection(fn)} for name, fn in cases],
            "expected_rejections": 6}

CASES = [
    ("strict_brier_boundary", threshold_boundary),
    ("inclusive_accuracy_boundary", accuracy_boundary),
    ("subject_class_macro_weighting", macro_weighting),
    ("malformed_evidence_12", malformed_evidence),
    ("complete_eight_seed_denominator", complete_e_denominator),
    ("incomplete_eight_seed_denominator", incomplete_e_denominator),
    ("evaluation_identity_and_E_separation", identity_and_e_separation),
    ("signed_lattice_ties_and_float64", lattice_projection),
    ("exact_affine_constant_feature", exact_affine_feature),
    ("last_row_two_roundings", last_row_double_round),
    ("shuffled_credit_dual_sources", shuffled_dual_provenance),
    ("two_sided_both_update_signs", two_sided_analytic_step),
    ("projected_two_sided_asymmetry", boundary_asymmetry),
    ("eight_frozen_random_streams", fixed_random_streams),
    ("malformed_learning_6", malformed_learning_inputs),
]
