"""Independent ledger/scoring arithmetic, plus explicitly shared-core replay."""

import importlib.util

import numpy as np

from check_confirmation_data import (COUNT, FEE, MASTER_SEED, METRICS, MODES,
                                     ROUTES, SEEDS, check_array_receipt,
                                     compare, read_json, require)

GENERATION_COST = np.asarray([5792, 8992, 13920, 10720, 13920], dtype=np.int64)
DYNAMIC_COST = np.asarray([5992, 9292, 14220, 11020, 14220], dtype=np.int64)
ORIGINAL_SCORE_ATOL = 2e-7
# Existing native_rollout.py cross-version profile, also recorded in live_v2/receipt.json.
# The initial tighter checker failure is retained in CHECKER_FIRST_FAILURE.json.
SCORE_ATOL = 2e-6
IMAGE_ATOL = 2e-6
EXPECTATION_ATOL = 2e-6
MAC_ROUNDING_ATOL = 0.01


def load_outputs(root):
    layouts = read_json(root / "ARRAY_LAYOUTS.json")
    require(layouts["seed_order"] == list(SEEDS) and layouts["mode_order"] == list(MODES)
            and layouts["route_code_order"] == [route or "STOP" for route in ROUTES], "Array axis declaration changed")
    exact = check_array_receipt(root / "exact_per_input.npz", layouts["exact"])
    actual = check_array_receipt(root / "actual_paths.npz", layouts["actual"])
    bootstrap = check_array_receipt(root / "bootstrap.npz", layouts["bootstrap"])["paired_mean_gap"]
    for name, arrays in (("exact", exact), ("actual", actual)):
        compare(arrays["official_tra_row_id"], np.arange(COUNT), name + " official IDs")
        compare(arrays["generator_seed"], SEEDS, name + " seed IDs")
        for metric in METRICS:
            require(arrays[metric].shape == (3, 2, COUNT) and np.isfinite(arrays[metric]).all(), name + " metric shape/finite")
    require(exact["route_probabilities"].shape == (3, 2, COUNT, 5), "Exact route probability shape")
    shapes = dict(route_code=(3, 2, COUNT), token=(3, 2, COUNT), image=(3, 2, COUNT, 64),
                  forced_stop=(3, 2, COUNT), trace_length=(3, 2, COUNT), wall_seconds=(3, 2, COUNT),
                  trace_token=(3, 2, COUNT, 2), trace_action=(3, 2, COUNT, 2),
                  trace_spent_before=(3, 2, COUNT, 2), trace_controller_macs=(3, 2, COUNT, 2),
                  trace_scores=(3, 2, COUNT, 2, 2), trace_scores_count=(3, 2, COUNT, 2))
    for name, shape in shapes.items():
        require(actual[name].shape == shape and np.isfinite(actual[name]).all(), "Actual trace shape/finite: " + name)
    for name in ("route_code", "token", "macs", "trace_length", "trace_token", "trace_action",
                 "trace_spent_before", "trace_controller_macs", "trace_scores_count"):
        require(np.issubdtype(actual[name].dtype, np.integer), "Actual discrete field is not integer: " + name)
    require(actual["forced_stop"].dtype == np.bool_, "Forced-stop field must be Boolean")
    require(((actual["route_code"] >= 0) & (actual["route_code"] < 5)).all()
            and ((actual["token"] >= 0) & (actual["token"] < 10)).all(), "Actual route/token range")
    require(((actual["image"] >= 0) & (actual["image"] <= 1)).all()
            and (actual["wall_seconds"] >= 0).all(), "Actual image/timing range")
    require(bootstrap.shape == (5000,) and np.isfinite(bootstrap).all(), "Bootstrap shape/finite")
    return exact, actual, bootstrap


