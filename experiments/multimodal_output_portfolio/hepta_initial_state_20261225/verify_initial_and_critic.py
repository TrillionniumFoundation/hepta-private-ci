"""Interface qualification on real QVI trajectories, not a task benchmark."""

import argparse
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import time

import numpy as np

import initial_encoder_math as enc
from moment_profile import MomentProfile
import qvi_batch as q
from visible_moment_critic import VisibleMomentCritic, frozen_continuation_targets
from visible_state import ActionCost, FEATURE_SIZE, VisibleState, visible_batch


def require_rejection(function):
    try:
        function()
    except ValueError:
        return
    raise AssertionError("invalid input was accepted")


def initial_checks(parameters):
    rng = np.random.default_rng(202612255)
    x = rng.normal(0, .3, (2, 5))
    adapter = rng.normal(0, .15, 2400)
    feature_bar = {d: rng.normal(size=(2, 8)) for d in (0, 8, 16)}
    observations = []
    for mode in ("ResetDeposit", "FullSimplex"):
        initial = enc.initial_map(parameters, x, adapter, mode)
        run = q.rollout(parameters[:76], x, 16, state=initial)
        terminal = q.State(*(rng.normal(size=a.shape) for a in initial.arrays()))
        dp, dx, state_bar = q.pullback(run, q.feature_cotangents(run, feature_bar), terminal)
        ep, ex, ea = enc.initial_vjp(parameters, x, adapter, state_bar, mode)
        ep[:76] += dp
        ex += dx.sum(axis=0)

        def loss(p, xx, aa):
            state = enc.initial_map(p, xx, aa, mode)
            trace = q.rollout(p[:76], xx, 16, state=state)
            value = sum(np.sum(trace.features(d) * bar) for d, bar in feature_bar.items())
            return value + sum(np.sum(v * b) for v, b in
                               zip(trace.state(16).arrays(), terminal.arrays()))

        for index in range(8):
            pp = np.zeros(166)
            pp[68:76] = rng.normal(size=8)
            xx = rng.normal(size=x.shape)
            aa = rng.normal(size=adapter.shape) / np.sqrt(2400)
            if index == 0:
                aa[48:] = 0  # Boundary and initial B3 branch.
            elif index == 1:
                aa[:48] = 0  # Mass simplex, including active/age/escape.
            expected = np.sum(ep * pp) + np.sum(ex * xx) + np.sum(ea * aa)
            for h in (2e-5, 1e-5):
                numeric = (loss(parameters+h*pp, x+h*xx, adapter+h*aa)
                           - loss(parameters-h*pp, x-h*xx, adapter-h*aa))/(2*h)
                scaled = abs(expected-numeric)/(1+abs(expected)+abs(numeric))
                observations.append({"mode": mode, "direction": index, "step": h,
                                     "analytic": float(expected), "central": float(numeric),
                                     "scaled_error": float(scaled)})
        if mode == "ResetDeposit" and np.any(ea[48:] != 0):
            raise AssertionError("unused warm-law parameters received cold-start gradients")
    maximum = max(row["scaled_error"] for row in observations)
    if maximum > 2e-6:
        raise AssertionError(f"initial-encoder chain error {maximum}")
    return {"comparisons": observations, "maximum_scaled_error": maximum}


