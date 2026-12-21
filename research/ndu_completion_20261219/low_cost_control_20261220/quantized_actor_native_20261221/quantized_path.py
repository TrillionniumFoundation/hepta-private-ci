"""Actual batch-one paths plus explicitly separate arithmetic/legacy diagnostics."""
import copy
import hashlib
import importlib
import json
from pathlib import Path
import struct
import sys
from time import perf_counter_ns

import numpy as np

from native_identity import PARENT, QUANTIZED, identity, require
from native_loader import NativeDot

BASE, TEXT, IMAGE, RESERVE, UNIT = 5792, 3200, 4928, 576, 18000


class PathAdmissionRefused(ValueError):
    """No generator Linear operation was called for an inadmissible request."""


class PathExecutionError(RuntimeError):
    def __init__(self, message, partial):
        super().__init__(message)
        self.partial = partial


def load_pair(native, checkpoint):
    require(isinstance(native, NativeDot) and native.mode == "path_qualification", "Completed integer qualification required")
    require(sys.version_info[:3] == (3, 12, 16) and np.__version__ == "2.3.5", "Fixed numerical environment required")
    native.check_unchanged()
    sys.path.insert(0, str(PARENT))
    sys.path.insert(0, str(QUANTIZED))
    modules = {name: importlib.import_module(name) for name in ("frozen_generator", "guarded_actor", "quantization")}
    for name, module in modules.items():
        expected = PARENT / (name + ".py") if name == "frozen_generator" else QUANTIZED / (name + ".py")
        require(Path(module.__file__).resolve() == expected, "Wrong frozen module")
    retained = json.loads((PARENT / "active_budget_20261220/SOURCE_FREEZE.json").read_bytes())
    seed = int(native.profile["actor_id"].split("_")[1])
    expected = retained["identity"]["assets"][f"bundle/run/training/seed_{seed}/joint.npz"]
    checkpoint = Path(checkpoint).resolve()
    require(identity(checkpoint)["sha256"] == expected, "Wrong frozen generator for this actor")
    generator = modules["frozen_generator"].FrozenGenerator(checkpoint)
    for value in generator.weights.values():
        value.setflags(write=False)
    generator.quantized_checkpoint = dict(path=str(checkpoint), sha256=expected, seed=seed)
    controller = modules["guarded_actor"].GuardedActor(native.root / "profile.json",
        native.backend_identity["profile_sha256"], native, native.backend_identity)
    require(identity(checkpoint)["sha256"] == expected, "Generator checkpoint changed while loading")
    return generator, controller, modules