def independent_metric_checks(data, exact, actual, choices):
    truth = data["clean_target"].astype(np.float64)
    weights = 1 + 3 * truth
    mse = (((actual["image"].astype(np.float64) - truth[None, None]) ** 2)
           * weights[None, None]).sum(-1) / weights.sum(-1)[None, None]
    correct = (actual["token"] == data["label"][None, None]).astype(np.float64)
    gain = correct * (1 - mse)
    errors = {
        "saved_pixel_score": compare(actual["pixel_error"], mse, "Independent actual pixel score", 1e-12),
        "saved_accuracy": compare(actual["accuracy"], correct, "Independent actual correctness"),
        "saved_joint_quality": compare(actual["quality"], gain, "Independent actual joint score", 1e-12),
        "actual_fee_identity": compare(actual["utility"], gain - FEE * actual["macs"], "Actual utility fee", 1e-12),
        "exact_fee_identity": compare(exact["utility"], exact["quality"] - FEE * exact["macs"], "Exact utility fee", 1e-12),
    }
    probability = exact["route_probabilities"]
    require(np.isfinite(probability).all() and (probability >= 0).all(), "Invalid exact route probability")
    errors["probability_mass"] = compare(probability.sum(-1), np.ones((3, 2, COUNT)), "Exact mass", 2e-6)
    for metric in ("quality", "accuracy", "pixel_error"):
        require((exact[metric] >= -2e-6).all() and (exact[metric] <= 1 + 2e-6).all(), "Exact quality range")
    require((exact["quality"] <= exact["accuracy"] + 2e-6).all(), "Joint score exceeds accuracy")
    require((exact["macs"] <= 18000).all() and (actual["macs"] <= 18000).all(), "Budget exceeded")
    costs = np.stack([DYNAMIC_COST, GENERATION_COST])
    expected_cost = np.einsum("smnr,mr->smn", probability, costs)
    errors["route_probability_cost"] = compare(exact["macs"], expected_cost, "Route-weighted exact cost", MAC_ROUNDING_ATOL)
    for i, seed in enumerate(SEEDS):
        selected = ROUTES.index(choices[str(seed)]["static_route"])
        for route in range(5):
            if route != selected:
                compare(probability[i, 1, :, route], np.zeros(COUNT), "Fixed static route support")
    compare(exact["paired_utility_gap"], exact["utility"][:, 0] - exact["utility"][:, 1], "Saved paired exact differences", 1e-12)
    return errors


def independent_trace_checks(actual, choices):
    checked = 0
    for seed_index, seed in enumerate(SEEDS):
        margin = choices[str(seed)]["policies"]["100"]["margin"]
        for mode in range(2):
            for row in range(actual["token"].shape[2]):
                key = (seed_index, mode, row)
                route = ROUTES[int(actual["route_code"][key])]
                if mode == 1:
                    require(route == choices[str(seed)]["static_route"], "Actual static route changed")
                actions = list(route) + ([""] if len(route) < 2 else [])
                require(int(actual["trace_length"][key]) == len(actions), "Trace length disagrees with route")
                require(bool(actual["forced_stop"][key]) == (len(route) == 2), "Forced-stop invariant")
                spent = 5792
                for step, action in enumerate(actions):
                    loc = key + (step,)
                    token = int(actual["trace_token"][loc])
                    require(0 <= token < 10, "Trace token range")
                    compare(actual["trace_spent_before"][loc], spent, "Per-step spent-before ledger")
                    compare(actual["trace_action"][loc], {"": 0, "T": 1, "I": 2}[action], "Route/action consistency")
                    control = (200 if step == 0 else 100) if mode == 0 else 0
                    compare(actual["trace_controller_macs"][loc], control, "Per-step control fee")
                    score_count = (2 if step == 0 else 1) if mode == 0 else 0
                    compare(actual["trace_scores_count"][loc], score_count, "Score count")
                    compare(actual["trace_scores"][loc][score_count:], np.zeros(2 - score_count), "Score padding")
                    if mode == 0:
                        scores = actual["trace_scores"][loc][:score_count]
                        available = ("T", "I") if step == 0 else (("I",) if route[0] == "T" else ("T",))
                        best = int(np.argmax(scores))
                        selected = available[best] if scores[best] > margin else ""
                        require(selected == action, "Independent score/margin/tie action mismatch")
                    cost = 3200 if action == "T" else 4928 if action == "I" else 0
                    reserve = 100 if mode == 0 and step == 0 and action else 0
                    require(spent + control + cost + reserve <= 18000, "Per-step reserved budget exceeded")
                    spent += control + cost
                    if action != "T":
                        after = (actual["trace_token"][key + (step + 1,)] if step + 1 < len(actions)
                                 else actual["token"][key])
                        compare(after, token, "I/STOP must preserve token")
                compare(actual["macs"][key], spent, "Final exact integer ledger")
                for step in range(len(actions), 2):
                    loc = key + (step,)
                    for field in ("trace_token", "trace_action", "trace_spent_before", "trace_controller_macs"):
                        compare(actual[field][loc], -1, "Absent trace sentinel")
                    compare(actual["trace_scores_count"][loc], 0, "Absent score count")
                    compare(actual["trace_scores"][loc], np.zeros(2), "Absent scores")
                checked += 1
    return dict(checked_paths=checked, ledger_integer_exact=True,
                decision_rule="Stored scores independently checked against fixed margin, legal actions and tie rule",
                token_invariant="I and STOP preserve current token; T may resample")


