"""Post-hoc exact finite-law noise diagnostic; no fitting or random draws.

Uses frozen V2 source, all 320 leaves for each existing test input/checkpoint,
and the actual rollout's nodewise float64 probability normalization. Conditions
on inputs, models and selected policies; this is not a generalization interval.
"""

import argparse
import hashlib
import io
import json
import math
import platform
import subprocess
import types
import zipfile
from pathlib import Path

import numpy as np

SOURCE_REF = "d215b4eb4595fc53379b8e3577704c262d8c8871"
PREFIX = "research/ndu_continuation_20261223"
ROUTES = ("", "T", "TI", "I", "IT")
BASE, TEXT, IMAGE, FEE = 5792, 3200, 4928, 0.05 / 10000


def sha(value):
    return hashlib.sha256(value).hexdigest()


def arrays(value):
    with np.load(io.BytesIO(value), allow_pickle=False) as source:
        return {name: source[name].copy() for name in source.files}


def git_source(repo, ref, name):
    return subprocess.run(["git", "-C", str(repo), "show", f"{ref}:{PREFIX}/{name}"],
                          capture_output=True, check=True).stdout


def frozen_module(name, raw, ref):
    module = types.ModuleType(name)
    module.__file__ = f"git:{ref}:{PREFIX}/{name}.py"
    exec(compile(raw, module.__file__, "exec"), module.__dict__)
    return module


def scores(head, features, token):
    weight, bias = np.asarray(head["weight"]), np.asarray(head["bias"])
    if weight.ndim == 3:
        weight, bias = weight[token], bias[token]
    return features @ weight + bias


def normalize(probabilities):
    result = np.asarray(probabilities, dtype=np.float64)
    return result / result.sum(axis=-1, keepdims=True)


def scalar_states(model, weights, x, policy):
    """Preserve the scalar operation shapes used by the frozen rollout."""
    h, tl, il = model._draft(weights, np.asarray(x, dtype=np.float32)[None, :])
    h, tl, il = h[0], tl[0], il[0]
    image0, p0 = model._sigmoid(il), model._softmax(tl)
    contexts = [model._context(h, token, image0) for token in range(10)]
    tls_t = [tl + model._refine(weights, "text_refiner", context) for context in contexts]
    image_i = np.stack([model._sigmoid(il + model._refine(weights, "image_refiner", context))
                        for context in contexts])
    contexts_i = [model._context(h, token, image_i[token]) for token in range(10)]
    tls_it = [tl + model._refine(weights, "text_refiner", context) for context in contexts_i]
    pt = np.stack([model._softmax(value) for value in tls_t])
    pit = np.stack([model._softmax(value) for value in tls_it])
    root_scores, after_i_scores, after_t_scores = [], [], []
    for initial in range(10):
        root_scores.append(scores(policy["root"], np.concatenate((contexts[initial], p0)), initial))
        after_i_scores.append(scores(policy["after_i"], np.concatenate((contexts_i[initial], p0)), initial)[0])
        after_t_scores.append([scores(policy["after_t"], np.concatenate((contexts[token], pt[initial])), token)[0]
                               for token in range(10)])
    root_scores, after_i_scores, after_t_scores = map(np.asarray, (root_scores, after_i_scores, after_t_scores))
    root_index = root_scores.argmax(-1)
    root_choice = np.where(root_scores[np.arange(10), root_index] > policy["margin"], root_index + 1, 0)
    return dict(p0=p0, p_t=pt, p_it=pit, image0=image0, image_i=image_i,
                root_choice=root_choice, do_i=after_t_scores > policy["margin"],
                do_t=after_i_scores > policy["margin"], root_scores=root_scores,
                after_t_scores=after_t_scores, after_i_scores=after_i_scores)