def critic_checks(parameters):
    rng = np.random.default_rng(202612256)
    x = rng.normal(0, .4, (24, 5))
    trace = q.rollout(parameters[:76], x, 32)
    states = visible_batch(trace, 16, 54, x)
    profile = MomentProfile(4., -.04, 1.)
    labels = rng.integers(0, 10, len(x))
    images = rng.uniform(0, 1, (len(x), 64))
    image_head = rng.normal(0, .3, (8, 64))
    targets = np.empty((len(x), 2))
    for action, (depth, cost) in enumerate(((16, .0100), (32, .0185))):
        features = trace.features(depth)
        logits = features @ parameters[76:156].reshape(8, 10) + parameters[156:]
        probs = np.exp(logits - logits.max(axis=1, keepdims=True))
        probs /= probs.sum(axis=1, keepdims=True)
        decoded_image = q.sigmoid(features @ image_head)
        quality = 1 - np.mean((decoded_image-images)**2, axis=1)
        for i in range(len(x)):
            rewards = .5*(np.arange(10) == labels[i]) + .5*quality[i] - cost
            targets[i, action] = profile.atom_target(rewards, probs[i])
    critic = VisibleMomentCritic.fit(states, targets, profile, 64, 71,
                                    ("Emit", "Advance"), "fixed-Emit-at-depth32", ridge=1.)
    predicted, _ = critic.predict(states)
    fit_mse = float(np.mean((predicted-targets)**2))
    constant_mse = float(np.mean((targets-targets.mean(axis=0))**2))
    if fit_mse >= constant_mse:
        raise AssertionError("actual moment regression did not improve its training residual")
    costs = (ActionCost("Emit", 2, 0), ActionCost("Advance", 16, 3))
    decisions = [critic.choose(s, costs, 1) for s in states]
    snapshot = predicted.copy()
    targets[:] = profile.floor  # Trained inference must retain no target references.
    if not np.array_equal(snapshot, critic.predict(states)[0]):
        raise AssertionError("offline targets affected already-frozen inference")
    blocked = replace(states[0], remaining_budget=2)
    before = blocked.active.copy()
    require_rejection(lambda: critic.choose(blocked, costs, 1))
    if not np.array_equal(before, blocked.active):
        raise AssertionError("rejected action mutated physical state")
    only_emit = critic.choose(replace(states[0], remaining_budget=3), costs, 1)
    if (only_emit.action, only_emit.charged_units, only_emit.remaining_after) != ("Emit", 3, 0):
        raise AssertionError("controller/decoder admission or accounting error")
    payload = {name: getattr(states[0], name) for name in states[0].__dataclass_fields__}
    payload["label"] = 7
    require_rejection(lambda: VisibleState.from_payload(payload))
    parent = frozen_continuation_targets([.4, .4], [[.1, .9], [.9, .1]], [0, 0])
    if not np.array_equal(parent[:, 1], [.1, .9]):
        raise AssertionError("clairvoyant child selection entered parent targets")
    law = MomentProfile(4., -1., 1.)
    moment = law.atom_target([.33, .83], [.5, .5])
    actual_ce = float(law.values(moment))
    if not actual_ce < .58:
        raise AssertionError("random token reward was replaced by its mean")
    gross, fee = np.array([0., 1.]), np.array([0., 1.])
    net_ce = float(law.values(law.atom_target(gross-fee, [.5, .5])))
    separate_fee = float(law.values(law.atom_target(gross, [.5, .5]))) - fee.mean()
    if abs(net_ce) > 1e-14 or abs(net_ce-separate_fee) < .1:
        raise AssertionError("correlated cost was incorrectly separated")
    observed_error = 0.
    for epsilon in (0., .001, .1, .9):
        bound = profile.value_error_bound(epsilon)
        for left in np.linspace(profile.floor, 1., 20):
            for right in (max(profile.floor, left-epsilon), min(1., left+epsilon)):
                difference = abs(float(profile.values(left)-profile.values(right)))
                observed_error = max(observed_error, difference)
                if difference > bound + 1e-14:
                    raise AssertionError("moment-to-value error bound failed")
    return {"qualification_only": True, "training_states": len(states),
            "feature_dimension": FEATURE_SIZE, "joint_moment_training_mse": fit_mse,
            "constant_moment_training_mse": constant_mse,
            "chosen_action_counts": {name: sum(d.action == name for d in decisions)
                                     for name in ("Emit", "Advance")},
            "joint_categorical_ce": actual_ce, "mean_quality_plugin": .58,
            "correlated_cost_actual_ce": net_ce, "incorrect_mean_cost_value": separate_fee,
            "maximum_checked_value_error": observed_error,
            "targets_absent_from_inference": True, "no_generalization_claim": True}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--teacher", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    files = [Path(__file__).with_name(name) for name in
             ("qvi_batch.py", "initial_encoder_math.py", "visible_state.py",
              "moment_profile.py", "visible_moment_critic.py", Path(__file__).name)]
    hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    raw = args.teacher.read_bytes()
    if len(raw) != 1526 or raw[:8] != b"HCSNQ001":
        raise ValueError("invalid retained native teacher fixture")
    parameters = np.frombuffer(raw, dtype="<f8", count=166, offset=198).copy()
    start = time.perf_counter()
    result = {"schema": "hepta.initial-and-critic.qualification.v1",
              "source_sha256": hashes,
              "teacher_sha256": hashlib.sha256(raw).hexdigest(),
              "initial_chain": initial_checks(parameters), "critic": critic_checks(parameters)}
    result["wall_seconds"] = time.perf_counter()-start
    if hashes != {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in files}:
        raise RuntimeError("source changed during qualification")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    print(json.dumps({"output": str(args.output), "wall_seconds": result["wall_seconds"],
                      "initial_chain_maximum_error": result["initial_chain"]["maximum_scaled_error"],
                      "critic": result["critic"]}, allow_nan=False))


if __name__ == "__main__":
    main()
