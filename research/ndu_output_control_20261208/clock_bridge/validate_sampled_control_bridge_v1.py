"""Run the independent clock/Harmonic interface checks on pinned Hepta weights.

Writes a new result file only. The frozen source, original weights and all
registered study runs are read-only. No TEST population or optimizer is used.
"""

import argparse
from dataclasses import replace
import hashlib
import json
import math
from pathlib import Path
import platform
import sys
import time

sys.dont_write_bytecode = True

import numpy as np
import torch


def file_sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def tensor_fields(state):
    result = {name: getattr(state, name) for name in ("context", "shared", "slots", "feedback")}
    for i, layer in enumerate(state.core):
        result.update({f"core.{i}.{key}": value for key, value in layer.items()})
    return result


def differences(model, before, after):
    left, right = tensor_fields(before), tensor_fields(after)
    deltas = {name: right[name] - value for name, value in left.items()}
    old_outputs, new_outputs = model.outputs(before), model.outputs(after)
    output = {}
    for name, old in old_outputs.items():
        pairs = zip(old, new_outputs[name], strict=True) if name == "text" else [(old, new_outputs[name])]
        output[name] = max(float((a - b).abs().max()) for a, b in pairs)
    return {"tensor_l2": math.sqrt(sum(float(x.square().sum()) for x in deltas.values())),
            "maximum_tensor_difference": max(float(x.abs().max()) for x in deltas.values()),
            "shared_l2": float(deltas["shared"].norm()), "slots_l2": float(deltas["slots"].norm()),
            "raw_output_maximum_differences": output,
            "event_counter_difference": after.steps - before.steps}


def clock_qualification(model, public, label, api):
    model_sha = api["tensor_digest"](model.state_dict())
    initial = model.encode(public)
    rng = torch.Generator(device="cpu").manual_seed(202612080201)
    prefix, _ = model.advance(initial, "shared", public, core_generator=rng)
    groups, parity_count, identity_count = [], 0, 0
    with torch.no_grad():
        for prefix_steps, state in [(0, initial), (1, prefix)]:
            for route in api["ACTIONS"][:5]:
                seed = 202612080301 + api["ACTIONS"].index(route)
                native, _ = model.advance(state, route, public,
                    core_generator=torch.Generator(device="cpu").manual_seed(seed))
                scaled, _ = api["duration_transition"](model, state, route, 0.5,
                    scaling="scaled_tensors", generator=torch.Generator(device="cpu").manual_seed(seed))
                assert api["tensor_digest"](native.tensors()) == api["tensor_digest"](scaled.tensors())
                parity_count += 1
                stream = torch.Generator(device="cpu").manual_seed(seed)
                rng_before = api["tensor_digest"](stream.get_state())
                identity, _ = api["duration_transition"](model, state, route, 0.0,
                    scaling="scaled_tensors", generator=stream)
                assert api["tensor_digest"](identity.tensors()) == api["tensor_digest"](state.tensors())
                assert api["tensor_digest"](stream.get_state()) == rng_before
                identity_count += 1
            for route in ("shared", "image"):
                rows = []
                for dt in (0.0, 0.05, 0.005, 0.0005):
                    values = {}
                    for scaling in ("duration_only_probe", "scaled_tensors"):
                        following, auxiliary = api["duration_transition"](
                            model, state, route, dt, scaling=scaling,
                            generator=torch.Generator(device="cpu").manual_seed(202612080401),
                        )
                        values[scaling] = differences(model, state, following)
                    rows.append({"internal_dt": dt, **values})
                assert rows[0]["duration_only_probe"]["shared_l2"] > 1e-8
                assert rows[0]["scaled_tensors"]["tensor_l2"] == 0
                assert rows[-1]["scaled_tensors"]["shared_l2"] < rows[1]["scaled_tensors"]["shared_l2"]
                groups.append({"label": label, "prefix_content_steps": prefix_steps,
                               "route": route, "durations": rows})
        bridge = api["SampledControlBridge"](model, horizon=1,
            objective_id="clock-interface-qualification-v1",
            utility_profile_id="registered-positive-harmonic-profile-v1")
        state = bridge.encode(public, 115, (0.25, 0.25, 0.25, 0.25))
        noop_rng = torch.Generator(device="cpu").manual_seed(51)
        original = api["tensor_digest"](state.tensors())
        same, receipt = bridge.advance(state, api["DurationAction"]("image", 0.0), generator=noop_rng)
        assert api["tensor_digest"](same.tensors()) == original and not receipt["dispatch_performed"]
        fees = []
        for dt in (0.125, 0.25, 0.5):
            following, receipt = bridge.advance(state, api["DurationAction"]("shared", dt),
                generator=torch.Generator(device="cpu").manual_seed(52))
            fees.append(receipt["service_credits"])
            assert [a.route for a in bridge.legal_actions(following)] == ["stop"]
            stopped, _ = bridge.advance(following, api["DurationAction"]("stop", 0.0))
            assert stopped.inner.stopped and stopped.budget.phase == "stopped"
            assert stopped.budget.remaining >= api["FEES"]["delivery"]
            try:
                bridge.advance(stopped, api["DurationAction"]("image", 0.5))
            except ValueError:
                pass
            else:
                raise AssertionError("post-STOP transition was accepted")
        assert fees == [40, 40, 40]
    assert api["tensor_digest"](model.state_dict()) == model_sha
    return {"groups": groups, "native_dt_half_bitwise_parity_cases": parity_count,
            "complete_zero_duration_identity_and_rng_cases": identity_count,
            "same_fee_at_all_three_durations": fees,
            "forced_stop_and_delivery_reserve_checked": True,
            "actual_delivery_performed": False, "parameters_unchanged": True}