def laws(state, width, static_route=None, normalized=True):
    """Five tensors contain 10+100+100+10+100 = 320 terminal leaves."""
    transform = normalize if normalized else lambda p: np.asarray(p, dtype=np.float64)
    p0, pt, pit = [transform(state[name]) for name in ("p0", "p_t", "p_it")]
    if static_route is not None:
        mass = {"": p0, "T": p0[:, None]*pt, "TI": p0[:, None]*pt,
                "I": p0, "IT": p0[:, None]*pit}
        return {route: (value if route == static_route else np.zeros_like(value),
                        BASE + TEXT*("T" in route) + IMAGE*("I" in route))
                for route, value in mass.items()}
    choice, do_i, do_t = state["root_choice"], state["do_i"], state["do_t"]
    first_t = (p0*(choice == 1))[:, None]*pt
    first_i = p0*(choice == 2)
    cost = BASE + 2*width
    return {"": (p0*(choice == 0), cost),
            "T": (first_t*~do_i, cost + TEXT + width),
            "TI": (first_t*do_i, cost + TEXT + width + IMAGE),
            "I": (first_i*~do_t, cost + IMAGE + width),
            "IT": ((first_i*do_t)[:, None]*pit, cost + IMAGE + width + TEXT)}


def leaf_quality(state, target, label, dtype):
    target = np.asarray(target, dtype=dtype)
    weight = 1 + 3*target
    image0, image_i = state["image0"].astype(dtype), state["image_i"].astype(dtype)
    error0 = (((image0-target)**2)*weight).sum(-1) / weight.sum(-1)
    error_i = (((image_i-target)**2)*weight).sum(-1) / weight.sum(-1)
    correct = np.arange(10) == label
    q0, qi = correct*(1-error0), correct*(1-error_i)
    return {"": q0, "T": np.broadcast_to(q0[None, :], (10, 10)),
            "TI": np.broadcast_to(qi[None, :], (10, 10)), "I": qi,
            "IT": correct[None, :]*(1-error_i[:, None])}


def moments(route_laws, quality, check_mass=True):
    mass = np.concatenate([route_laws[route][0].reshape(-1) for route in ROUTES])
    utility = np.concatenate([(quality[route].astype(np.float64) - FEE*route_laws[route][1]).reshape(-1)
                              for route in ROUTES])
    if mass.shape != (320,) or utility.shape != (320,) or not np.isfinite(mass).all() or (mass < 0).any():
        raise AssertionError("Invalid 320-leaf finite law")
    total = float(mass.sum())
    if check_mass and abs(total-1) > 2e-15:
        raise AssertionError("Normalized terminal mass differs from one")
    mean, second = float(mass @ utility), float(mass @ (utility**2))
    variance = second - mean**2
    if check_mass and variance < -1e-14:
        raise AssertionError("Negative finite-law variance")
    return dict(mean=mean, second_moment=second, variance=max(0.0, variance), mass=total)


def verify_path(state, record, mode, static_route):
    """Use retained tokens without drawing tokens or invoking rollout."""
    initial, route = record["trace"][0]["token"], record["route"]
    if mode == "dynamic":
        root = ("", "T", "I")[state["root_choice"][initial]]
        if record["trace"][0]["action"] != (root or "STOP"):
            raise AssertionError("Scalar replay changed the retained root decision")
        expected_scores = [state["root_scores"][initial]]
        if root == "T":
            token = record["trace"][1]["token"]
            child = "I" if state["do_i"][initial, token] else ""
            expected_scores.append(np.array([state["after_t_scores"][initial, token]]))
        elif root == "I":
            child = "T" if state["do_t"][initial] else ""
            expected_scores.append(np.array([state["after_i_scores"][initial]]))
        else:
            child = ""
        if route != root + child:
            raise AssertionError("Scalar replay changed the retained child decision")
        score_error = max(float(np.max(np.abs(value-np.asarray(trace["scores"]))))
                          for value, trace in zip(expected_scores, record["trace"]))
    else:
        if route != static_route:
            raise AssertionError("Retained static route differs from fixed selection")
        score_error = 0.0
    image = (state["image_i"][record["token"]] if route == "TI" else
             state["image_i"][initial] if route in ("I", "IT") else state["image0"])
    image_error = float(np.max(np.abs(image-np.asarray(record["image"], dtype=np.float32))))
    if image_error > 2e-6 or score_error > 2e-5:
        raise AssertionError("Scalar replay differs materially from retained output")
    return score_error, image_error


