"""Actual batch-one paths, followed separately by saved-tree parity checks."""
import copy

import numpy as np

from eval_common import PLAN, require

LAYERS = {"encoder.0": (128, 32), "encoder.2": (32, 16), "text_head": (16, 10),
          "image_head": (16, 64), "text_refiner.0": (90, 32), "text_refiner.2": (32, 10),
          "image_refiner.0": (90, 32), "image_refiner.2": (32, 64), "linear_actor": (96, 3)}
ROUTE_MACS = dict(STOP=6080, T=9568, TI=14496, I=11296, IT=14496)


def f64_hex(value):
    return np.asarray(value, dtype="<f8", order="C").tobytes().hex()


def run_path(generator, actor, x, seed, input_id, static, reference):
    """actor is (raw weight, bias); reference is the fixed frozen_generator module."""
    x = np.asarray(x, dtype=np.float64)
    require(x.shape in ((128,), (1, 128)), "Expected exactly one input row")
    x = x.reshape(1, 128)
    require(np.isfinite(x).all() and ((0 <= x) & (x <= 1)).all()
            and np.isin(x[:, 64:], [0, 1]).all(), "Invalid single public input")
    require(type(static) is bool and isinstance(seed, (int, np.integer)) and not isinstance(seed, bool)
            and isinstance(input_id, (int, np.integer)) and not isinstance(input_id, bool)
            and int(seed) in PLAN["seeds"] and 0 <= int(input_id) < 1797, "Path identity/mode")
    require((reference.BASE_MACS, reference.TEXT_MACS, reference.IMAGE_MACS, reference.ACTOR_MACS,
             reference.BUDGET) == (5792, 3200, 4928, 288, PLAN["budget"]), "Different reference costs")
    if not static:
        weight, bias = (np.asarray(v, dtype=np.float64) for v in actor)
        require(weight.shape == (96, 3) and bias.shape == (3,) and np.isfinite(weight).all()
                and np.isfinite(bias).all(), "Invalid raw actor")
    rng = np.random.Generator(np.random.PCG64(np.random.SeedSequence([PLAN["sample_seed_prefix"], int(seed), int(input_id)])))
    initial_rng = copy.deepcopy(rng.bit_generator.state)
    calls, decisions, draws, candidate = [], [], [], []
    original, owned_attribute = generator.linear, "linear" in vars(generator)
    previous_attribute = vars(generator).get("linear")

    def observed(name, value):
        require(name in LAYERS and name != "linear_actor", "Unexpected generator layer")
        width, height = LAYERS[name]
        require(value.shape == (1, width) and generator.weights[name + ".weight"].shape == (height, width),
                "Actual generator call is not batch one")
        output = original(name, value)
        require(output.shape == (1, height) and np.isfinite(output).all(), "Invalid actual Linear output")
        calls.append(dict(layer=name, input_shape=[1, width], weight_shape=[height, width],
                          weight_layout="out_in", output_shape=[1, height], macs=width * height))
        if name == "image_head":
            candidate[:] = [output.copy()]
        elif name == "image_refiner.2":
            candidate[0] = candidate[0] + output
        return output

    def draw(probabilities, kind):
        p = np.asarray(probabilities, dtype=np.float64).reshape(10)
        require(np.isfinite(p).all() and (p >= 0).all() and abs(float(p.sum()) - 1) <= PLAN["mass_atol"], "Invalid text law")
        before = copy.deepcopy(rng.bit_generator.state)
        token = int(rng.choice(10, p=p))
        require(p[token] > 0, "Impossible text draw")
        draws.append(dict(kind=kind, token=token, probabilities=p.tolist(), probabilities_f64_le_hex=f64_hex(p),
                          rng_before=before, rng_after=copy.deepcopy(rng.bit_generator.state)))
        return token

    generator.linear = observed
    try:
        h = np.tanh(generator.mlp("encoder", x))
        text_logits, image_logits = generator.linear("text_head", h), generator.linear("image_head", h)
        token = draw(reference.softmax(text_logits)[0], "draft")
        used, spent, route, stopped = [False, False], 5792, "", None
        while not all(used):
            context = np.concatenate((h, np.eye(10)[[token]], reference.sigmoid(image_logits)), -1)
            if static:
                action = 0 if used[0] else 1
            else:
                legal = [True, not used[0], not used[1]]
                require(spent + 288 <= PLAN["budget"] and all(not legal[a] or spent + 288 + cost
                    + (288 if not used[2 - a] else 0) <= PLAN["budget"] for a, cost in ((1, 3200), (2, 4928))),
                    "Declared full menu cannot fund its next STOP decision")
                feature = generator.features(context, reference.softmax(text_logits), np.array([token]), used, spent, 288)
                require(feature.shape == (1, 96) and np.isfinite(feature).all(), "Invalid actual features")
                logits = feature @ weight + bias
                require(np.isfinite(logits).all(), "Nonfinite actor logits")
                calls.append(dict(layer="linear_actor", input_shape=[1, 96], weight_shape=[96, 3],
                                  weight_layout="in_out", output_shape=[1, 3], macs=288))
                probabilities = reference.softmax(np.where(legal, logits, -np.inf))[0]
                action = int(np.argmax(probabilities))
                require(legal[action] and np.isfinite(probabilities).all(), "Invalid greedy action")
                decisions.append(dict(state=route or "root", token=token, used=list(used), legal=legal, action=action,
                    spent_before=spent, spent_after=spent + 288, actor_macs=288,
                    feature_f64_le_hex=f64_hex(feature), probabilities=probabilities.tolist(),
                    probabilities_f64_le_hex=f64_hex(probabilities), image_before_f64_le_hex=f64_hex(reference.sigmoid(image_logits)[0])))
                spent += 288
            if action == 0:
                stopped = dict(token=token, image_f64_le_hex=f64_hex(reference.sigmoid(image_logits)[0]))
                break
            if action == 1:
                text_logits = text_logits + generator.mlp("text_refiner", context)
                token = draw(reference.softmax(text_logits)[0], "T")
                used[0], spent, route = True, spent + 3200, route + "T"
            else:
                image_logits = image_logits + generator.mlp("image_refiner", context)
                used[1], spent, route = True, spent + 4928, route + "I"
        image = np.asarray(reference.sigmoid(image_logits)[0], dtype=np.float64).copy()
        require(np.array_equal(image, reference.sigmoid(candidate[0])[0]), "Returned image is not the actual candidate")
    finally:
        if owned_attribute:
            generator.linear = previous_attribute
        else:
            del generator.linear
    route = route or "STOP"
    require(route in ROUTE_MACS and (not static or route == "T") and spent == sum(c["macs"] for c in calls)
            and spent == (8992 if static else ROUTE_MACS[route]) and spent <= PLAN["budget"], "Actual route/Linear ledger differs")
    require(stopped is None or stopped == dict(token=token, image_f64_le_hex=f64_hex(image)), "STOP changed current payload")
    record = dict(seed=int(seed), input_id=int(input_id), token=token, route=route, macs=spent,
        linear_calls=calls, decisions=decisions, draws=draws, initial_rng=initial_rng,
        final_rng=copy.deepcopy(rng.bit_generator.state), image_f64_le_hex=f64_hex(image),
        static=static, forced_stop=all(used), stop_payload=stopped, terminal_tree_enumerated=False,
        actor_macs=288 * len(decisions), generator_macs=spent - 288 * len(decisions),
        linear_calls_scope="observed generator.linear calls plus separately recorded actual raw-actor dots")
    return record, image