def reciprocal_moment(spec, native, points=384):
    """Deterministic quadrature of a strictly positive frozen smooth critic.

    Hit reward is G(1,reset); survivors use G(0,y). Twelve Gaussian standard
    deviations bound omitted endpoint tails; this is a numerical oracle, not
    an arbitrary-network ground-truth value function.
    """
    abscissa, weights = np.polynomial.legendre.leggauss(points)
    lower, upper = min(spec.m - 12.0 * spec.s, spec.b - spec.s), spec.b
    y = lower + 0.5 * (abscissa + 1.0) * (upper - lower)
    density = np.array([native.killed_density(spec, float(value)) for value in y])
    positive = 2.0 + 0.2 * np.tanh(y)
    survivor = 0.5 * (upper - lower) * float(weights @ (density / positive))
    z = (spec.mu * spec.dt - spec.d) / spec.s
    w = (-spec.mu * spec.dt - spec.d) / spec.s
    hit = native.Phi(z) + math.exp(2.0 * spec.mu * spec.d / spec.sigma**2) * native.Phi(w)
    hit_value = 2.0 + 0.2 * math.tanh(spec.reset) + 0.15
    return survivor + hit / hit_value


def harmonic_native_gradient(spec, native, sample_interval):
    n, seed, beta = 131072, 202612080501, 0.9
    moments = [reciprocal_moment(spec, native, points=p) for p in (256, 384)]
    assert abs(moments[0] - moments[1]) < 2e-10
    harmonic = 1.0 / moments[-1]
    params = [torch.full((n,), float(getattr(spec, name)), dtype=torch.float64, requires_grad=True)
              for name in native.PARAMETERS]
    rng = torch.Generator(device="cpu").manual_seed(seed)
    with torch.enable_grad():
        sample = sample_interval(*params, gaussian=torch.randn(n, dtype=torch.float64, generator=rng),
                                 uniform=torch.rand(n, dtype=torch.float64, generator=rng))
        critic = 2.0 + 0.2 * sample.voltage.tanh() + 0.15 * sample.hit.to(torch.float64)
        assert bool((critic > 1.8 - 1e-12).all()) and bool((critic < 2.35 + 1e-12).all())
        reciprocal = critic.reciprocal()
        pathwise = torch.autograd.grad(reciprocal.sum(), params, retain_graph=True)
        surrogate = reciprocal + (reciprocal - 0.5).detach() * sample.log_hit_mass
        complete = torch.autograd.grad(surrogate.sum(), params)
    rows = []
    for name, values, path_values in zip(native.PARAMETERS, complete, pathwise, strict=True):
        estimates = []
        for factor in (1.0, 0.5):
            step = factor * 2e-5 * max(1.0, abs(float(getattr(spec, name))))
            upper = replace(spec, **{name: getattr(spec, name) + step})
            lower = replace(spec, **{name: getattr(spec, name) - step})
            estimates.append(beta * (1.0 / reciprocal_moment(upper, native) -
                                      1.0 / reciprocal_moment(lower, native)) / (2.0 * step))
        assert abs(estimates[0] - estimates[1]) < 2e-6
        scaled = -beta * harmonic**2 * values.detach()
        mean, standard_error = float(scaled.mean()), float(scaled.std(unbiased=True) / math.sqrt(n))
        difference = mean - estimates[-1]
        assert abs(difference) <= max(7.0 * standard_error, 8e-5)
        rows.append({"parameter": name, "quadrature_finite_difference": estimates[-1],
                     "finite_difference_halving_difference": estimates[0] - estimates[1],
                     "complete_harmonic_gradient": mean,
                     "monte_carlo_standard_error": standard_error,
                     "complete_minus_oracle": difference,
                     "pathwise_only_gradient": float((-beta * harmonic**2 * path_values).mean())})
    return {"status": "passed", "samples": n, "seed": seed,
            "kernel_parameters": {name: getattr(spec, name) for name in native.PARAMETERS},
            "frozen_positive_critic": "2+0.2*tanh(V)+0.15*H in (1.8,2.35)",
            "positive_domain_lower": 1.8, "positive_domain_upper": 2.35,
            "reciprocal_moment_oracle": moments[-1], "harmonic_value": harmonic,
            "objective": "0.1+0.9*H; fixed critic, kernel parameter derivative",
            "normalizer": "independent deterministic quadrature; no same-particle plug-in claim",
            "baseline": "constant 0.5 fixed before the kernel draw",
            "native_global_hit_score_included": True, "native_survivor_transport_included": True,
            "unreset_endpoint_used_by_critic": False, "gradient_rows": rows,
            "codec_or_actual_cost_gradient_claimed": False}