def observed_utilities(evidence, seed, mode, target, label):
    image = evidence[f"seed{seed}_{mode}_sample_image"]
    token = evidence[f"seed{seed}_{mode}_sample_token"]
    cost = evidence[f"seed{seed}_{mode}_sample_macs"]
    weight = 1 + 3*target
    error = (((image-target)**2)*weight).sum(-1) / weight.sum(-1)
    return (token == label)*(1-error) - FEE*cost


def summarize(rows):
    count = len(rows)
    mean = float(np.mean([row["expected_gap"] for row in rows]))
    observed = float(np.mean([row["observed_gap"] for row in rows]))
    variance = sum(row["dynamic"]["variance"] + row["static"]["variance"] for row in rows) / count**2
    standard_error = math.sqrt(variance)
    return dict(input_checkpoint_pair_count=count, expected_gap=mean, observed_sampled_gap=observed,
                observed_minus_expected=observed-mean, conditional_variance_of_mean_gap=variance,
                conditional_mc_standard_error=standard_error, standardized_discrepancy_z=(observed-mean)/standard_error,
                mean_dynamic_utility=float(np.mean([row["dynamic"]["mean"] for row in rows])),
                mean_static_utility=float(np.mean([row["static"]["mean"] for row in rows])))


def run(args):
    repo = Path(__file__).resolve().parents[2]
    raw = args.artifact.read_bytes()
    receipt = json.loads(args.receipt.read_bytes())
    retained = next(item for item in receipt["artifacts"] if item["name"] == args.artifact.name)
    if len(raw) != retained["bytes"] or sha(raw) != retained["sha256"]:
        raise AssertionError("Retained Colab artifact identity mismatch")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        if archive.testzip() is not None:
            raise AssertionError("ZIP CRC failed")
        files = {name: archive.read(name) for name in archive.namelist()}
    read = lambda name: json.loads(files["study_outputs/"+name])
    env, result, policies = read("environment.json"), read("results.json"), read("policies.json")
    sources = {}
    for name, digest in env["source_sha256"].items():
        sources[name] = git_source(repo, args.source_ref, name)
        if sha(sources[name]) != digest:
            raise AssertionError(f"Frozen source differs: {name}")
    model = frozen_module("numpy_model", sources["numpy_model.py"], args.source_ref)
    fit = frozen_module("fit_policy", sources["fit_policy.py"], args.source_ref)
    seal = read("SELECTION_FIXED_BEFORE_TEST.json")
    if sha(files["study_outputs/policies.json"]) != seal["policies_sha256"]:
        raise AssertionError("Policy seal differs")
    if sha(git_source(repo, args.source_ref, "cloud_entry.py")) != receipt["source_sha256"]:
        raise AssertionError("Cloud entry source differs")
    for name, digest in read("scoring_inputs.json").items():
        if sha((args.input_bundle/"data"/name).read_bytes()) != digest:
            raise AssertionError("Test input identity mismatch")
    inputs = arrays((args.input_bundle/"data/test_inputs.npz").read_bytes())
    targets = arrays((args.input_bundle/"data/test_targets.npz").read_bytes())
    evidence = arrays(files["study_outputs/per_input.npz"])
    if len(inputs["id"]) != 360 or not np.array_equal(inputs["id"], targets["id"]) or not np.array_equal(inputs["id"], evidence["id"]):
        raise AssertionError("Input identity/order differs")
    rows, per_seed, numeric = [], {}, []
    max_score_error = max_image_error = max_saved_expectation_error = 0.0
    disagreements = {"root": 0, "after_t": 0, "after_i": 0}
    for seed, selected in policies.items():
        policy = selected["policies"]["100"]
        if policy["width"] != 100 or selected.get("head_family") != "token-conditioned":
            raise AssertionError("Expected frozen V2 primary policy")
        checkpoint = args.input_bundle/f"run/training/seed_{seed}/joint.npz"
        if sha(checkpoint.read_bytes()) != selected["checkpoint_sha256"]:
            raise AssertionError("Generator identity mismatch")
        weights = model.load_weights(checkpoint)
        batch_tree = model.build_tree(weights, inputs["x"], width=100)
        rewards = model.quality(batch_tree, targets["target"], targets["label"])
        batch_root = fit.root_choices(policy, batch_tree)
        batch_after_t, batch_after_i = fit.child_choices(policy, batch_tree)
        for mode in ("dynamic", "static"):
            current, _ = fit.metrics(batch_tree, rewards, targets["target"], targets["label"],
                                     policy=policy if mode == "dynamic" else None,
                                     static_route=selected["static_route"] if mode == "static" else None)
            key = f"seed{seed}_width100_utility" if mode == "dynamic" else f"seed{seed}_static_utility"
            error = float(np.max(np.abs(current["utility"]-evidence[key])))
            max_saved_expectation_error = max(max_saved_expectation_error, error)
            if error > 2e-6:
                raise AssertionError("Frozen expectation replay differs materially")
        observed = {mode: observed_utilities(evidence, seed, mode, targets["target"], targets["label"])
                    for mode in ("dynamic", "static")}
        for mode in observed:
            np.testing.assert_allclose(observed[mode].mean(), result["seeds"][seed]["sampled_"+mode]["utility"], rtol=0, atol=1e-12)
        rollouts = read(f"rollouts_{seed}.json")
        if any([r["id"] for r in rollouts[mode]] != inputs["id"].tolist() for mode in rollouts):
            raise AssertionError("Retained rollout order differs")
        seed_rows = []
        for index, sample_id in enumerate(inputs["id"]):
            state = scalar_states(model, weights, inputs["x"][index], policy)
            disagreements["root"] += int(np.count_nonzero(state["root_choice"] != batch_root[index]))
            disagreements["after_t"] += int(np.count_nonzero(state["do_i"] != batch_after_t[index]))
            disagreements["after_i"] += int(np.count_nonzero(state["do_t"] != batch_after_i[index]))
            q32 = leaf_quality(state, targets["target"][index], targets["label"][index], np.float32)
            q64 = leaf_quality(state, targets["target"][index], targets["label"][index], np.float64)
            values, scoring64, unnormalized = {}, {}, {}
            for mode in ("dynamic", "static"):
                static_route = selected["static_route"] if mode == "static" else None
                normalized_law = laws(state, policy["width"], static_route)
                raw_law = laws(state, policy["width"], static_route, normalized=False)
                values[mode] = moments(normalized_law, q32)
                scoring64[mode] = moments(normalized_law, q64)
                unnormalized[mode] = moments(raw_law, q64, check_mass=False)
                score_error, image_error = verify_path(state, rollouts[mode][index], mode, selected["static_route"])
                max_score_error, max_image_error = max(max_score_error, score_error), max(max_image_error, image_error)
            seed_rows.append(dict(generator_seed=int(seed), input_id=int(sample_id), **values,
                                  expected_gap=values["dynamic"]["mean"]-values["static"]["mean"],
                                  observed_dynamic_utility=float(observed["dynamic"][index]),
                                  observed_static_utility=float(observed["static"][index]),
                                  observed_gap=float(observed["dynamic"][index]-observed["static"][index])))
            numeric.append(dict(scoring64_gap=scoring64["dynamic"]["mean"]-scoring64["static"]["mean"],
                                raw_probability_gap=unnormalized["dynamic"]["mean"]-unnormalized["static"]["mean"],
                                max_raw_mass_error=max(abs(value["mass"]-1) for value in unnormalized.values())))
        rows.extend(seed_rows)
        per_seed[seed] = summarize(seed_rows)
    if len(rows) != 1080:
        raise AssertionError("Unexpected number of input/checkpoint pairs")
    aggregate = summarize(rows)
    normalized64 = float(np.mean([value["scoring64_gap"] for value in numeric]))
    raw64 = float(np.mean([value["raw_probability_gap"] for value in numeric]))
    reconciliation = dict(
        saved_float32_tree_expected_gap=result["primary_mean_gap"],
        normalized_scalar_law_expected_gap_sample_scoring=aggregate["expected_gap"],
        normalized_scalar_law_expected_gap_float64_scoring=normalized64,
        unnormalized_scalar_law_expected_gap_float64_scoring=raw64,
        node_probability_normalization_effect_on_gap=normalized64-raw64,
        sample_scoring_precision_effect_on_gap=aggregate["expected_gap"]-normalized64,
        remaining_scalar_vs_saved_float32_tree_gap=raw64-result["primary_mean_gap"],
        total_expected_gap_difference=aggregate["expected_gap"]-result["primary_mean_gap"],
        max_unnormalized_terminal_mass_error=max(value["max_raw_mass_error"] for value in numeric),
        max_saved_batch_expectation_replay_absolute_error=max_saved_expectation_error,
        scalar_vs_batch_action_disagreements=disagreements,
        max_retained_path_head_score_absolute_error=max_score_error,
        max_retained_path_output_pixel_absolute_error=max_image_error,
        local_python=platform.python_version(), local_numpy=np.__version__,
        cloud_python=env["python"], cloud_numpy=env["numpy"])
    diagnostic = dict(
        schema="hepta.ndu.continuation.sampling-noise-diagnostic.v1",
        source_ref=args.source_ref, executed_source_sha256=env["source_sha256"],
        artifact_sha256=sha(raw), policy_sha256=seal["policies_sha256"], status="completed",
        new_sampling=False, training_or_selection_performed=False,
        scientific_scope="Post-hoc conditional Monte Carlo noise diagnostic on the same 360 reused inputs and three fixed V2 policies. No data-generalization inference.",
        independent_stream_model={
            "source_seed_sequence": "[20261223, generator_seed, input_id, 0 for dynamic or 1 for static]",
            "pair_covariance_assumed": 0,
            "variance_of_mean_difference": "sum_i(Var[U_dynamic_i] + Var[U_static_i]) / 1080**2",
            "conditioning": "Fixed observed inputs, targets, generator weights and policies; randomness is categorical output draws, not resampling images/checkpoints.",
            "qualification": "Distinct NumPy SeedSequence streams are modeled as independent. With retained seeds fixed, observed samples are deterministic. z standardizes by exact finite-law variance and does not assert an exact normal law."},
        finite_law={"leaves_per_input_model": 320, "node_probability_dtype": "float64",
                    "node_probability_rule": "Float32 softmax as rollout; cast each node vector to float64 and divide by its own float64 sum.",
                    "generator_execution": "Scalar per input with frozen rollout operation shapes. Enumeration is offline post-hoc only.",
                    "utility_scoring": "Float32 pixel scoring and float64 cost subtraction, matching sampled utilities; moments accumulate in float64."},
        aggregate=aggregate, per_seed=per_seed, numerical_reconciliation=reconciliation,
        interpretation="The negative retained sampled gap is unchanged. Its discrepancy from fixed-law expectation is quantified by conditional MC standard error and z. This does not turn the realized result positive or establish corpus generalization.",
        per_input_moments=rows)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(diagnostic, indent=2, allow_nan=False)+"\n")
    return dict(output=str(args.output), aggregate=aggregate, numerical_reconciliation=reconciliation)


if __name__ == "__main__":
    base = Path(__file__).resolve().parent/"evidence/v2"
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-bundle", type=Path, required=True)
    parser.add_argument("--source-ref", default=SOURCE_REF)
    parser.add_argument("--artifact", type=Path, default=base/"continuation_results.zip")
    parser.add_argument("--receipt", type=Path, default=base/"public_execution_receipt.json")
    parser.add_argument("--output", type=Path, default=base/"sampling_noise_diagnostic.json")
    print(json.dumps(run(parser.parse_args()), indent=2))
