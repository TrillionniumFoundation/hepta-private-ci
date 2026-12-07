"""Probe state feedback separately from fixed-drive positivity and clock order.

The actual HCSN measurements are finite diagnostics, not a global contraction
certificate, task-benefit comparison or an experiment that trains hidden weights.
Every imported project source is verified against the sealed clock protocol.
"""

import argparse
import hashlib
import json
from pathlib import Path
import platform
import sys
import time

import numpy as np


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def counterexample():
    alpha, gain, duration = .9, 4., .025
    def rates(x):
        delta = alpha*np.tanh(gain*(x-.5))
        return 1+delta, 1-delta
    def fixed_generator_step(x, drive_state):
        a, b = rates(drive_state)
        equilibrium = a/(a+b)
        return equilibrium+(x-equilibrium)*np.exp(-(a+b)*duration)
    epsilon = 1e-6
    p, q = .5-epsilon, .5+epsilon
    fixed_gain = abs(fixed_generator_step(q, .5)-fixed_generator_step(p, .5))/(q-p)
    feedback_gain = abs(fixed_generator_step(q, q)-fixed_generator_step(p, p))/(q-p)
    analytic = np.exp(-2*duration)+alpha*gain/2*(1-np.exp(-2*duration))
    assert fixed_gain < 1 < feedback_gain and abs(feedback_gain-analytic) < 1e-9
    return dict(alpha=alpha, feedback_gain_parameter=gain, dt=duration, perturbation=epsilon,
        globally_positive_rate_interval=[1-alpha, 1+alpha], total_probability=1,
        continuous_equilibrium_derivative=alpha*gain-2,
        fixed_generator_measured_l1_gain=fixed_gain, feedback_measured_l1_gain=feedback_gain,
        feedback_analytic_local_gain=analytic,
        conclusion="positive mass-preserving frozen-drive operators can produce an expansive feedback map")


def candidate_bound(model, recurrent):
    # Column-generator and observation norms over the complete mass-one domain.
    feature_l1 = float(np.abs(model.features).sum(axis=1).max())
    recurrent_l1 = float(np.abs(recurrent).sum(axis=0).max())
    generator_lipschitz = 2*.004/(float(model.geo["dx"])*1.3)
    g = generator_lipschitz*feature_l1*recurrent_l1
    return 1+model.dt*g*(1+.5*model.dt*g)