def load_frozen_core(root):
    specification = importlib.util.spec_from_file_location("confirmation_audit_frozen_core", root / "source/numpy_model.py")
    core = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(core)
    return core


def replay_all_paths(root, core, data, actual, choices):
    max_image = max_score = 0.0
    checked = 0
    score_calls = original_exceeded = stable_radius_calls = 0
    for si, seed in enumerate(SEEDS):
        weights = core.load_weights(root / f"old_bundle/run/training/seed_{seed}/joint.npz")
        policy = choices[str(seed)]["policies"]["100"]
        for mode in range(2):
            route = None if mode == 0 else choices[str(seed)]["static_route"]
            for row, visible in enumerate(data["x"]):
                rng = np.random.default_rng(np.random.SeedSequence([MASTER_SEED, seed, row, mode]))
                replay = core.rollout(weights, visible, policy, rng, static_route=route)
                key = (si, mode, row)
                compare(actual["route_code"][key], ROUTES.index(replay["route"]), "Shared-core replay route")
                compare(actual["token"][key], replay["token"], "Shared-core replay sampled token")
                compare(actual["macs"][key], replay["macs"], "Shared-core replay ledger")
                compare(actual["forced_stop"][key], replay["forced_stop"], "Shared-core replay terminal type")
                max_image = max(max_image, compare(actual["image"][key], replay["image"], "Shared-core replay image", IMAGE_ATOL))
                compare(actual["trace_length"][key], len(replay["trace"]), "Shared-core replay trace length")
                for step, trace in enumerate(replay["trace"]):
                    loc = key + (step,)
                    for name, value in (("trace_token", trace["token"]),
                                        ("trace_action", {"STOP": 0, "T": 1, "I": 2}[trace["action"]]),
                                        ("trace_spent_before", trace["spent_before"]),
                                        ("trace_controller_macs", trace["controller_macs"])):
                        compare(actual[name][loc], value, "Shared-core replay " + name)
                    scores = [] if trace["scores"] is None else trace["scores"]
                    compare(actual["trace_scores_count"][loc], len(scores), "Shared-core replay score count")
                    if scores:
                        saved = actual["trace_scores"][loc][:len(scores)]
                        error = compare(saved, scores, "Shared-core replay all scores", SCORE_ATOL)
                        max_score = max(max_score, error)
                        score_calls += 1
                        original_exceeded += int(error > ORIGINAL_SCORE_ATOL)
                        margin = policy["margin"]
                        gap = float((saved.max() - saved.min()) / 2) if len(saved) == 2 else np.inf
                        radius = (margin - float(saved.max()) if saved.max() <= margin
                                  else min(float(saved.max() - margin), gap))
                        stable_radius_calls += int(error < radius or error == 0)
                checked += 1
    return dict(replayed_paths=checked, maximum_image_error=max_image, maximum_score_error=max_score,
                image_absolute_tolerance=IMAGE_ATOL, score_absolute_tolerance=SCORE_ATOL,
                original_score_absolute_tolerance=ORIGINAL_SCORE_ATOL,
                original_score_tolerance_exceeded_calls=original_exceeded, score_calls=score_calls,
                strict_original_score_tolerance_passed=original_exceeded == 0,
                score_calls_below_recorded_decision_radius=stable_radius_calls,
                numeric_profile_basis="Existing hia_gate/native_rollout.py 2e-6 cross-version profile; initial 2e-7 failure retained",
                scope="Uses the identical hash-verified NumPy generator/rollout source; reproducibility evidence, not an independently implemented neural kernel",
                route_token_action_and_integer_ledger_equal=True, wall_times_compared=False)


def bank_scores(head, features):
    """Evaluate the declared bank directly; no original fit_policy invocation."""
    shape = features.shape[:-1]
    rows = features.reshape(-1, features.shape[-1]).astype(np.float64)
    codes = rows[:, 16:26]
    require(np.isin(codes, [0, 1]).all() and (codes.sum(1) == 1).all(), "Core produced invalid current-token code")
    tokens = codes.argmax(1)
    weights, bias = np.asarray(head["weight"]), np.asarray(head["bias"])
    scores = np.empty((len(rows), weights.shape[-1]), dtype=np.float64)
    for token in range(10):
        selected = tokens == token
        scores[selected] = rows[selected].dot(weights[token]) + bias[token]
    return scores.reshape(shape + (weights.shape[-1],))


