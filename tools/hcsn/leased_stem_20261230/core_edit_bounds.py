"""Ideal core-state drift formulas and finite forward checks, not certification.

F64 evaluates the symbolic bounds without outward rounding. Versions receive
their own core_id on identical numeric states for mathematical comparison;
this does not perform or authorize a live Owner state migration.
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
import scipy

from .model import Stem, immutable
from .network_stability_bounds import evaluate as stability_formula
from .task import authored_seed

ROOT = Path(__file__).resolve().parent
EXPECTED_MODEL_SHA = "9a43c839ee50747c1157ec40f3a5eb969a3ab822f1e8d7de2ee4f64bd91f484b"
FORWARD_CALLS = 0
SITES = ("drive", "time", "gate", "out")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def sources():
    paths = [Path(__file__), *[ROOT/name for name in
        ("model.py", "owner.py", "task.py", "hia_kernel.py", "affine_step.hepta",
         "network_stability_bounds.py")],
        ROOT.parent/"direct_stem_20261227/program.py",
        ROOT.parent/"direct_stem_20261227/source_profiles.py",
        ROOT.parent/"direct_stem_20261227/upstream/config.py",
        ROOT.parent/"direct_stem_20261227/upstream/model.py",
        ROOT.parent/"foundation_20261227/artifacts.py",
        ROOT.parent/"theta_memory_20261229/memory.py"]
    return {str(p.relative_to(ROOT.parents[2])): sha(p) for p in paths}


def linf(value):
    value = np.asarray(value, dtype=np.float64)
    return float(np.max(np.sum(abs(value), axis=1))) if value.ndim == 2 else float(np.max(abs(value)))


def delta(old, new):
    return np.asarray(new, dtype=np.float64)-np.asarray(old, dtype=np.float64)


def same_domain(old, new):
    if (old.config_json != new.config_json or old.encoder != new.encoder
            or old.backend != new.backend or old.exact_receipt or new.exact_receipt
            or not np.array_equal(old.rates, new.rates)
            or not np.array_equal(old.memory_weights, new.memory_weights)):
        raise ValueError("same config, encoder, backend, theta spectrum/weights and disabled receipt required")
    if old.contract != new.contract or not np.array_equal(old.readout, new.readout):
        raise ValueError("these diagnostic profiles must change only core parameters")


def replace_core(base, core):
    return Stem(base.config, core, base.readout, base.rates, base.memory_weights,
                encoder=base.encoder, backend=base.backend, parent=base.identity,
                contract=base.contract, exact_receipt=base.exact_receipt)


def common_norm(old, new):
    a, b = stability_formula(old), stability_formula(new)
    cross = np.maximum(a["cross_lipschitz"], b["cross_lipschitz"])
    rho = math.exp(-old.config.dt_min/2)
    k = float(np.max(np.sum(cross, axis=1)))
    epsilon = min(1., (1-rho)/(2*k)) if k else 1.
    weights = [epsilon**i for i in range(old.config.layers)]
    return dict(scope="renewal only; one common multiplied-weight max norm",
                rho=rho, R=math.sqrt(old.config.width/old.config.rms_eps),
                old_cross_lipschitz=a["cross_lipschitz"], new_cross_lipschitz=b["cross_lipschitz"],
                shared_cross_lipschitz=cross.tolist(), K=k, epsilon=epsilon, weights=weights,
                q=rho+epsilon*k, norm_equivalence_factor=1/min(weights),
                old_layer_bounds=a["layer_bounds"], new_layer_bounds=b["layer_bounds"])


def drift_formula(old, new, common, capped):
    c = old.config
    root_d, r, span = math.sqrt(c.width), abs(c.effective_residual_scale), c.dt_max-c.dt_min
    h = linf(delta(old.core["input_projection.weight"], new.core["input_projection.weight"]))
    h += linf(delta(old.core["input_projection.bias"], new.core["input_projection.bias"]))
    initial_h, layers = h, []
    for i in range(c.layers):
        p, u = f"blocks.{i}.", common["R"]*h
        if capped:
            u = min(u, 2*root_d)
        terms = {}
        for site in SITES:
            wa, wb = old.core[p+site+".weight"], new.core[p+site+".weight"]
            ba, bb = old.core[p+site+".bias"], new.core[p+site+".bias"]
            dw, db = linf(delta(wa, wb)), linf(delta(ba, bb))
            n = min(linf(wa), linf(wb))
            terms[site] = dict(minimum_matrix_norm=n, delta_matrix_norm=dw,
                               delta_bias_norm=db)
            if site != "out":
                gamma = root_d*dw+db
                terms[site].update(gamma=gamma, preactivation_drift=n*u+gamma)
        dt = span*(min(1., terms["time"]["preactivation_drift"]/4) if capped
                   else terms["time"]["preactivation_drift"]/4)
        e, gate = (81/32)*terms["drive"]["preactivation_drift"]+dt, terms["gate"]["preactivation_drift"]/4
        if capped:
            e, gate = min(1., e), min(1., gate)
        mix = 6*e+(15/4)*gate
        if capped:
            mix = min(6., mix)
        out = terms["out"]
        out["branch_drift_bound"] = (out["minimum_matrix_norm"]*mix
                                     +(15/4)*out["delta_matrix_norm"]+out["delta_bias_norm"])
        next_h = h+r*out["branch_drift_bound"]
        layers.append(dict(layer=i, incoming_hidden_bound=h, normalized_input_bound=u,
                           parameter_terms=terms, internal_duration_bound=dt,
                           renewal_state_bound=e, gate_value_bound=gate,
                           mix_bound=mix, outgoing_hidden_bound=next_h))
        h = next_h
    bounds = [row["renewal_state_bound"] for row in layers]
    return dict(domain_caps_used=capped, input_projection_bound=initial_h, layers=layers,
                per_layer_state_bounds=bounds,
                weighted_D=max(w*e for w, e in zip(common["weights"], bounds)),
                unweighted_state_bound=max(bounds), final_hidden_bound=h)


def micro_edit(base, amplitude):
    core = {k: v.copy() for k, v in base.core.items()}
    edits = [("input_projection.weight", (0, 0), 1), ("input_projection.bias", (0,), -1)]
    for i in range(base.config.layers):
        for site, coordinate, direction in [
                ("drive.weight", (0, 0), 1), ("drive.bias", (0,), -1),
                ("time.weight", (5, 3), -1), ("time.bias", (1,), 1),
                ("gate.weight", (2, 1), 1), ("gate.bias", (2,), -1),
                ("out.weight", (3, 2), -1), ("out.bias", (4,), 1)]:
            edits.append((f"blocks.{i}."+site, coordinate, direction))
    path = []
    for name, index, direction in edits:
        before = float(core[name][index])
        core[name][index] = np.float32(before+amplitude*direction)
        path.append(dict(parameter=name, index=list(index), requested_delta=amplitude*direction,
                         materialized_delta=float(core[name][index])-before))
    return replace_core(base, core), dict(path_amplitude=amplitude, changes=path)


def cases(base):
    rng, initial = np.random.default_rng(20261230), base.initial()
    interior = replace(initial, boundary=immutable(rng.uniform(.1, .9, initial.boundary.shape)),
                       ready=immutable(rng.uniform(.1, .9, initial.ready.shape)),
                       memory=immutable(rng.uniform(.1, .9, initial.memory.shape)))
    low = replace(initial, boundary=immutable(np.zeros_like(initial.boundary)),
                  ready=immutable(np.ones_like(initial.ready)))
    high = replace(initial, boundary=immutable(np.ones_like(initial.boundary)),
                   ready=immutable(np.zeros_like(initial.ready)))
    x, alternating = rng.uniform(-.7, .7, 32), np.tile([-1., 1.], 16)
    return [("zero_elapsed_initial", np.zeros(32), initial, 0.),
            ("zero_input_initial", np.zeros(32), initial, 1.),
            ("positive_box_corner", np.ones(32), low, .25),
            ("alternating_zero_elapsed", alternating, high, 0.),
            ("interior_short_elapsed", x, interior, .001),
            ("interior_long_elapsed", -x, interior, 1000.)]


def actual_pair(old, new, case, common, bound, output_control=False):
    global FORWARD_CALLS
    name, x, state, elapsed = case
    # Separate valid identities at identical numeric coordinates, not live adoption.
    ya, a, ka = old.step(x, state, elapsed=elapsed)
    FORWARD_CALLS += 1
    yb, b, kb = new.step(x, replace(state, core_id=new.core_id), elapsed=elapsed)
    FORWARD_CALLS += 1
    db, da = np.max(abs(a.boundary-b.boundary), axis=1), np.max(abs(a.ready-b.ready), axis=1)
    layer_error, theta_error = np.maximum(db, da), np.max(abs(a.memory-b.memory), axis=0)
    theta_bound = -np.expm1(-old.rates*elapsed)*bound["per_layer_state_bounds"][-1]
    tolerance = 1e-11  # Diagnostic comparison tolerance, not a certified F64 error budget.
    observed = float(np.max(np.asarray(common["weights"])*layer_error))
    result = dict(case=name, elapsed=elapsed, boundary_by_layer=db.tolist(),
                  ready_by_layer=da.tolist(), renewal_by_layer=layer_error.tolist(),
                  weighted_renewal_observed=observed, weighted_renewal_bound=bound["weighted_D"],
                  theta_observed_by_mode=theta_error.tolist(), theta_bound_by_mode=theta_bound.tolist(),
                  theta_observed_linf=float(np.max(theta_error)), theta_bound_linf=float(np.max(theta_bound)),
                  finite_sample_matches_formula=bool(
                      np.all(layer_error <= np.asarray(bound["per_layer_state_bounds"])+tolerance)
                      and observed <= bound["weighted_D"]+tolerance
                      and np.all(theta_error <= theta_bound+tolerance)))
    if output_control:
        result["output_negative_control"] = dict(
            continuous_state_difference=max(float(np.max(layer_error)), float(np.max(theta_error))),
            final_hidden_difference=float(np.max(abs(ka[:old.config.width]-kb[:old.config.width]))),
            readout_difference=float(np.max(abs(ya-yb))),
            interpretation="Output difference is outside the continuous-state D bound.")
    return result


def main(output, proof_source, execution_context):
    started, frozen = time.perf_counter(), sources()
    if sha(ROOT/"model.py") != EXPECTED_MODEL_SHA:
        raise ValueError("model source differs from the explicitly reviewed version")
    base, seed = Stem.direct("smoke", backend="numpy"), authored_seed()
    small_a, path_a = micro_edit(base, 1e-8)
    small_b, path_b = micro_edit(base, 1e-6)
    seed_core = replace_core(base, seed.core)
    core = {k: v.copy() for k, v in base.core.items()}
    last_bias = f"blocks.{base.config.layers-1}.out.bias"
    core[last_bias][0] += np.float32(.125)
    output_only = replace_core(base, core)
    profiles = [("unchanged_control", base, {}),
                ("micro_1e_minus_8", small_a, path_a), ("micro_1e_minus_6", small_b, path_b),
                ("authored_seed_core_only", seed_core,
                 dict(source_authored_seed=seed.identity, source_core=seed.core_id,
                      source_readout_and_contract_not_imported=True)),
                ("last_layer_out_bias_only", output_only,
                 dict(parameter=last_bias, index=[0], materialized_delta=.125))]
    domain_cases, records = cases(base), []
    for name, new, edit in profiles:
        same_domain(base, new)
        common = common_norm(base, new)
        capped, raw = drift_formula(base, new, common, True), drift_formula(base, new, common, False)
        samples = [actual_pair(base, new, case, common, capped, name == "last_layer_out_bias_only")
                   for case in (domain_cases[1:2] if name == "last_layer_out_bias_only" else domain_cases)]
        radius = capped["weighted_D"]/(1-common["q"])
        records.append(dict(name=name, old_model=base.identity, new_model=new.identity,
            old_core=base.core_id, new_core=new.core_id, old_runtime=base.runtime, new_runtime=new.runtime,
            edit=edit, common_norm=common, domain_capped_formula=capped, uncapped_formula=raw, samples=samples,
            ideal_weighted_asymptotic_expression=radius,
            ideal_unweighted_asymptotic_expression=radius/min(common["weights"]), state_box_diameter=1.,
            capped_D_reaches_box_diameter=capped["weighted_D"] >= 1.,
            unweighted_asymptotic_expression_exceeds_box_diameter=radius/min(common["weights"]) >= 1.))
    negative = records[-1]["samples"][0]["output_negative_control"]
    checks = dict(all_recorded_samples_match_formula=all(
                      sample["finite_sample_matches_formula"] for row in records for sample in row["samples"]),
                  unchanged_core_has_zero_D=records[0]["domain_capped_formula"]["weighted_D"] == 0.,
                  output_edit_has_zero_state_D=records[-1]["domain_capped_formula"]["weighted_D"] == 0.,
                  output_edit_actual_state_difference_zero=negative["continuous_state_difference"] == 0.,
                  output_edit_actual_readout_difference_nonzero=negative["readout_difference"] > 0.)
    if frozen != sources():
        raise RuntimeError("source files changed during formula evaluation/diagnostics")
    result = dict(schema="hepta.hcsn.core-edit-drift-formula-evaluation.v1",
        symbolic_proof_reference=proof_source, source_sha256=frozen, checks=checks,
        arithmetic="ordinary F64 formula evaluation; not outward-rounded interval certification",
        certified_numerical_upper_bounds=False, proof_domain="ideal real [0,1] states and [-1,1]^32 input",
        scope="Same config/r/rms/dt/encoder/backend/theta spectrum; only core matrices and biases change.",
        norm_scope="Renewal-only common multiplied-weight max norm; theta single-step drift reported separately.",
        sample_comparison_tolerance=1e-11, actual_model_forward_calls=FORWARD_CALLS,
        python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__,
        machine=platform.machine(), execution_context=execution_context,
        config=json.loads(base.config_json), theta_rates=base.rates.tolist(), theta_weights=base.memory_weights.tolist(),
        profiles=records, cases=[dict(name=name, input=x.tolist(), elapsed=elapsed,
            boundary=state.boundary.tolist(), ready=state.ready.tolist(), memory=state.memory.tolist())
            for name, x, state, elapsed in domain_cases], elapsed_seconds=time.perf_counter()-started,
        limitations=["Finite samples check implementation; they do not establish the symbolic D.",
            "Raw loose bounds are retained, including bounds larger than the whole state-box diameter.",
            "No ideal bound here is an implementation rounding-error certificate.",
            "The validator tolerance box outside [0,1] is not covered by these constants.",
            "Theta zero elapsed is allowed for single-step drift; joint multi-step q requires a positive lower elapsed bound.",
            "D controls continuous state, not hidden/readout preservation or semantic task performance.",
            "Separate core_id copies compare mathematical maps; Owner adoption/replay rules remain unchanged."])
    Path(output).write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False)+"\n")
    print(json.dumps(dict(output=str(output), checks=checks, actual_model_forward_calls=FORWARD_CALLS,
                          elapsed_seconds=result["elapsed_seconds"]), indent=2))
    if not all(checks.values()):
        raise SystemExit("A finite diagnostic check failed; inspect the saved evidence.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT/"CORE_EDIT_BOUNDS.json")
    parser.add_argument("--proof-source", required=True)
    parser.add_argument("--execution-context", required=True)
    args = parser.parse_args()
    main(args.output, args.proof_source, args.execution_context)
