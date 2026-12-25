"""Actual batch-one selected-branch execution. No tree, labels, or oracle input."""
import copy

import numpy as np

from controller import BASE, TEXT, IMAGE, UNIT, CONFIGS, reserve_for
from frozen_generator import softmax, sigmoid
from numeric import require


class PathFailure(RuntimeError):
    def __init__(self, partial):
        super().__init__("Whole path failed; no retry")
        self.partial = partial


def semantic_record(value):
    """Drop only explicitly nested implementation observations, never policy outcomes."""
    if isinstance(value, dict):
        return {key: semantic_record(item) for key, item in value.items() if key != "implementation"}
    if isinstance(value, list):
        return [semantic_record(item) for item in value]
    return value


def run_path(generator, inputs, controller, config, seed, input_id, budget=UNIT):
    require(config in CONFIGS and type(budget) is int and budget >= 0, "Fixed configuration and integer budget")
    static = config == "static_T"
    require((controller is None) == static, "Static T constructs and calls no actor")
    minimum = BASE + TEXT if static else BASE + reserve_for(config)
    require(budget >= minimum, "Admission fails before any generator operation")
    if not static:
        require(controller.config == config and controller.profile.seed == seed, "Actor and generator seed binding")
    x = np.asarray(inputs, dtype=np.float64)
    require(x.shape == (1, 128) and np.isfinite(x).all() and not np.any((x < 0) | (x > 1))
            and np.isin(x[:, 64:], (0, 1)).all(), "Observed pixels and mask, batch one")
    draw_seed = int(np.random.SeedSequence([20261220, seed, int(input_id)]).generate_state(1, dtype=np.uint64)[0])
    rng = np.random.Generator(np.random.PCG64(draw_seed))
    initial_rng = copy.deepcopy(rng.bit_generator.state)
    calls, decisions, draws = [], [], []
    used, spent, route = (False, False), 0, ""
    initial_payload, termination = None, None

    def linear(name, value):
        weight = generator.weights[name + ".weight"]
        require(value.shape == (1, weight.shape[1]), "Only actual batch-one neural layers")
        row = dict(layer=name, input_shape=list(value.shape), weight_shape=list(weight.shape),
                   weight_layout="out_in", output_shape=[1, int(weight.shape[0])],
                   macs=int(weight.size), arithmetic="F64", scope="generator", status="started")
        calls.append(row)
        answer = generator.linear(name, value)
        require(answer.shape == tuple(row["output_shape"]) and np.isfinite(answer).all(), "Generator layer result")
        row["status"] = "completed"
        return answer

    def mlp(name, value):
        return linear(name + ".2", np.tanh(linear(name + ".0", value)))

    def sample(probabilities, kind):
        p = probabilities.reshape(-1)
        require(p.shape == (10,) and np.isfinite(p).all() and (p >= 0).all()
                and abs(float(p.sum()) - 1) <= 2e-14, "Actual categorical law")
        token = int(rng.choice(10, p=p))
        require(p[token] > 0, "Sample must have positive mass")
        draws.append(dict(kind=kind, token=token, probabilities_f64_le_hex=p.astype("<f8", copy=False).tobytes().hex()))
        return token

    try:
        h = np.tanh(mlp("encoder", x))
        text_logits, image_logits = linear("text_head", h), linear("image_head", h)
        token = sample(softmax(text_logits), "draft")
        spent = BASE
        initial_payload = dict(token=token, image_f64_le_hex=sigmoid(image_logits)[0].astype("<f8", copy=False).tobytes().hex())
        while not all(used):
            image_before = sigmoid(image_logits)
            context = np.concatenate((h, np.eye(10)[[token]], image_before), axis=-1)
            if static:
                action = 1
            else:
                probability = softmax(text_logits)
                ordered = np.sort(probability, axis=-1)
                features = np.concatenate((context, np.asarray([[*used, (budget - spent) / UNIT]], dtype=np.float64),
                    probability[:, token:token + 1], ordered[:, -1:], ordered[:, -1:] - ordered[:, -2:-1]), axis=-1)
                features = np.ascontiguousarray(features[0], dtype="<f8")
                decision = controller.choose(features, used, spent, budget)
                decision.update(features_f64_le_hex=features.tobytes().hex(), token_before=token,
                    image_before_f64_le_hex=image_before[0].astype("<f8", copy=False).tobytes().hex())
                decisions.append(decision)
                spent = decision["spent_after"]
                action = decision["action"]
                if action == 0:
                    decision["stop_payload_preserved"] = (
                        token == decision["token_before"]
                        and sigmoid(image_logits)[0].astype("<f8", copy=False).tobytes().hex()
                        == decision["image_before_f64_le_hex"])
                    require(decision["stop_payload_preserved"], "STOP must preserve its current payload")
                    termination = "actor_STOP"
                    break
            if action == 1:
                require(not used[0], "Text refiner is single-use")
                text_logits = text_logits + mlp("text_refiner", context)
                token = sample(softmax(text_logits), "text_refined")
                used, spent, route = (True, used[1]), spent + TEXT, route + "T"
            else:
                require(action == 2 and not used[1], "Image refiner is single-use")
                image_logits = image_logits + mlp("image_refiner", context)
                used, spent, route = (used[0], True), spent + IMAGE, route + "I"
            require(spent <= budget, "Physical budget after actual selected refiner")
            if static:
                termination = "static_route_complete"
                break
        if all(used):
            termination = "both_refiners_complete"
        image = sigmoid(image_logits)[0]
        actor_macs = sum(row["actual_actor_macs"] for row in decisions)
        generator_macs = sum(row["macs"] for row in calls)
        require(all(row["status"] == "completed" for row in calls)
                and generator_macs == BASE + TEXT * int(used[0]) + IMAGE * int(used[1])
                and spent == generator_macs + actor_macs <= budget, "Complete actual Linear ledger")
        require(np.isfinite(image).all() and ((image >= 0) & (image <= 1)).all()
                and len(draws) == 1 + int(used[0]) and len(decisions) <= 2
                and (not static or (route == "T" and decisions == [] and spent == BASE + TEXT)),
                "Payload, sampling, static zero-overhead and decision inventory")
        record = dict(seed=seed, input_id=int(input_id), random_seed=str(draw_seed),
            implementation=dict(config=config), token=token, route=route or "STOP", macs=spent,
            generator_macs=generator_macs, actor_macs=actor_macs, budget=budget,
            initial_payload=initial_payload, image_f64_le_hex=image.astype("<f8", copy=False).tobytes().hex(),
            forced_stop=all(used), termination=termination, linear_calls=calls, decisions=decisions,
            draws=draws, initial_rng=initial_rng, final_rng=copy.deepcopy(rng.bit_generator.state),
            source_profile_sha256=None if static else controller.profile.sha256)
        return record, image.copy()
    except BaseException as error:
        raise PathFailure(dict(seed=seed, input_id=int(input_id), config=config, budget=budget,
            error_type=type(error).__name__, error=str(error), linear_calls=calls, decisions=decisions, draws=draws,
            controller_failure=getattr(error, "record", None), spent=spent, route=route,
            initial_payload=initial_payload, initial_rng=initial_rng,
            last_rng=copy.deepcopy(rng.bit_generator.state))) from error