def run(source, output):
    source, output = Path(source).resolve(), Path(output)
    protocol_path = source/"qualification/hcsn_continuation_20261207/clock_sensitivity/fresh_v2/PROTOCOL.json"
    protocol = json.loads(protocol_path.read_text())
    for relative, expected in protocol["source_sha256"].items():
        if sha(source/relative) != expected:
            raise ValueError("frozen source changed: "+relative)
    sensitivity = protocol_path.parent.parent
    sys.path.insert(0, str(sensitivity))
    from bounds import step_lipschitz
    from probe_mesh import promoted_model
    from positive_paired import paired_rate_function
    from positive_taylor import step as candidate_step
    from midpoint import drive_for

    table_root = sensitivity.parent
    tables = np.load(table_root/"frozen_tables.npz", allow_pickle=False)
    manifest = json.loads((table_root/"TABLES.json").read_text())
    original = np.load(table_root/"raw_norm_repair/artifacts/candidates_cap_1000.npz", allow_pickle=False)
    params = {key: original[f"860201__hidden__{key}"].astype(np.float64) for key in ("input", "bias", "recurrent")}
    output.mkdir(parents=True, exist_ok=False)
    specification = dict(schema="hepta.feedback-perturbation-protocol.v1", source_protocol_sha256=sha(protocol_path),
        probe_source_sha256=sha(__file__), source_sha256=protocol["source_sha256"],
        seed=934101, hidden_source_seed=860201, dt=.025, directions=16, epsilon=1e-6,
        recurrent_multipliers=[0., 1., 4., 16., 64., 256.], bias_profiles=["original", "centered_control"],
        profiles=["legacy64", "half_euler_full_cubic"], arms=[arm for arm in protocol["arms"] if arm != "tanh"],
        hidden_optimizer_steps=0, new_task_samples=0, confirmation_data_accessed=False,
        scope="finite feedback sensitivity over an admitted interior state; parameter perturbations are not learned candidates")
    (output/"PROTOCOL.json").write_text(json.dumps(specification, sort_keys=True, indent=2)+"\n")
    began, rows = time.perf_counter(), []
    for arm in specification["arms"]:
        model = promoted_model(arm, specification["dt"], tables, manifest)
        rng = np.random.default_rng(specification["seed"])
        center = .95*model.initial(1)+.05/model.state_size
        p = np.repeat(center, specification["directions"], axis=0)
        direction = rng.normal(size=p.shape)
        direction -= direction.mean(axis=-1, keepdims=True)
        direction /= np.abs(direction).sum(axis=(1, 2), keepdims=True)
        q = p+specification["epsilon"]*direction
        if q.min() <= 0:
            raise ArithmeticError("perturbation left the admitted interior")
        x = np.zeros((len(p), params["input"].shape[1]), dtype=np.float64)
        before = np.abs(p-q).sum(axis=(1, 2))
        for scale in specification["recurrent_multipliers"]:
            typed = {key: value.copy() for key, value in params.items()}
            typed["recurrent"] *= scale
            for bias_profile in specification["bias_profiles"]:
                typed["bias"] = (params["bias"].copy() if bias_profile == "original" else
                    -((center@model.features).reshape(1, -1)@typed["recurrent"].T)[0])
                for profile in specification["profiles"]:
                    def advance(state):
                        if profile == "legacy64":
                            u = drive_for(model, typed, x, (state@model.features).reshape(len(state), -1))
                            return model.step(state, u)[0]
                        return candidate_step(model, state, typed, x, full_order=3, half_order=1,
                                              rate_function=paired_rate_function(model))[0]
                    first, second = advance(p), advance(q)
                    measured = np.abs(first-second).sum(axis=(1, 2))/before
                    bound = (step_lipschitz(model, typed["recurrent"]) if profile == "legacy64" else
                             candidate_bound(model, typed["recurrent"]))
                    mass_error = max(float(np.abs(first.sum(-1)-1).max()), float(np.abs(second.sum(-1)-1).max()))
                    minimum = min(float(first.min()), float(second.min()))
                    if measured.max() > bound+1e-7 or mass_error > 1e-10 or minimum < -1e-12:
                        raise AssertionError("finite bound or probability-domain check failed")
                    rows.append(dict(arm=arm, recurrent_multiplier=scale, bias_profile=bias_profile,
                        profile=profile, directions=len(measured), measured_gains=measured.tolist(),
                        max_measured_l1_gain=float(measured.max()), bound=bound,
                        recurrent_l1=float(np.abs(typed["recurrent"]).sum(axis=0).max()),
                        maximum_mass_error=mass_error, minimum_state=minimum))
    result = dict(schema="hepta.feedback-perturbation-result.v1", analytic_counterexample=counterexample(), rows=rows,
        actual_state_steps=len(rows)*2, actual_paired_directions=len(rows)*specification["directions"],
        wall_seconds=time.perf_counter()-began, python=platform.python_version(), numpy=np.__version__,
        global_contraction_certificate=False, hidden_weights_trained=False,
        scope=specification["scope"])
    (output/"RESULT.json").write_text(json.dumps(result, sort_keys=True, indent=2)+"\n")
    (output/"MANIFEST.json").write_text(json.dumps({p.name: sha(p) for p in sorted(output.iterdir()) if p.is_file()}, indent=2)+"\n")
    print(json.dumps({key: result[key] for key in ("actual_state_steps", "actual_paired_directions", "wall_seconds", "analytic_counterexample")}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source")
    parser.add_argument("output")
    args = parser.parse_args()
    run(args.source, args.output)