def check_path(record, image, tree, packed, row, static):
    """Post-return parity only: no model execution and no influence on action choice."""
    require(type(static) is bool and record["static"] is static and 0 <= row < len(tree["p0"]), "Parity row/mode mismatch")
    require(isinstance(image, np.ndarray) and image.shape == (64,) and image.dtype == np.float64
            and np.isfinite(image).all() and ((0 <= image) & (image <= 1)).all(), "Invalid returned image")
    result = dict(passed=True, max_probability_error=0.0, max_feature_error=0.0, max_image_error=0.0,
                  decision_states_checked=0, draws_checked=0, linear_calls_checked=0, model_rerun=False)

    def decoded(value, shape):
        array = np.frombuffer(bytes.fromhex(value), dtype="<f8")
        require(array.shape == shape and np.isfinite(array).all(), "Invalid recorded F64 bytes")
        return array

    def compare(actual, expected, kind):
        a, b = np.asarray(actual), np.asarray(expected)
        require(a.shape == b.shape and np.isfinite(a).all() and np.isfinite(b).all(), "Parity shape/finite mismatch")
        error = float(np.max(np.abs(a - b)))
        require(error <= PLAN[kind + "_atol"], "Single-path " + kind + " parity failed")
        key = "max_" + kind + "_error"
        result[key] = max(result[key], error)

    require(np.array_equal(decoded(record["image_f64_le_hex"], (64,)), image), "Image record differs from return value")
    draws, decisions, route = record["draws"], record["decisions"], record["route"]
    require(route in ROUTE_MACS and len(draws) == 1 + int(route in ("T", "TI", "IT"))
            and draws[0]["kind"] == "draft" and all(type(d["token"]) is int and 0 <= d["token"] < 10 for d in draws), "Text draw inventory")
    k0, token, used, spent, actual_route = draws[0]["token"], draws[0]["token"], [False, False], 5792, ""
    expected_layers = ["encoder.0", "encoder.2", "text_head", "image_head"]
    if static:
        require(not decisions and route == "T", "Static T must have no actor")
        token, spent, actual_route = draws[1]["token"], 8992, "T"
        expected_layers += ["text_refiner.0", "text_refiner.2"]
    else:
        require(len(decisions) == (1 if route == "STOP" else 2), "Decision count differs")
        for index, decision in enumerate(decisions):
            require(not all(used), "Decision after forced STOP")
            state = actual_route or "root"
            legal = [True, not used[0], not used[1]]
            require(decision["state"] == state and decision["used"] == used and decision["legal"] == legal
                    and decision["token"] == token and decision["spent_before"] == spent
                    and decision["spent_after"] == spent + 288 and decision["actor_macs"] == 288, "Decision ledger/state differs")
            feature = decoded(decision["feature_f64_le_hex"], (96,))
            expected_x = tree["x0"][row, k0] if state == "root" else (tree["xt"][row, k0, token] if state == "T" else tree["xi"][row, k0])
            expected_p = packed["a0"][row, k0] if state == "root" else (packed["at"][row, k0, token] if state == "T" else packed["ai"][row, k0])
            compare(feature, expected_x, "feature")
            compare(feature[90:93], [*used, (PLAN["budget"] - spent) / PLAN["budget"]], "feature")
            probabilities = decoded(decision["probabilities_f64_le_hex"], (3,))
            require(np.array_equal(probabilities, decision["probabilities"]) and (probabilities >= 0).all()
                    and (probabilities[np.logical_not(legal)] == 0).all()
                    and abs(float(probabilities.sum()) - 1) <= PLAN["mass_atol"], "Invalid recorded actor law")
            compare(probabilities, expected_p, "probability")
            action = decision["action"]
            require(action == int(np.argmax(probabilities)) == int(np.argmax(expected_p)) and legal[action], "Greedy action differs")
            expected_layers.append("linear_actor")
            result["decision_states_checked"] += 1
            spent += 288
            if action == 0:
                require(index == len(decisions) - 1 and decision["image_before_f64_le_hex"] == record["image_f64_le_hex"], "STOP payload/termination differs")
            else:
                letter, prefix, cost = ("T", "text_refiner", 3200) if action == 1 else ("I", "image_refiner", 4928)
                used[action - 1], spent, actual_route = True, spent + cost, actual_route + letter
                expected_layers += [prefix + ".0", prefix + ".2"]
                if action == 1:
                    token = draws[1]["token"]
        require(len(actual_route) == 2 or decisions[-1]["action"] == 0, "Missing final STOP decision")
    require((actual_route or "STOP") == route and token == record["token"] == draws[-1]["token"]
            and spent == record["macs"] == (8992 if static else ROUTE_MACS[route])
            and spent <= PLAN["budget"] and record["forced_stop"] == (route in ("TI", "IT")), "Terminal route/token/budget differs")
    if route not in ("TI", "IT"):
        require(record["stop_payload"] == dict(token=token, image_f64_le_hex=record["image_f64_le_hex"]), "STOP did not preserve payload")
    else:
        require(record["stop_payload"] is None, "Forced STOP has an unexpected actor STOP")
    rng = np.random.Generator(np.random.PCG64(np.random.SeedSequence([PLAN["sample_seed_prefix"], record["seed"], record["input_id"]])))
    require(record["initial_rng"] == rng.bit_generator.state, "Initial PCG64 state differs")
    for index, draw in enumerate(draws):
        key = "p0" if index == 0 else ("pit" if route == "IT" else "pt")
        p = decoded(draw["probabilities_f64_le_hex"], (10,))
        require(np.array_equal(p, draw["probabilities"]) and (p >= 0).all()
                and abs(float(p.sum()) - 1) <= PLAN["mass_atol"] and draw["kind"] == ("draft" if index == 0 else "T"), "Recorded text law differs")
        for source in (tree, packed):
            compare(p, source[key][row] if index == 0 else source[key][row, k0], "probability")
        require(draw["rng_before"] == rng.bit_generator.state and int(rng.choice(10, p=p)) == draw["token"]
                and draw["rng_after"] == rng.bit_generator.state and p[draw["token"]] > 0, "Text RNG replay differs")
        result["draws_checked"] += 1
    require(record["final_rng"] == rng.bit_generator.state, "Final PCG64 state differs")
    if route in ("STOP", "T"):
        tree_image, packed_image = tree["image0"][row, k0], packed["image0"][row]
    elif route in ("I", "IT"):
        tree_image, packed_image = tree["image_i"][row, k0], packed["image_i"][row, k0]
    else:
        tree_image, packed_image = tree["image_ti"][row, k0, token], packed["image_ti"][row, token]
    compare(image, tree_image, "image")
    compare(image, packed_image, "image")
    require([c["layer"] for c in record["linear_calls"]] == expected_layers, "Actual layer order/inventory differs")
    for call in record["linear_calls"]:
        width, height = LAYERS[call["layer"]]
        actor = call["layer"] == "linear_actor"
        require(call["input_shape"] == [1, width] and call["output_shape"] == [1, height]
                and call["weight_shape"] == ([width, height] if actor else [height, width])
                and call["weight_layout"] == ("in_out" if actor else "out_in")
                and call["macs"] == width * height, "Recorded actual Linear shape/MAC differs")
        result["linear_calls_checked"] += 1
    require(sum(c["macs"] for c in record["linear_calls"]) == spent and record["actor_macs"] == 288 * len(decisions)
            and record["generator_macs"] == spent - record["actor_macs"], "Actual Linear sum differs")
    return result