def harmonic_driver_limit(spec, native):
    x, mu, sigma = spec.x, spec.mu, spec.sigma
    value = 2.0 + 0.2 * math.tanh(x)
    first = 0.2 / math.cosh(x)**2
    second = -0.4 * math.tanh(x) / math.cosh(x)**2
    ell, discount_rate = 0.1, 0.15
    predicted = mu * first + 0.5 * sigma**2 * second + ell - discount_rate * value - sigma**2 * first**2 / value
    rows = []
    for dt in (0.02, 0.01, 0.005, 0.0025):
        local = replace(spec, dt=dt)
        moment = reciprocal_moment(local, native)
        bellman = ell * dt + math.exp(-discount_rate * dt) / moment
        rate = (bellman - value) / dt
        rows.append({"dt": dt, "discrete_increment_rate": rate,
                     "interior_harmonic_hjb_rate": predicted, "difference": rate - predicted})
    # The actual native scalar coefficients are fixed. This checks local interior
    # consistency only; boundary/reset convergence of the full network is open.
    assert abs(rows[-1]["difference"]) < 0.003
    return {"status": "passed", "rows": rows,
            "scope": "frozen scalar interior; no full-network or reset-boundary convergence claim"}


def interval_nonsemigroup(spec, native):
    rng = np.random.default_rng(202612080601)
    n = 65536
    z1, u1, z2, u2, zf, uf = (rng.normal(size=n), rng.random(n), rng.normal(size=n),
                              rng.random(n), rng.normal(size=n), rng.random(n))
    half = replace(spec, dt=spec.dt / 2.0)
    first = [native.bridge_sample(half, float(z), float(u))["voltage"] for z, u in zip(z1, u1, strict=True)]
    split = np.array([native.bridge_sample(replace(half, x=x), float(z), float(u))["voltage"]
                      for x, z, u in zip(first, z2, u2, strict=True)])
    full = np.array([native.bridge_sample(spec, float(z), float(u))["voltage"]
                     for z, u in zip(zf, uf, strict=True)])
    return {"full_interval": spec.dt, "split_intervals": [spec.dt / 2.0] * 2,
            "samples_per_convention": n, "full_mean": float(full.mean()),
            "split_mean": float(split.mean()), "split_minus_full_mean": float(split.mean() - full.mean()),
            "full_reset_atom_fraction": float(np.mean(full == spec.reset)),
            "split_reset_atom_fraction": float(np.mean(split == spec.reset)),
            "interpretation": "interval-end reset conventions differ when the interval is split; no semigroup identity is assumed"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", required=True, type=Path)
    parser.add_argument("--inputs", required=True, type=Path)
    parser.add_argument("--ancestor-root", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("qualification results are immutable")
    source_root = args.source_root.resolve()
    source_before = {str(p.relative_to(source_root)): file_sha(p) for p in source_root.rglob("*") if p.is_file()}
    sys.path.insert(0, str(source_root))
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    from experiments.multimodal_output_portfolio.joint_hepta_20261029 import sampled_hepta_kernel_v3 as native
    from experiments.multimodal_output_portfolio.joint_hepta_20261029.sampled_hepta_torch_v3 import sample_interval
    from experiments.multimodal_output_portfolio.joint_hepta_20261029.sampled_branch_worker_v3 import load_sampled_ancestor
    from experiments.multimodal_output_portfolio.joint_hepta_20261029.proper_fitting_run_v4 import load_inputs
    from experiments.multimodal_output_portfolio.joint_hepta_20261029.conditional_mechanism_v4 import source, tensor_task
    import sampled_control_bridge_v1 as bridge
    api = {name: getattr(bridge, name) for name in ("ACTIONS", "FEES", "tensor_digest", "duration_transition",
                                                  "SampledControlBridge", "DurationAction")}
    started = time.perf_counter()
    entries, _ = load_inputs(args.inputs)
    # Dedicated qualification namespace; no existing training/selection/TEST row.
    observation, source_identity = source(0, "hepta-clock-interface-qualification-20261208-v1")
    public, _ = tensor_task(observation, 15)
    rows, imports, chosen_spec = {}, [], None
    for label in ("hepta-17-32", "ordinary-17-32", "hepta-29-32", "ordinary-29-32"):
        model, receipt = load_sampled_ancestor(args.ancestor_root, entries[label])
        imports.append({"label": label, "file_sha256": entries[label]["file_sha256"],
                        "generator_sha256": receipt["converted_generator_sha256"],
                        "trained_under_sampled_law": receipt["trained_under_sampled_law"]})
        with torch.no_grad():
            rows[label] = clock_qualification(model, public, label, api)
            if chosen_spec is None and model.config["mode"] == "dual":
                state = model.encode(public)
                _, aux = model.advance(state, "shared", public,
                    core_generator=torch.Generator(device="cpu").manual_seed(202612080701))
                trace = aux["trace"][0]
                probability = trace["event_probability"][0]
                index = int((probability - 0.3).abs().argmin())
                chosen_spec = native.Kernel(x=float(state.core[0]["voltage"][0, index]),
                    b=float(trace["boundary"][0, index]), mu=float(trace["drift"][0, index]),
                    sigma=float(trace["diffusion"][0, index]), dt=0.5, reset=0.0)
    assert chosen_spec is not None
    gradient = harmonic_native_gradient(chosen_spec, native, sample_interval)
    limit = harmonic_driver_limit(chosen_spec, native)
    nonsemigroup = interval_nonsemigroup(chosen_spec, native)
    source_after = {str(p.relative_to(source_root)): file_sha(p) for p in source_root.rglob("*") if p.is_file()}
    assert source_after == source_before
    result = {"schema": "hepta.research.sampled-control-clock-harmonic-qualification.v1",
              "status": "passed", "candidate_profile": bridge.PROFILE,
              "python": platform.python_version(), "torch": str(torch.__version__),
              "numpy": np.__version__, "device": "cpu", "dtype": "float64", "threads": 1,
              "source_files_unchanged": len(source_before), "source_snapshot_unchanged": True,
              "candidate_source_sha256": file_sha(Path(bridge.__file__)),
              "validator_sha256": file_sha(Path(__file__)), "ancestor_imports": imports,
              "public_qualification_source": source_identity,
              "public_tensor_sha256": bridge.tensor_digest(public),
              "clock_checks": rows, "harmonic_native_gradient": gradient,
              "harmonic_local_driver_consistency": limit, "reset_interval_composition": nonsemigroup,
              "optimizer_steps": 0, "TEST_used": False, "actual_media_quality_gain_claimed": False,
              "elapsed_seconds": time.perf_counter() - started}
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"status": "passed", "output": str(args.output),
                      "source_snapshot_unchanged": True,
                      "ancestor_count": len(imports),
                      "native_dt_half_parity_cases": sum(r["native_dt_half_bitwise_parity_cases"] for r in rows.values()),
                      "zero_duration_identity_cases": sum(r["complete_zero_duration_identity_and_rng_cases"] for r in rows.values()),
                      "harmonic_gradient_parameters": len(gradient["gradient_rows"]),
                      "elapsed_seconds": result["elapsed_seconds"]}))


if __name__ == "__main__":
    main()