def independent_leaf_expectation(tree, clean, labels, policy, static_route=None):
    """Independent routing, terminal utility and cost integration over core states."""
    p0, pt, pit = tree["p0"], tree["p_t"], tree["p_it"]
    if static_route is None:
        scores = bank_scores(policy["root"], tree["features_root"])
        chosen = scores.argmax(-1) + 1
        chosen[np.max(scores, axis=-1) <= policy["margin"]] = 0
        choose_i = bank_scores(policy["after_t"], tree["features_after_t"])[..., 0] > policy["margin"]
        choose_t = bank_scores(policy["after_i"], tree["features_after_i"])[..., 0] > policy["margin"]
        first_t = p0[..., None] * (chosen == 1)[..., None] * pt
        first_i = p0 * (chosen == 2)
        laws = {"": p0 * (chosen == 0), "T": first_t * ~choose_i, "TI": first_t * choose_i,
                "I": first_i * ~choose_t, "IT": (first_i * choose_t)[..., None] * pit}
        costs = DYNAMIC_COST
    else:
        static = {"": p0, "T": p0[..., None] * pt, "TI": p0[..., None] * pt,
                  "I": p0, "IT": p0[..., None] * pit}
        laws, costs = {static_route: static[static_route]}, GENERATION_COST
    truth = clean.astype(np.float64)
    weight = 1 + 3 * truth
    denominator = weight.sum(-1)
    def error(image):
        extra = image.ndim - 2
        reshape = (len(clean),) + (1,) * extra + (64,)
        return (((image.astype(np.float64) - truth.reshape(reshape)) ** 2)
                * weight.reshape(reshape)).sum(-1) / denominator.reshape((len(clean),) + (1,) * extra)
    e0, ei, eti = error(tree["image0"]), error(tree["image_i"]), error(tree["image_ti"])
    correct = (np.arange(10)[None] == labels[:, None]).astype(np.float64)
    mse = {"": e0[:, None], "T": e0[:, None, None], "TI": eti, "I": ei, "IT": ei[..., None]}
    hit = {"": correct, "T": correct[:, None, :], "TI": correct[:, None, :],
           "I": correct, "IT": correct[:, None, :]}
    values = {name: np.zeros(len(clean), dtype=np.float64) for name in METRICS}
    probabilities = np.zeros((len(clean), 5), dtype=np.float64)
    for route, mass in laws.items():
        axes = tuple(range(1, mass.ndim))
        frequency = mass.sum(axes)
        probabilities[:, ROUTES.index(route)] = frequency
        values["quality"] += (mass * hit[route] * (1 - mse[route])).sum(axes)
        values["accuracy"] += (mass * hit[route]).sum(axes)
        values["pixel_error"] += (mass * mse[route]).sum(axes)
        values["macs"] += frequency * int(costs[ROUTES.index(route)])
    values["utility"] = values["quality"] - FEE * values["macs"]
    return values, probabilities


def verify_all_exact(root, core, data, exact, choices):
    errors = {name: 0.0 for name in METRICS}
    errors["route_probabilities"] = 0.0
    for si, seed in enumerate(SEEDS):
        weights = core.load_weights(root / f"old_bundle/run/training/seed_{seed}/joint.npz")
        choice = choices[str(seed)]
        policy = choice["policies"]["100"]
        for start in range(0, len(data["label"]), 128):
            stop = min(start + 128, len(data["label"]))
            tree = core.build_tree(weights, data["x"][start:stop], width=100)
            for mode in range(2):
                values, probabilities = independent_leaf_expectation(
                    tree, data["clean_target"][start:stop], data["label"][start:stop], policy,
                    static_route=None if mode == 0 else choice["static_route"])
                for name in METRICS:
                    tolerance = MAC_ROUNDING_ATOL if name == "macs" else EXPECTATION_ATOL
                    errors[name] = max(errors[name], compare(exact[name][si, mode, start:stop], values[name],
                                                           "Independent finite expectation " + name, tolerance))
                errors["route_probabilities"] = max(errors["route_probabilities"], compare(
                    exact["route_probabilities"][si, mode, start:stop], probabilities,
                    "Independent finite route probabilities", EXPECTATION_ATOL))
    return dict(checked_seed_mode_inputs=3 * 2 * len(data["label"]), maximum_errors=errors,
                value_absolute_tolerance=EXPECTATION_ATOL, mac_rounding_tolerance=MAC_ROUNDING_ATOL,
                scope="Generator states/transitions use the hash-verified original NumPy core. Bank routing, terminal scores and finite integration are separately implemented; no fit_policy or confirmation evaluator is called.")
