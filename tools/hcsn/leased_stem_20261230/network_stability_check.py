"""Real-forward finite diagnostics, not a global or F64 contraction proof.

No existing model, owner, task, runtime, or manifest is changed. The authored
stress model is labeled separately from the unchanged default direct profile.
"""
import argparse
from dataclasses import replace
import hashlib
import json
import math
from pathlib import Path
import platform
import time

import numpy as np

from .model import Stem, affine_coefficients, immutable

ROOT = Path(__file__).resolve().parent
REPOSITORY = ROOT.parents[2]
FORWARD_CALLS = {}


def sources():
    paths = [Path(__file__), ROOT / "model.py", ROOT / "owner.py", ROOT / "task.py",
             ROOT / "hia_kernel.py", ROOT / "affine_step.hepta",
             ROOT.parent / "direct_stem_20261227/program.py",
             ROOT.parent / "direct_stem_20261227/source_profiles.py",
             ROOT.parent / "direct_stem_20261227/upstream/config.py",
             ROOT.parent / "foundation_20261227/artifacts.py",
             ROOT.parent / "theta_memory_20261229/memory.py"]
    return {str(p.relative_to(REPOSITORY)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in paths}


def step(model, inputs, state, elapsed):
    result = model.step(inputs, state, elapsed=elapsed)
    FORWARD_CALLS[model.identity] = FORWARD_CALLS.get(model.identity, 0) + 1
    return result


def vector(state):
    return np.r_[np.concatenate([np.r_[b, a] for b, a in zip(state.boundary, state.ready)]),
                 state.memory.ravel()]


def state_from_vector(model, values, template=None):
    template = model.initial() if template is None else template
    c = model.config
    shaped = np.asarray(values[:2*c.layers*c.width]).reshape(c.layers, 2, c.width)
    return replace(template, core_id=model.core_id,
                   boundary=immutable(shaped[:, 0]), ready=immutable(shaped[:, 1]),
                   memory=immutable(values[2*c.layers*c.width:].reshape(template.memory.shape)))


def state_pair(model):
    initial = model.initial()
    return tuple(replace(initial, boundary=immutable(np.full_like(initial.boundary, value)),
                         ready=immutable(np.full_like(initial.ready, value))) for value in (.1, .9))


def layer_coefficients(model, hidden, layer):
    c, p = model.config, f"blocks.{layer}."
    u = hidden / np.sqrt(np.mean(hidden*hidden)+c.rms_eps)
    pre = {k: model.core[p+k+".weight"] @ u + model.core[p+k+".bias"]
           for k in ("drive", "time", "gate")}
    return affine_coefficients(pre["drive"], pre["time"], c.dt_min, c.dt_max), pre["gate"]


def centered_frontier(model):
    """Construct valid old b making each next b near .375; weights unchanged."""
    c, state = model.config, model.initial()
    hidden = model.core["input_projection.bias"].astype(float).copy()
    boundary = []
    for layer in range(c.layers):
        p = f"blocks.{layer}."
        q, gate = layer_coefficients(model, hidden, layer)
        old_b = (.375-q["g"]*state.ready[layer]-q["rb"])/q["db"]
        boundary.append(old_b)
        b = q["db"]*old_b+q["g"]*state.ready[layer]+q["rb"]
        mix = 6*(b-.375)/(1+np.exp(-np.clip(gate, -700, 700)))
        hidden += c.effective_residual_scale*(model.core[p+"out.weight"] @ mix+model.core[p+"out.bias"])
    result = replace(state, boundary=immutable(boundary))
    model.validate_state(result)
    return result


def stress_model(base):
    """Explicit finite lower-output gain and reference-point bias cancellation."""
    c, state, p = base.config, base.initial(), "blocks.0."
    hidden = base.core["input_projection.bias"].astype(float)
    q, gate = layer_coefficients(base, hidden, 0)
    b = q["db"]*state.boundary[0]+q["g"]*state.ready[0]+q["rb"]
    mix = 6*(b-.375)/(1+np.exp(-np.clip(gate, -700, 700)))
    core = {k: v.copy() for k, v in base.core.items()}
    core[p+"out.weight"] *= np.float32(64.)
    core[p+"out.bias"] = np.asarray(
        -core[p+"out.weight"] @ mix-hidden/c.effective_residual_scale, dtype="<f4")
    model = Stem(c, core, base.readout, base.rates, base.memory_weights,
                 parent=base.identity, contract="finite-weight-network-stress-only-v1")
    cancelled = hidden+c.effective_residual_scale*(core[p+"out.weight"] @ mix+core[p+"out.bias"])
    return model, dict(
        interpretation="Explicit authored stress weights, not default behavior or learned weights.",
        lower_out_weight_multiplier=64.,
        bias_rule="F32(-W_out_scaled @ baseline_mix - baseline_hidden/residual_scale)",
        baseline_next_hidden_linf=float(np.max(abs(cancelled))),
        changed_arrays={k: dict(shape=list(core[k].shape),
                               sha256=hashlib.sha256(core[k].tobytes()).hexdigest(),
                               max_absolute_value=float(np.max(abs(core[k]))))
                        for k in (p+"out.weight", p+"out.bias")})


def finite_jacobian(model, inputs, initial, elapsed, epsilon):
    point = vector(initial)
    jac = np.empty((len(point), len(point)))
    for j in range(len(point)):
        perturb = np.zeros_like(point)
        perturb[j] = epsilon
        _, a, _ = step(model, inputs, state_from_vector(model, point-perturb, initial), elapsed)
        _, b, _ = step(model, inputs, state_from_vector(model, point+perturb, initial), elapsed)
        jac[:, j] = (vector(b)-vector(a))/(2*epsilon)
    return jac


def jacobian_summary(model, jac, elapsed):
    c = model.config
    edges = [2*c.width*i for i in range(c.layers+1)]+[len(jac)]
    spans = [slice(a, b) for a, b in zip(edges[:-1], edges[1:])]
    norms = [[float(np.max(np.sum(abs(jac[a, b]), axis=1))) for b in spans] for a in spans]
    forbidden = max(float(np.max(abs(jac[spans[i], spans[j]])))
                    for i in range(len(spans)) for j in range(i+1, len(spans)))
    expected_theta = np.diag(np.tile(np.exp(-model.rates*elapsed), 4))
    return dict(block_induced_linf_norms=norms,
                upper_layer_to_lower_layer_max_absolute_entry=forbidden,
                renewal_diagonal_block_induced_linf=[norms[i][i] for i in range(c.layers)],
                proposed_real_arithmetic_diagonal_bound=math.exp(-c.dt_min/2),
                theta_diagonal_block_formula_max_absolute_error=float(
                    np.max(abs(jac[spans[-1], spans[-1]]-expected_theta))),
                renewal_induced_linf=float(np.max(np.sum(abs(jac[:edges[-2], :edges[-2]]), axis=1))),
                complete_continuous_state_induced_linf=float(np.max(np.sum(abs(jac), axis=1))),
                jacobian_f64_sha256=hashlib.sha256(jac.astype("<f8").tobytes()).hexdigest())


def trajectory(model, name, inputs, a, b, elapsed, steps):
    initial_a, initial_b = vector(a).tolist(), vector(b).tolist()
    curves = dict(boundary_by_layer=[], ready_by_layer=[], renewal_linf=[],
                  theta_linf=[], complete_state_linf=[], readout_linf=[])
    for i in range(steps+1):
        db, da = np.max(abs(a.boundary-b.boundary), axis=1), np.max(abs(a.ready-b.ready), axis=1)
        renewal, theta = max(float(np.max(db)), float(np.max(da))), float(np.max(abs(a.memory-b.memory)))
        curves["boundary_by_layer"].append(db.tolist())
        curves["ready_by_layer"].append(da.tolist())
        curves["renewal_linf"].append(renewal)
        curves["theta_linf"].append(theta)
        curves["complete_state_linf"].append(max(renewal, theta))
        if i != steps:
            ya, a, _ = step(model, inputs, a, elapsed)
            yb, b, _ = step(model, inputs, b, elapsed)
            curves["readout_linf"].append(float(np.max(abs(ya-yb))))
    errors = curves["renewal_linf"]
    gains = [now/old if old else None for old, now in zip(errors[:-1], errors[1:])]
    resolved = [g for g, old in zip(gains, errors) if g is not None and old > 1e-12]
    return dict(name=name, model=model.identity, fixed_input=inputs.tolist(), exact_receipt=False,
                steps=steps, elapsed_per_event=elapsed,
                initial_continuous_state_a=initial_a, initial_continuous_state_b=initial_b,
                final_renewal_linf=errors[-1],
                peak_renewal_relative_to_initial=max(errors)/errors[0] if errors[0] else None,
                maximum_step_gain_when_previous_error_above_1e_minus_12=max(resolved, default=None),
                raw_step_gain_including_roundoff=gains, curves=curves)


def theta_experiment(model, name, intervals):
    a, b = model.initial(), model.initial()
    a = replace(a, memory=immutable(np.full_like(a.memory, .2)))
    b = replace(b, memory=immutable(np.full_like(b.memory, .8)))
    start_a, start_b, initial_difference = a.memory.copy(), b.memory.copy(), b.memory-a.memory
    total, error, renewal_error, unchanged, rows = 0., 0., 0., True, []
    for elapsed in intervals:
        ya, a, _ = step(model, np.zeros(32), a, elapsed)
        yb, b, _ = step(model, np.zeros(32), b, elapsed)
        total += elapsed
        predicted, actual = initial_difference*np.exp(-model.rates*total), b.memory-a.memory
        error = max(error, float(np.max(abs(actual-predicted))))
        renewal_error = max(renewal_error, float(np.max(abs(a.boundary-b.boundary))),
                            float(np.max(abs(a.ready-b.ready))))
        unchanged = unchanged and np.array_equal(a.memory, start_a) and np.array_equal(b.memory, start_b)
        rows.append(dict(total_elapsed=total, observed_theta_linf=float(np.max(abs(actual))),
                         predicted_theta_linf=float(np.max(abs(predicted))),
                         mem_readout_linf=float(np.max(abs(ya[4:8]-yb[4:8])))))
    return dict(name=name, intervals=intervals, model=model.identity,
                interpretation="Equal renewal states/forcing isolate initial theta-state differences.",
                initial_theta_linf=float(np.max(abs(initial_difference))),
                initial_memory_arrays_preserved_every_step=bool(unchanged),
                renewal_difference_max=renewal_error, formula_max_absolute_residual=error,
                final_mode_differences=actual.tolist(), predicted_final_mode_differences=predicted.tolist(), rows=rows)


def floating_point_counterexample(model):
    initial = model.initial()
    low, high, fixed_ready = .27755944233037777, .2775594423303778, .7112441666525984
    boundary, ready = initial.boundary.copy(), initial.ready.copy()
    boundary[0, 0], ready[0, 0] = low, fixed_ready
    a = replace(initial, boundary=immutable(boundary), ready=immutable(ready))
    boundary[0, 0] = high
    b = replace(initial, boundary=immutable(boundary), ready=immutable(ready))
    rows, fixed = [], True
    for i in range(129):
        av, bv = float(a.boundary[0, 0]), float(b.boundary[0, 0])
        fixed = fixed and av == low and bv == high and a.ready[0, 0] == fixed_ready and b.ready[0, 0] == fixed_ready
        rows.append(dict(step=i, low_boundary=av, high_boundary=bv, channel_difference=bv-av,
                         renewal_linf=float(np.max(abs(vector(a)[:256]-vector(b)[:256])))))
        if i != 128:
            _, a, _ = step(model, np.zeros(32), a, 1.)
            _, b, _ = step(model, np.zeros(32), b, 1.)
    return dict(model=model.identity, origin="Independent reviewer supplied this legal-state witness.",
                interpretation="Adjacent F64 fixed channel values defeat strict implementation contraction; not a counterexample to the ideal-real theorem.",
                input=[0.]*32, elapsed=1., steps=128, low_hex=low.hex(), high_hex=high.hex(),
                ready_hex=fixed_ready.hex(), boundaries_are_adjacent_f64=bool(np.nextafter(low, np.inf) == high),
                both_channel_values_fixed_every_step=bool(fixed), rows=rows)


def native_witness(path, model):
    raw = path.read_bytes()
    data = json.loads(raw)
    if (data["model_identity"] != model.identity
            or data["model_source_sha256"] != hashlib.sha256((ROOT / "model.py").read_bytes()).hexdigest()
            or data["hia_source_sha256"] != hashlib.sha256((ROOT / "affine_step.hepta").read_bytes()).hexdigest()
            or not data["both_trajectories_fixed_bitwise"]
            or not all(row["both_fixed"] for row in data["trajectory"])):
        raise ValueError("native reviewer witness does not match this source/model or its stated result")
    return dict(execution="Independent reviewer artifact; not included in this script's forward counter.",
                path=str(path), artifact_sha256=hashlib.sha256(raw).hexdigest(), data=data)


def main(output, native_path):
    start, source_before = time.perf_counter(), sources()
    base = Stem.direct("smoke", backend="numpy")
    stress, stress_description = stress_model(base)
    rng = np.random.default_rng(20261230)
    fixed_input = rng.uniform(-.6, .6, 32)
    interior = state_from_vector(base, rng.uniform(.15, .85, len(vector(base.initial()))))
    points = [("default_zero_input_initial", base, np.zeros(32), base.initial()),
              ("default_fixed_random_input_interior", base, fixed_input, interior),
              ("default_zero_residual_frontier", base, np.zeros(32), centered_frontier(base)),
              ("authored_stress_zero_input_initial", stress, np.zeros(32), stress.initial())]
    derivatives, stress_jac = [], None
    for name, model, inputs, state in points:
        coarse = finite_jacobian(model, inputs, state, .25, 1e-5)
        fine = finite_jacobian(model, inputs, state, .25, 1e-6)
        derivatives.append(dict(name=name, model=model.identity, fixed_input=inputs.tolist(),
                                continuous_state=vector(state).tolist(), elapsed=.25,
                                central_difference_epsilons=[1e-5, 1e-6],
                                coarse=jacobian_summary(model, coarse, .25),
                                fine=jacobian_summary(model, fine, .25),
                                coarse_fine_max_absolute_difference=float(np.max(abs(coarse-fine)))))
        if model is stress:
            stress_jac = fine
        print(json.dumps({"completed": name}), flush=True)
    lower_to_higher = stress_jac[128:256, :64]
    row = int(np.argmax(np.sum(abs(lower_to_higher), axis=1)))
    direction = np.sign(lower_to_higher[row])
    a, b = stress.initial(), stress.initial()
    perturbed = b.boundary.copy()
    perturbed[0] += 1e-6*direction
    b = replace(b, boundary=immutable(perturbed))
    stress_description.update(dict(witness_higher_component=row, lower_boundary_direction=direction.tolist(),
                                   perturbation=1e-6, lower_to_higher_selected_row_l1=float(np.sum(abs(lower_to_higher[row])))))
    tracks = [trajectory(stress, "authored_stress_small_perturbation", np.zeros(32), a, b, .25, 768)]
    for name, inputs in (("default_zero_input_extremes", np.zeros(32)),
                         ("default_fixed_random_input_extremes", fixed_input)):
        left, right = state_pair(base)
        tracks.append(trajectory(base, name, inputs, left, right, .25, 768))
    left, right = state_pair(base)
    bmat, amat = right.boundary.copy(), right.ready.copy()
    bmat[0], amat[0] = left.boundary[0], left.ready[0]
    right = replace(right, boundary=immutable(bmat), ready=immutable(amat))
    tracks.append(trajectory(base, "upper_layer_change_lower_layer_unchanged", fixed_input, left, right, .25, 512))
    theta = [theta_experiment(base, "zero_elapsed_negative_control", [0.]*128),
             theta_experiment(base, "positive_elapsed_one", [1.]*512),
             theta_experiment(base, "positive_elapsed_thousand", [1000.]*64),
             theta_experiment(base, "positive_summable_elapsed", [2.**(-i) for i in range(1, 65)])]
    rounding = floating_point_counterexample(base)
    independent_native = native_witness(native_path, base) if native_path else None
    if source_before != sources():
        raise RuntimeError("sources changed during diagnostics; mixed-source result not published")
    errors, zero = tracks[0]["curves"]["renewal_linf"], theta[0]
    checks = dict(source_files_unchanged=True,
        sampled_forbidden_layer_derivatives_are_zero=all(
            d["fine"]["upper_layer_to_lower_layer_max_absolute_entry"] == 0 for d in derivatives),
        sampled_diagonal_blocks_within_proposed_real_bound=all(
            max(d["fine"]["renewal_diagonal_block_induced_linf"]) <= math.exp(-base.config.dt_min/2)+1e-7 for d in derivatives),
        actual_upper_layer_perturbation_preserves_lower_trajectory=all(
            b[0] == 0 and a[0] == 0 for b, a in zip(tracks[-1]["curves"]["boundary_by_layer"], tracks[-1]["curves"]["ready_by_layer"])),
        theta_zero_elapsed_preserves_initial_difference=zero["initial_memory_arrays_preserved_every_step"],
        theta_formula_agrees_to_1e_minus_12=all(t["formula_max_absolute_residual"] < 1e-12 for t in theta),
        explicit_stress_first_step_amplifies_unweighted_max=errors[1] > errors[0],
        f64_adjacent_fixed_point_negative_control_reproduced=rounding["both_channel_values_fixed_every_step"])
    report = dict(schema="hepta.hcsn.network-stability-finite-diagnostic.v1",
        scope="Finite CPU diagnostics, not a global stability or floating-point error proof.",
        state_order=["layer0(boundary[64],ready[64])", "layer1(boundary[64],ready[64])", "theta[4,15]"],
        excluded_coordinates=["cursor", "physical_time", "exact receipt register (disabled)"],
        source_sha256=source_before, environment=dict(python=platform.python_version(), numpy=np.__version__, machine=platform.machine()),
        default_model=dict(identity=base.identity, core=base.core_id, runtime=base.runtime,
                           config=json.loads(base.config_json), exact_receipt=base.exact_receipt,
                           theta_rates=base.rates.tolist(), theta_weights=base.memory_weights.tolist()),
        authored_stress_model=dict(identity=stress.identity, core=stress.core_id, **stress_description),
        finite_differences=derivatives, actual_trajectories=tracks, theta_experiments=theta,
        f64_counterexample=rounding, independent_native_f64_witness=independent_native,
        actual_forward_calls=FORWARD_CALLS, elapsed_seconds=time.perf_counter()-start, checks=checks,
        limitations=["Only the recorded two-layer width-64 finite points and trajectories were evaluated.",
            "Finite differences do not prove a global Lipschitz constant or rounding-error bound.",
            "Stress parameters are explicit and are not attributed to the unchanged default weights.",
            "Raw distances and gains near roundoff are retained; resolved-gain summaries are labeled separately.",
            "A sampled diagonal-block bound does not prove unweighted whole-network max contraction.",
            "elapsed controls theta memory; renewal has a separate positive input-conditioned dt.",
            "Positive summable elapsed intervals do not give unbounded physical time.",
            "Adjacent F64 fixed values exclude strict implementation contraction at arbitrary precision.",
            "Native evidence, if supplied, is independently executed reviewer data, not new HIA execution here.",
            "No GPU training, device authority or production recovery claim is made."])
    Path(output).write_text(json.dumps(report, indent=2, sort_keys=True, allow_nan=False)+"\n")
    print(json.dumps(dict(output=str(output), checks=checks, stress_first_step_gain=errors[1]/errors[0],
                          actual_forward_calls=sum(FORWARD_CALLS.values()), elapsed_seconds=report["elapsed_seconds"]), indent=2), flush=True)
    if not all(checks.values()):
        raise SystemExit("A finite diagnostic check failed; inspect saved evidence.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "NETWORK_STABILITY_CHECK.json")
    parser.add_argument("--native-witness", type=Path)
    args = parser.parse_args()
    main(args.output, args.native_witness)