def rollout(generator, inputs, controller, modules, rng, *, budget, coordinate, event_sink):
    """Qualification path, including shadows. This is not a deployment benchmark."""
    require(type(budget) is int and budget >= 0, "Nonnegative integer budget required")
    if budget < BASE + RESERVE:
        raise PathAdmissionRefused("Draft plus 576 current responsibility cannot fit")
    require(coordinate in ("physical", "virtual18k") and callable(event_sink), "Explicit coordinate and durable event sink required")
    require(isinstance(controller.backend, NativeDot) and controller.backend.mode == "path_qualification", "Unqualified actor backend")
    require(generator.quantized_checkpoint["seed"] == int(controller.profile["actor_id"].split("_")[1]), "Generator/actor seed mismatch")
    started = perf_counter_ns()
    x = np.asarray(inputs, dtype=np.float64)
    require(x.shape == (1, 128) and np.isfinite(x).all() and not np.any((x < 0) | (x > 1))
            and np.isin(x[:, 64:], [0, 1]).all(), "Observed pixel/mask input [1,128] required")
    require(isinstance(rng, np.random.Generator), "Explicit NumPy generator required")
    softmax, sigmoid = modules["frozen_generator"].softmax, modules["frozen_generator"].sigmoid
    calls, trace, samples = [], [], []
    rng_before = copy.deepcopy(rng.bit_generator.state)
    profile, arm = controller.profile, controller.profile["arm"]
    diagnostic_counts = dict(f64_dot_macs=0, exact_dyadic_products=0, integer_oracle_macs=0)
    event_sink(dict(event="path_start", actor_id=profile["actor_id"], budget=budget, coordinate=coordinate,
                    input_sha256=hashlib.sha256(x.tobytes(order="C")).hexdigest(), rng_state=rng_before))

    def linear(name, value):
        weight = generator.weights[name + ".weight"]
        require(value.shape == (1, weight.shape[1]), "Every neural Linear call must be batch one")
        row = dict(layer=name, input_shape=list(value.shape), weight_shape=list(weight.shape),
                   weight_layout="out_in", output_shape=[1, int(weight.shape[0])],
                   macs=int(weight.size), arithmetic="F64", status="started")
        calls.append(row)
        event_sink(dict(event="linear_start", call=dict(row)))
        answer = generator.linear(name, value)
        require(answer.shape == tuple(row["output_shape"]) and np.isfinite(answer).all(), "Invalid generator Linear result")
        row["status"] = "completed"
        event_sink(dict(event="linear_completed", call=dict(row)))
        return answer

    def mlp(name, value):
        return linear(name + ".2", np.tanh(linear(name + ".0", value)))

    def sample(probability, kind):
        p = np.asarray(probability).reshape(-1)
        require(np.isfinite(p).all() and np.all(p >= 0) and abs(float(p.sum()) - 1) <= 2e-14, "Invalid categorical law")
        value = int(rng.choice(len(p), p=p))
        require(0 <= value < len(p) and p[value] > 0, "Impossible categorical sample")
        row = dict(kind=kind, selected=value, probability=float(p[value]))
        samples.append(row)
        event_sink(dict(event="sample", **row))
        return value

    used, spent, route, last_decision = (False, False), 0, "", None
    try:
        h = np.tanh(mlp("encoder", x))
        text_logits, image_logits = linear("text_head", h), linear("image_head", h)
        token = sample(softmax(text_logits), "initial_text")
        spent = BASE
        while not all(used):
            phase = perf_counter_ns()
            before_image = sigmoid(image_logits)[0].copy()
            context = np.concatenate((h, np.eye(10)[[token]], before_image[None, :]), axis=-1)
            probability = softmax(text_logits)
            ordered = np.sort(probability, axis=-1)
            remaining = (budget - spent if coordinate == "physical" else UNIT - spent) / UNIT
            features = np.concatenate((context, np.asarray([[*used, remaining]], dtype=np.float64),
                probability[:, token:token + 1], ordered[:, -1:], ordered[:, -1:] - ordered[:, -2:-1]), axis=-1)[0]
            if arm != "confidence":
                features[93:] = 0
            if arm == "blind":
                features[:90] = 0
            feature_ns = perf_counter_ns() - phase
            event_sink(dict(event="decision_start", spent=spent, used=list(used), token=token,
                            features_hex=[float(v).hex() for v in features]))
            controller.backend.last_call = None
            last_decision = controller.choose(features, used, spent, budget, coordinate)
            last_decision["feature_construction_ns"] = feature_ns
            for key, arithmetic in (("native_linear_macs", "signed_i64"), ("f64_linear_macs", "F64")):
                if last_decision[key]:
                    calls.append(dict(layer="actor_" + key, input_shape=[1, 96], weight_shape=[96, 3],
                        weight_layout="in_out", output_shape=[1, 3], macs=last_decision[key],
                        arithmetic=arithmetic, status="completed"))
            spent = last_decision["spent_after"]
            phase = perf_counter_ns()
            legal = last_decision["legal"]
            logits = features.reshape(1, 96) @ controller.weight + controller.bias
            diagnostic_counts["f64_dot_macs"] += 288
            require(np.isfinite(logits).all(), "Nonfinite independent legacy shadow")
            masked = np.where(legal, logits, -np.inf)
            legacy_probability = softmax(masked)[0]
            legacy_action = int(np.argmax(legacy_probability))
            direct_logit_action = int(np.argmax(masked[0]))
            real_action, real_logits = modules["quantization"].exact_real_oracle(features, profile, legal)
            diagnostic_counts["exact_dyadic_products"] += 288
            if last_decision["native_linear_macs"]:
                integers = modules["quantization"].quantize_input(features, profile)
                require(integers is not None, "Native call outside quantized input domain")
                expected = modules["quantization"].integer_oracle(integers, profile)
                diagnostic_counts["integer_oracle_macs"] += 288
                actual = list(struct.unpack("<3q", bytes.fromhex(controller.backend.last_call["output_hex"])))
                require(actual == expected == last_decision["integer_scores"], "Real-path integer kernel mismatch")
            action = last_decision["action"]
            strict = last_decision["real_linear_action_certified"]
            require(not strict or action == real_action, "Strict real-action condition was violated")
            require(strict or action == legacy_action, "F64 fallback changed the same-state legacy action")
            last_decision.update(token_before=token, image_before=before_image.tolist(),
                features_hex=[float(v).hex() for v in features], strict_action_condition_passed=strict,
                native_call=controller.backend.last_call if last_decision["native_linear_macs"] else None,
                shadow=dict(legacy_f64_action=legacy_action, direct_f64_logit_action=direct_logit_action,
                    exact_real_action=real_action, same_legacy_action=action == legacy_action,
                    legacy_logits=logits[0].tolist(), legacy_probabilities=legacy_probability.tolist(),
                    exact_real_logits=[[str(v.numerator), str(v.denominator)] for v in real_logits]),
                diagnostic_wall_ns=perf_counter_ns() - phase)
            if action == 0:
                require(token == last_decision["token_before"] and np.array_equal(sigmoid(image_logits)[0], before_image),
                        "STOP changed the current token or image")
                last_decision["stop_payload_preserved"] = True
            trace.append(last_decision)
            event_sink(dict(event="decision_completed", decision=last_decision))
            if action == 0:
                break
            if action == 1:
                text_logits = text_logits + mlp("text_refiner", context)
                token = sample(softmax(text_logits), "refined_text")
                used, spent, route = (True, used[1]), spent + TEXT, route + "T"
            else:
                image_logits = image_logits + mlp("image_refiner", context)
                used, spent, route = (used[0], True), spent + IMAGE, route + "I"
        image = sigmoid(image_logits)[0]
        require(all(call["status"] == "completed" for call in calls)
                and sum(call["macs"] for call in calls) == spent <= budget, "Actual path ledger failed")
        require(np.isfinite(image).all() and np.all((image >= 0) & (image <= 1))
                and len(samples) == 1 + int("T" in route), "Payload or sampling count failed")
        controller.backend.check_unchanged()
        require(identity(generator.quantized_checkpoint["path"])["sha256"] == generator.quantized_checkpoint["sha256"],
                "Generator checkpoint changed during the path")
        result = dict(token=token, image=image, route=route, spent=spent, policy_macs=spent, budget=budget,
            coordinate=coordinate, trace=trace, linear_calls=calls, samples=samples, forced_stop=all(used),
            diagnostic_counts=diagnostic_counts, rng_before=rng_before, rng_after=copy.deepcopy(rng.bit_generator.state),
            profile_sha256=controller.profile_sha256, generator_identity=generator.quantized_checkpoint,
            inference_mode="greedy_quantized_new_contract", deployment_latency_measurement=False)
        event_sink(dict(event="path_completed", token=token, route=route, spent=spent,
                        image=image.tolist(), diagnostic_counts=diagnostic_counts))
        result["path_including_diagnostics_wall_ns"] = perf_counter_ns() - started
        return result
    except BaseException as exc:
        partial = dict(error=repr(exc), linear_calls=calls, trace=trace, samples=samples, route=route,
            spent_at_last_completed_transition=spent, diagnostic_counts=diagnostic_counts,
            controller_failure=getattr(exc, "record", None), native_last_call=controller.backend.last_call,
            rng_state=copy.deepcopy(rng.bit_generator.state), elapsed_wall_ns=perf_counter_ns() - started)
        try:
            event_sink(dict(event="path_failed", partial=partial))
        except BaseException as output_error:
            partial["event_sink_failure"] = repr(output_error)
        raise PathExecutionError("Quantized qualification path failed without retry", partial) from exc
