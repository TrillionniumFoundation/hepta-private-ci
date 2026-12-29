"""Target-free, genuinely lazy QVI stopping-policy execution.

Only chosen Continue cohorts are advanced. No label, missing image pixels,
counterfactual rewards or precomputed future states enter these functions.
"""
import hashlib
import io
from pathlib import Path
import time

import numpy as np

import joint_model as model
import qvi_batch as q
from moment_profile import MomentProfile
from visible_moment_critic import VisibleMomentCritic
from visible_state import ActionCost, VisibleState


def load_model(checkpoint, arm):
    with np.load(checkpoint, allow_pickle=False) as data:
        mean = data["observed_fit_mean"].copy()
        parameters = {name: data[name].copy() for name in data.files if name != "observed_fit_mean"}
    reference = model.initialize(arm, 17, np.zeros(76))
    if set(parameters) != set(reference) or mean.shape != (64,):
        raise ValueError("model layout mismatch")
    if any(v.shape != reference[k].shape or not np.isfinite(v).all() or np.any(np.abs(v) > 16)
           for k, v in parameters.items()):
        raise ValueError("invalid model arrays")
    if (not np.isfinite(mean).all() or np.any(mean < 0) or np.any(mean > 1)
            or np.any(mean[model.MISSING] != 0)):
        raise ValueError("invalid observed-only normalizer")
    return parameters, mean


def load_policy(path, model_checkpoint):
    expected_model = hashlib.sha256(Path(model_checkpoint).read_bytes()).hexdigest()
    policy_bytes = Path(path).read_bytes()
    policy_sha = hashlib.sha256(policy_bytes).hexdigest()
    with np.load(io.BytesIO(policy_bytes), allow_pickle=False) as data:
        required = {"schema", "model_checkpoint_sha256", "depths", "eta", "reward_low",
                    "reward_high", "ridge", "budget_cap", "maximum_steps"}
        required.update(f"{field}_d{depth}" for depth in model.DEPTHS for field in
                        ("center", "scale", "coefficients", "target_policy_id", "action_names"))
        if set(data.files) != required or len(data.files) != len(required):
            raise ValueError("policy must contain exactly the frozen fields")
        for field in ("schema", "model_checkpoint_sha256", "eta", "reward_low", "reward_high",
                      "ridge", "budget_cap", "maximum_steps"):
            if data[field].shape != ():
                raise ValueError("policy metadata must use scalar values")
        for field, expected in (("budget_cap", 71), ("maximum_steps", 64)):
            if data[field].dtype.kind not in "iu" or data[field].item() != expected:
                raise ValueError("policy integer profile differs")
        for field, expected in (("eta", 4.), ("reward_low", -.0355), ("reward_high", 1.)):
            value = data[field]
            if (value.dtype.kind != "f" or value.dtype.itemsize != 8
                    or np.asarray(value, dtype="<f8").tobytes() != np.asarray(expected, dtype="<f8").tobytes()):
                raise ValueError("policy F64 profile differs")
        ridge_value = data["ridge"]
        if (ridge_value.dtype.kind != "f" or ridge_value.dtype.itemsize != 8
                or ridge_value.item() not in (.1, 1., 10.)):
            raise ValueError("unregistered frozen ridge candidate")
        ridge = float(ridge_value)
        if (data["schema"].item() != "hepta.visible-moment-policy.v1"
                or str(data["model_checkpoint_sha256"].item()) != expected_model
                or data["depths"].dtype.kind not in "iu"
                or not np.array_equal(data["depths"], np.array(model.DEPTHS))):
            raise ValueError("policy profile or model identity mismatch")
        profile = MomentProfile(4., -.0355, 1.)
        critics, child = {}, "terminal-Emit"
        for depth in reversed(model.DEPTHS):
            names = ("Emit",) if depth == 64 else ("Emit", "Continue")
            if (data[f"action_names_d{depth}"].shape != (len(names),)
                    or tuple(data[f"action_names_d{depth}"].tolist()) != names):
                raise ValueError("action names or order differ from frozen profile")
            target = data[f"target_policy_id_d{depth}"]
            expected = f"model:{expected_model};depth:{depth};ridge:{ridge};child:{child}"
            if target.shape != () or target.item() != expected:
                raise ValueError("backward target-policy identity chain differs")
            encoded = expected.encode("utf-8")
            if not 1 <= len(encoded) <= 512:
                raise ValueError("target identity length out of bounds")
            digest = hashlib.sha256(encoded)
            for field in ("center", "scale", "coefficients"):
                value = data[f"{field}_d{depth}"]
                if value.dtype.kind != "f" or value.dtype.itemsize != 8:
                    raise ValueError("policy parameters must preserve original F64 words")
                digest.update(np.asarray(value, dtype="<f8", order="C").tobytes(order="C"))
            critics[depth] = VisibleMomentCritic(profile, 64, 71, names,
                data[f"center_d{depth}"], data[f"scale_d{depth}"], data[f"coefficients_d{depth}"],
                expected)
            child = digest.hexdigest()
    return [critics[depth] for depth in model.DEPTHS], policy_sha


def input_features(parameters, observed_images, mean):
    observed = np.asarray(observed_images, dtype=np.float64)
    if observed.ndim != 2 or observed.shape[1] != 64 or len(observed) == 0 or not np.isfinite(observed).all():
        raise ValueError("expected observed images")
    if np.any(observed < 0) or np.any(observed > 1) or np.any(observed[:, model.MISSING] != 0):
        raise ValueError("unobserved pixels entered the inference API")
    return np.tanh((observed-mean) @ parameters["encoder_w"]+parameters["encoder_b"])


def readout(state, total, depth):
    final = 2*(state.boundary[:, 4:]-q.LOW)/q.SPAN-1
    mean = final if depth == 0 else total/depth
    return np.concatenate((mean, final), axis=1)


def infer_static(parameters, mean, arm, observed_images, depth):
    start = time.perf_counter()
    encoded = input_features(parameters, observed_images, mean)
    if arm == "direct":
        if depth != 0:
            raise ValueError("direct model has only its single exit")
        feature = np.tanh(encoded @ parameters["hidden_w"]+parameters["hidden_b"])
        expected_events, maximum_mass_error, work = 0., 0., 4
    else:
        if depth not in model.DEPTHS:
            raise ValueError("unregistered static exit")
        state = q.initial_state(parameters["body"], encoded, parameters.get("adapter"))
        total = np.zeros((len(encoded), 4))
        maximum_mass_error, expected_events = state.validate(), 0.
        for _ in range(depth):
            tick = q.step(parameters["body"], state, encoded)
            state = tick.state
            total += 2*(state.boundary[:, 4:]-q.LOW)/q.SPAN-1
            expected_events += float(tick.events.sum())
            maximum_mass_error = max(maximum_mass_error, state.validate())
        feature, work = readout(state, total, depth), 3+depth
    output = feature @ parameters["head_w"]+parameters["head_b"]
    n = len(encoded)
    return {"outputs": output, "exit_depth": np.full(n, depth, dtype=np.int64),
            "charged_work": np.full(n, work, dtype=np.int64),
            "controller_calls": np.zeros(n, dtype=np.int64),
            "qvi_tick_examples": n*depth if arm != "direct" else 0,
            "expected_first_passage_events": expected_events, "maximum_mass_error": maximum_mass_error,
            "wall_seconds": time.perf_counter()-start}


def infer_dynamic(parameters, mean, observed_images, critics):
    start = time.perf_counter()
    if len(critics) != 4 or "body" not in parameters:
        raise ValueError("dynamic policy requires the four-node QVI profile")
    encoded = input_features(parameters, observed_images, mean)
    n = len(encoded)
    indices = np.arange(n)
    state = q.initial_state(parameters["body"], encoded, parameters.get("adapter"))
    active_input = encoded
    total = np.zeros((n, 4))
    outputs = np.empty((n, 42))
    exits = np.full(n, -1, dtype=np.int64)
    calls = np.zeros(n, dtype=np.int64)
    work = np.ones(n, dtype=np.int64)
    expected_events, actual_tick_examples = 0., 0
    maximum_mass_error = state.validate()
    decision_records = []
    for j, depth in enumerate(model.DEPTHS):
        if len(indices) == 0:
            break
        costs = [ActionCost("Emit", 2, 0)]
        if j < 3:
            costs.append(ActionCost("Continue", model.DEPTHS[j+1]-depth, 3))
        visible = [VisibleState(state.boundary[i], state.active[i], state.age[i], state.escape[i],
                                total[i], active_input[i], depth, int(71-work[index]))
                   for i, index in enumerate(indices)]
        decisions = [critics[j].choose(s, costs, 1) for s in visible]
        choices = np.array([d.action_index for d in decisions], dtype=np.int64)
        calls[indices] += 1
        work[indices] += np.array([d.charged_units for d in decisions], dtype=np.int64)
        stopping = choices == 0
        features = readout(state, total, depth)
        outputs[indices[stopping]] = features[stopping] @ parameters["head_w"]+parameters["head_b"]
        exits[indices[stopping]] = depth
        decision_records.append({"depth": depth, "arrivals": len(indices), "emit": int(stopping.sum()),
                                 "continue": int((~stopping).sum())})
        continuing = ~stopping
        if not np.any(continuing):
            indices = indices[:0]
            break
        if j == 3:
            raise AssertionError("terminal policy tried to continue")
        indices = indices[continuing]
        state = q.State(*(a[continuing].copy() for a in state.arrays()))
        active_input, total = active_input[continuing], total[continuing]
        for _ in range(model.DEPTHS[j+1]-depth):
            tick = q.step(parameters["body"], state, active_input)
            state = tick.state
            total += 2*(state.boundary[:, 4:]-q.LOW)/q.SPAN-1
            expected_events += float(tick.events.sum())
            actual_tick_examples += len(indices)
            maximum_mass_error = max(maximum_mass_error, state.validate())
    if len(indices) or np.any(exits < 0) or np.any(work > 71):
        raise AssertionError("incomplete output or violated budget")
    if not np.array_equal(work, 3+exits+calls) or actual_tick_examples != int(exits.sum()):
        raise AssertionError("charged work differs from executed path")
    return {"outputs": outputs, "exit_depth": exits, "charged_work": work, "controller_calls": calls,
            "qvi_tick_examples": actual_tick_examples, "decision_records": decision_records,
            "expected_first_passage_events": expected_events, "maximum_mass_error": maximum_mass_error,
            "wall_seconds": time.perf_counter()-start}
