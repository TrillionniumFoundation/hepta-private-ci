#!/usr/bin/env python3
"""Independent NumPy audit of stored moments, repaired weights and every decoded portfolio."""
import argparse
import hashlib
import itertools
import json
import traceback
from pathlib import Path

import numpy as np
from checkpoint_numpy import load_checkpoint, state_hash

READER_SHA = "b11c5ec8aa07394701d46e9b9c85c5f302f0b70ed5ab5c440fa4276c6f0db5f5"
RUNNER_SHA = "42504c524e722e563ff520d2be49cd080c7b3113361cad2c29f6eb4065d7804e"
STREAMING_SHA = "319064829c32bca46e9f259614d9dd607fd026eaf901b382d7ac267f3e15faec"
PROTOCOL_SHA = "a657d853149250e43629475d4281d9895900a1763ff9071b6bcb5e1d9cce69b4"
BASE_RESULT = "4b2f011a81c2ce97ea4d1166ef5abd73a5bca0abe3f6ecde8d2358051c5f2138"
BASE_MANIFEST = "520ddcf4982d881eb9daa7b4fe6543830904ceb999d02b050e004acf12536c1d"
RESIDUAL_RESULT = "fe8c5da8b87159b3039b8548dbce55947c6d9113be51036b8c8b15571cd9d850"
RESIDUAL_MANIFEST = "9dcc3b00f5b2f62b870779073c4a7a389060e6f57ede680d6d4ed795fc8a8b0a"
PATHS = [()] + [(m,) for m in range(4)] + list(itertools.product(range(4), repeat=2))
ACTIONS, DIMS, KAPPA = (3504, 3504, 3600, 5328), (32, 32, 36, 108), .01 / 18336
PATH_MAC = np.asarray([10368 + sum(ACTIONS[m] for m in p) for p in PATHS])
SPLITS = {"train": (4096, 970101, False), "select": (1024, 970202, False),
          "test": (1024, 970303, False), "ood": (1024, 970404, True)}
ALLOWED = {f"base.heads.{m}.2.{kind}" for m in range(4) for kind in ("weight", "bias")}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def close(a, b, tolerance, label):
    error = float(np.abs(np.asarray(a, dtype="float64") - np.asarray(b, dtype="float64")).max(initial=0))
    if not np.isfinite(error) or error > tolerance:
        raise AssertionError(label + ": " + str(error))
    return error


def exact(a, b, label):
    # NumPy array_equal returns False for identical ragged Python paths in 2.3.
    # Compare JSON/Python containers directly; numeric arrays retain exact equality.
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        equal = a == b
    else:
        equal = np.array_equal(a, b)
    if not equal:
        raise AssertionError(label)


def members(folder, expected=None):
    manifest = folder / "artifact-manifest.json"
    if expected and sha(manifest) != expected:
        raise AssertionError("manifest identity")
    values = json.loads(manifest.read_text())["files"]
    if len({v["path"] for v in values}) != len(values) or any(Path(v["path"]).name != v["path"] for v in values):
        raise AssertionError("manifest geometry")
    return {v["path"]: v for v in values}


def bind(folder, name, table):
    p = folder / name
    if name not in table or p.stat().st_size != table[name]["bytes"] or sha(p) != table[name]["sha256"]:
        raise AssertionError("artifact binding: " + name)
    return p


def archive(path):
    with np.load(path, allow_pickle=False) as value:
        return {k: value[k] for k in value.files}


def templates():
    factor = np.asarray(list(itertools.product(range(4), repeat=3)))
    a, b, c = factor.T
    amplitude, phase = .4 + .15 * c, b / 4
    tokens = np.stack([a, b, c, (a + b + c) % 8], -1)
    text = np.eye(8, dtype="float32")[tokens].reshape(64, 32)
    t = np.arange(32) / 32
    audio = amplitude[:, None] * np.sin(2 * np.pi * ((a[:, None] + 1) * t + phase[:, None]))
    yy, xx = np.mgrid[-1:1:6j, -1:1:6j]
    cx, cy = (a - 1.5) / 2, (b - 1.5) / 2
    image = amplitude[:, None, None] * np.exp(-((xx - cx[:, None, None]) ** 2 + (yy - cy[:, None, None]) ** 2) / .25)
    video = np.stack([amplitude[:, None, None] * np.exp(-((xx - cx[:, None, None] - .15 * k * (c[:, None, None] - 1.5)) ** 2 + (yy - cy[:, None, None]) ** 2) / .25) for k in range(3)], 1)
    return tokens, [text, audio, image.reshape(64, 36), video.reshape(64, 108)]


def regenerate(n, seed, ood, clean):
    rng = np.random.default_rng(seed)
    ids = []
    while len(ids) < n:
        a, b, c = rng.integers(0, 4, size=3)
        if bool(a == 3 and b == 3) == ood:
            ids.append(a * 16 + b * 4 + c)
    ids = np.asarray(ids, dtype="uint8")
    target = [v[ids] for v in clean]
    inputs = [v + rng.normal(size=v.shape) * rng.uniform(.03, .45, size=(n, 1)) for v in target]
    for v in inputs:
        v *= rng.uniform(size=(n, 1)) > .15
    return ids, [v.astype("float32") for v in inputs], [v.astype("float32") for v in target]


def transform(data):
    y = [data[f"target_{m}"].astype("float64") for m in range(4)]
    out = [np.log(.9 * y[0] + .1 / 8), np.arctanh(np.clip(y[1], -1 + 1e-4, 1 - 1e-4))]
    for value in y[2:]:
        q = np.clip(value, 1e-4, 1 - 1e-4)
        out.append(np.log(q) - np.log1p(-q))
    return out


def audit_fit(values, stats, target, base_parameters, modality):
    prefix = f"head_{modality}__"
    v = {k.removeprefix(prefix): x for k, x in values.items() if k.startswith(prefix)}
    n, d, outputs = 4096 * 21, 24, DIMS[modality]
    exact(v["n"], n, "path row count")
    for name in ("weight", "bias"):
        exact(v["old_" + name], base_parameters[f"heads.{modality}.2.{name}"], "original last affine")
        exact(v["first_" + name], base_parameters[f"heads.{modality}.0.{name}"], "frozen first affine")
    close(v["sum_t"], 21 * target.sum(0), 1e-7, "transformed target sum")
    close(v["sum_t2"], 21 * np.square(target).sum(), 2e-6, "transformed target squared sum")
    mx, mt = v["sum_x"] / n, v["sum_t"] / n
    cxx = v["sum_xx"] / n - np.outer(mx, mx)
    cxx = (cxx + cxx.T) / 2
    cxt = v["sum_xt"] / n - np.outer(mx, mt)
    w0, b0 = v["old_weight"].astype("float64").T, v["old_bias"].astype("float64")
    gram, rhs = cxx + .001 * np.eye(d), cxt - cxx @ w0
    for name, expected in (("mean_x", mx), ("mean_t", mt), ("centered_xx", cxx),
                           ("centered_xt", cxt), ("gram", gram), ("rhs", rhs)):
        close(v[name], expected, 1e-12, "sufficient-statistic equation " + name)
    solved = np.linalg.solve(gram, rhs)
    weight, bias = w0 + solved, mt - mx @ (w0 + solved)
    weight_error = close(v["new_weight_float64"], weight.T, 1e-8, "independent LAPACK weight")
    close(v["new_bias_float64"], bias, 1e-8, "independent LAPACK bias")
    close(v["cholesky"] @ v["cholesky"].T, gram, 1e-12, "Cholesky identity")
    close(v["delta_weight"], solved, 1e-8, "independent residual solve")
    close(v["normal_equation_residual"], gram @ v["delta_weight"] - rhs, 1e-12, "normal equation receipt")
    exact(v["new_weight"], v["new_weight_float64"].astype("float32"), "deployed weight rounding")
    exact(v["new_bias"], v["new_bias_float64"].astype("float32"), "deployed bias rounding")
    for label, w, b in (("original", w0, b0), ("solved_float64", v["new_weight_float64"].T, v["new_bias_float64"]),
                        ("deployed_float32", v["new_weight"].astype("float64").T, v["new_bias"].astype("float64"))):
        data = v["sum_t2"] / n - np.sum(mt * mt) - 2 * np.sum(w * cxt) + np.sum(w * (cxx @ w)) + np.square(mt - mx @ w - b).sum()
        penalty = .001 * np.square(w - w0).sum()
        close(stats["objectives"][label]["transformed_target_mean_squared_error_sum_outputs"], data, 1e-8, "quadratic objective")
        close(stats["objectives"][label]["ridge_penalty"], penalty, 1e-10, "prior penalty")
        close(stats["objectives"][label]["objective"], data + penalty, 1e-8, "objective sum")
    expected = {"streaming_gram_mac": n * d * d, "streaming_cross_mac": 4096 * d * outputs,
                "streaming_target_norm_mac": 4096 * outputs, "residual_rhs_mac": d * d * outputs,
                "mean_residual_mac": d * outputs, "cholesky_inner_product_mac": d * (d - 1) * (d + 1) // 6,
                "triangular_solve_mac": d * (d - 1) * outputs, "recovered_bias_mac": d * outputs,
                "normal_equation_verification_mac": d * d * outputs,
                "three_objective_diagnostics_mac": 3 * (d * d * outputs + d * outputs)}
    if stats["cpu_dense_contractions"] != expected or stats["total_cpu_dense_contractions"] != sum(expected.values()):
        raise AssertionError("CPU contraction accounting")
    if stats["lambda"] != .001 or stats["requests"] != 4096 or stats["batches"] != 16 or stats["n_path_request_rows"] != n:
        raise AssertionError("fit protocol")
    return {"maximum_weight_error_vs_independent_lapack": weight_error,
            "cpu_dense_contractions": sum(expected.values()), "outputs": outputs}


def replay_head(nodes, weights, label, modality, clean, tokens, target, observed_ids):
    columns = []
    for path in PATHS:
        prefix = ()
        for depth, action in enumerate(path):
            if action == modality:
                prefix = path[:depth + 1]
        columns.append(PATHS.index(prefix))
    z = nodes[:, columns].reshape(-1, 12).astype("float64")
    prefix = f"head_{modality}__"
    first_w = weights[prefix + "first_weight"].astype("float64")
    first_b = weights[prefix + "first_bias"].astype("float64")
    w = weights[prefix + ("old_weight" if label == "original" else "new_weight")].astype("float64")
    b = weights[prefix + ("old_bias" if label == "original" else "new_bias")].astype("float64")
    h = np.tanh(z @ first_w.T + first_b)
    eps = 2 ** -24
    gamma_first = 13 * eps / (1 - 13 * eps)
    gamma_last = 25 * eps / (1 - 25 * eps)
    h_error = gamma_first * (np.abs(z) @ np.abs(first_w).T + np.abs(first_b)) + 8 * eps
    pre = h @ w.T + b
    error = h_error @ np.abs(w).T + gamma_last * (np.abs(h) @ np.abs(w).T + np.abs(b)) + 8 * eps
    if modality == 0:
        prediction = pre
    elif modality == 1:
        prediction = np.tanh(pre)
        error += 8 * eps
    else:
        prediction = np.empty_like(pre)
        positive = pre >= 0
        prediction[positive] = 1 / (1 + np.exp(-pre[positive]))
        negative_exp = np.exp(pre[~positive])
        prediction[~positive] = negative_exp / (1 + negative_exp)
        error = .25 * error + 8 * eps
    actual_target = np.repeat(target.astype("float64"), 21, axis=0)
    if modality == 0:
        logits = prediction.reshape(-1, 4, 8)
        maximum = logits.max(-1, keepdims=True)
        lp = logits - maximum - np.log(np.exp(logits - maximum).sum(-1, keepdims=True))
        true_tokens = actual_target.reshape(-1, 4, 8).argmax(-1)
        loss = -np.take_along_axis(lp, true_tokens[..., None], -1)[..., 0].mean(-1) / np.log(8.)
        scores = -np.stack([lp[:, j, tokens[:, j]] for j in range(4)]).mean(0)
        per_row_error = 2 * error.reshape(-1, 4, 8).max(-1).mean(-1)
        loss_allowance = per_row_error / np.log(8.) + 2e-6 * (1 + np.abs(loss))
        score_allowance = per_row_error[:, None] + 2e-6 * (1 + np.abs(scores))
    else:
        template = clean[modality].astype("float32").astype("float64")
        dims = DIMS[modality]
        scores = np.maximum(0., np.square(prediction).mean(1)[:, None] +
                            np.square(template).mean(1)[None] - 2 * (prediction @ template.T) / dims)
        error_rms = np.sqrt(np.square(error).mean(1))
        score_allowance = (2 * np.sqrt(scores) * error_rms[:, None] + np.square(error_rms)[:, None] +
                           (dims + 8) * eps * (1 + scores))
        scale = 1. if modality == 1 else .25
        loss = np.square(prediction - actual_target).mean(1) / scale
        loss_allowance = (2 * np.abs(prediction - actual_target) * error + np.square(error)).mean(1) / scale + 2e-6 * (1 + loss)
    observed = observed_ids.reshape(-1).astype("int64")
    if np.min(observed) < 0 or np.max(observed) >= 64:
        raise AssertionError("factor ID range")
    chosen = scores.argmin(1)
    rows = np.arange(len(chosen))
    regret = scores[rows, observed] - scores[rows, chosen]
    allowance = score_allowance[rows, observed] + score_allowance[rows, chosen]
    if not np.isfinite(prediction).all() or np.any(regret > allowance):
        raise AssertionError("factor argmin exceeds explicit cross-arithmetic allowance")
    mismatched = np.flatnonzero(chosen != observed)
    geometry = nodes.shape[:2]
    differences = {"rows": mismatched, "recorded_factor": observed[mismatched].astype("uint8"),
                   "float64_factor": chosen[mismatched].astype("uint8"), "regret": regret[mismatched],
                   "allowance": allowance[mismatched]}
    return loss.reshape(geometry), loss_allowance.reshape(geometry), chosen.reshape(geometry), {
        "portfolios": len(chosen), "maximum_output_comparison_allowance": float(error.max()),
        "float64_argmin_disagreements": len(mismatched), "maximum_observed_choice_regret": float(regret.max(initial=0)),
        "maximum_factor_score_allowance": float(allowance.max(initial=0)), "first_disagreement_flat_rows": mismatched[:16].tolist(),
        "scope": "Forward-error comparison envelope with explicit transcendental allowances; not an all-input CPU rounding proof."}, differences


def check_hook(log, mac, calls):
    if log["forward_dense_macs"] != mac or log["linear_calls"] != calls or log["training_dense_macs"] != 0 or log["seconds"] < 0:
        raise AssertionError("neural forward/call/gradient ledger")


def audit(args):
    folder, original_folder, residual_folder = Path(args.result_directory), Path(args.base_results), Path(args.residual_results)
    for path, expected in ((args.source, RUNNER_SHA), (args.streaming_source, STREAMING_SHA),
                           (args.protocol, PROTOCOL_SHA), (Path(__file__).with_name("checkpoint_numpy.py"), READER_SHA)):
        if sha(path) != expected:
            raise AssertionError("source binding")
    if sha(folder / "result.json") != args.expected_result_sha:
        raise AssertionError("provider result receipt")
    result = json.loads((folder / "result.json").read_text())
    if result["protocol"] != "decoder-affine-repair-cpu-v1" or not result["complete"] or not result["test_evaluated"]:
        raise AssertionError("incomplete prospective run")
    if result["device"] != "cpu" or result["torch"] != "2.14.1+cpu" or result["cuda_execution"] or result["cpu_threads"] != 1:
        raise AssertionError("explicit CPU execution contract")
    if result["derived_from"]["cuda_source_sha256"] != "23653231750478ca61d8b911d7886b41cc480082d0cf38ffef0bbf203910c08b" or result["derived_from"]["cuda_protocol_sha256"] != "b32af0d66d418632f1220d7aebee71892a6303519db806a671d14950217adac8":
        raise AssertionError("original CUDA source provenance")
    if result["source_sha256"] != RUNNER_SHA or result["streaming_source_sha256"] != STREAMING_SHA or result["protocol_sha256"] != PROTOCOL_SHA:
        raise AssertionError("result source identities")
    if result["old_sealed_data_opened"] or result["critic_reused"] or not result["selection_frozen_before_heldout_generation"]:
        raise AssertionError("data/control causality contract")
    if result["splits"] != {k: list(v) for k, v in SPLITS.items()} or result["ridge_lambda"] != .001 or result["batch_requests"] != 256:
        raise AssertionError("prospective settings")
    if result["budget"] != 25184 or result["kappa"] != KAPPA or result["allowed_changed_parameter_count"] != 5200:
        raise AssertionError("cost/parameter contract")
    exact(result["paths"], [list(p) for p in PATHS], "path order")
    exact(result["path_macs"], PATH_MAC, "per-path inference costs")
    files = members(folder)
    if len(files) != 54:
        raise AssertionError("complete artifact count")
    for name in files:
        bind(folder, name, files)
    base_members, residual_members = members(original_folder, BASE_MANIFEST), members(residual_folder, RESIDUAL_MANIFEST)
    if sha(original_folder / "result.json") != BASE_RESULT or sha(residual_folder / "result.json") != RESIDUAL_RESULT:
        raise AssertionError("frozen generator input results")
    old = json.loads((residual_folder / "result.json").read_text())
    old_rows = {(r["seed"], r["mode"], r["arm"]): r for r in old["runs"]}
    if sorted((r["seed"], r["mode"], r["arm"]) for r in result["runs"]) != sorted(old_rows):
        raise AssertionError("twelve-model coverage")
    tokens, clean = templates()
    templ = archive(bind(folder, result["semantic_templates"]["file"], files))
    exact(templ["tokens"], tokens, "64-template token order")
    for m in range(4):
        exact(templ[f"template_{m}"], clean[m].astype("float32"), "independent template regeneration")
    datasets = {}
    used = {"result.json", result["semantic_templates"]["file"]}
    for split, spec in SPLITS.items():
        info = result["data_artifacts"][split]
        datasets[split] = archive(bind(folder, info["file"], files))
        used.add(info["file"])
        ids, xs, ys = regenerate(*spec, clean)
        exact(datasets[split]["target_factor"], ids, "independent factor regeneration")
        for m in range(4):
            exact(datasets[split][f"input_{m}"], xs[m], "independent noisy input regeneration")
            exact(datasets[split][f"target_{m}"], ys[m], "independent clean target regeneration")
    transformed = transform(datasets["train"])
    exact(result["transformed_target_hashes"], [hashlib.sha256(np.ascontiguousarray(t).tobytes()).hexdigest() for t in transformed], "transformed target hashes")
    totals = {"manifest_files": len(files), "regenerated_data_requests": 7168, "fit_heads": 0,
              "decoded_portfolios_recomputed": 0, "factor_argmins_recomputed": 0,
              "float64_factor_argmin_disagreements": 0, "unchanged_latent_node_arrays": 0,
              "paired_policy_requests": 0, "maximum_utility_replay_error": 0.,
              "maximum_weight_solve_error": 0., "neural_hook_checks": 0, "cpu_accounting_checks": 0}
    rows, differences = [], {}

    for record in result["runs"]:
        identity = tuple(record[k] for k in ("seed", "mode", "arm"))
        prior = old_rows[identity]
        base_name = f"checkpoint_{identity[0]}_{identity[1]}.pt"
        adapter_name = f"residual_{identity[0]}_{identity[1]}_{identity[2]}.pt"
        base_cp = load_checkpoint(bind(original_folder, base_name, base_members))
        adapter = load_checkpoint(bind(residual_folder, adapter_name, residual_members))
        original_state = {"base." + k: v for k, v in base_cp["generator"].items()}
        original_state.update({"drive." + k: v for k, v in adapter["drive"].items()})
        original_state.update({"delta." + k: v for k, v in adapter["delta"].items()})
        if state_hash(original_state) != prior["frozen_generator_sha256"] or state_hash(original_state) != record["original_generator_sha256"]:
            raise AssertionError("full original tensor hash")
        fixed_state = {k: v for k, v in original_state.items() if k not in ALLOWED}
        if state_hash(fixed_state) != record["frozen_non_affine_sha256"]:
            raise AssertionError("frozen non-affine hash")
        info = record["repair_evidence"]
        repair = archive(bind(folder, info["file"], files))
        used.add(info["file"])
        rebuilt = dict(original_state)
        fit_checks = []
        for m in range(4):
            check = audit_fit(repair, record["fits"][m], transformed[m], base_cp["generator"], m)
            fit_checks.append(check)
            totals["maximum_weight_solve_error"] = max(totals["maximum_weight_solve_error"], check["maximum_weight_error_vs_independent_lapack"])
            totals["fit_heads"] += 1
            totals["cpu_accounting_checks"] += 1
            if record["fits"][m]["transformed_target_stream_sha256"] != result["transformed_target_hashes"][m]:
                raise AssertionError("streamed target order/hash")
            for name in ("weight", "bias"):
                rebuilt[f"base.heads.{m}.2.{name}"] = repair[f"head_{m}__new_{name}"]
        if state_hash(rebuilt) != record["repaired_generator_sha256"]:
            raise AssertionError("full repaired tensor hash")
        if sum(v.size for k, v in rebuilt.items() if k in ALLOWED) != 5200:
            raise AssertionError("affine parameter count")
        changes = {k: int(np.count_nonzero(v != original_state[k])) for k, v in rebuilt.items() if not np.array_equal(v, original_state[k])}
        if record["changed_tensors"] != changes or record["changed_parameter_entries"] != sum(changes.values()) or not set(changes).issubset(ALLOWED):
            raise AssertionError("allowed tensor change scope")
        if sum(v.size for v in original_state.values()) != record["registered_parameters_per_model"]:
            raise AssertionError("registered tensor size")
        if record["cpu_dense_contractions"] != sum(v["cpu_dense_contractions"] for v in fit_checks):
            raise AssertionError("run CPU contractions")
        if len(record["training_batches"]) != 16:
            raise AssertionError("training batch coverage")
        for j, batch in enumerate(record["training_batches"]):
            if batch["begin"] != 256 * j or batch["end"] != 256 * (j + 1) or batch["cpu_moments_seconds"] < 0:
                raise AssertionError("streaming batch geometry")
            check_hook(batch["tree"], 256 * 90048, 198)
            check_hook(batch["features"], 256 * 24192, 4)
            totals["neural_hook_checks"] += 2
        old_fixed = PATHS.index(tuple(prior["fixed_path"]))
        if record["old_fixed_path_id"] != old_fixed:
            raise AssertionError("old fixed route binding")
        row = {"seed": identity[0], "mode": identity[1], "arm": identity[2],
               "fit_checks": fit_checks, "evaluation": {}}
        selected = None
        for split in ("select", "test", "ood"):
            summary = record["evaluation"][split]
            ev = archive(bind(folder, summary["evidence_file"], files))
            used.add(summary["evidence_file"])
            n = SPLITS[split][0]
            target_ids = datasets[split]["target_factor"]
            exact(ev["target_factor"], target_ids, "evaluation target factor binding")
            exact(ev["path_macs"], PATH_MAC, "evaluation path MAC")
            exact(ev["original__node_z"], ev["repaired__node_z"], "all latent nodes unchanged")
            if ev["original__node_z"].shape != (n, 21, 12):
                raise AssertionError("latent node geometry")
            totals["unchanged_latent_node_arrays"] += 1
            observed_means, output_checks = {}, {}
            for label in ("original", "repaired"):
                check_hook(summary["executions"][label], n * 90048, 198)
                totals["neural_hook_checks"] += 1
                replayed_loss, allowances, replayed_ids, replay_checks = [], [], [], []
                for m in range(4):
                    loss, allowance, ids, check, changed = replay_head(ev[label + "__node_z"], repair, label, m, clean, tokens,
                                                            datasets[split][f"target_{m}"], ev[label + "__factor_ids"][..., m])
                    if len(changed["rows"]):
                        key = f"{identity[0]}_{identity[1]}_{identity[2]}_{split}_{label}_head{m}"
                        differences.update({key + "__" + field: value for field, value in changed.items()})
                    replayed_loss.append(loss)
                    allowances.append(allowance)
                    replayed_ids.append(ids)
                    replay_checks.append(check)
                    totals["factor_argmins_recomputed"] += n * 21
                    totals["float64_factor_argmin_disagreements"] += check["float64_argmin_disagreements"]
                replayed_loss, allowances = np.stack(replayed_loss, -1), np.stack(allowances, -1)
                error = np.abs(replayed_loss - ev[label + "__losses"])
                if not np.isfinite(error).all() or np.any(error > allowances):
                    raise AssertionError("full decoded loss exceeds explicit rounding envelope")
                quality = np.exp(-replayed_loss)
                utility = .55 * quality.mean(-1) + .45 * quality.prod(-1)
                u_error = np.abs(utility - ev[label + "__utility"])
                u_allowance = .5875 * allowances.sum(-1) + 2e-6
                if not np.isfinite(u_error).all() or np.any(u_error > u_allowance):
                    raise AssertionError("full decoded utility exceeds explicit rounding envelope")
                totals["maximum_utility_replay_error"] = max(totals["maximum_utility_replay_error"], float(u_error.max()))
                totals["decoded_portfolios_recomputed"] += n * 21
                correct = ev[label + "__factor_ids"] == target_ids[:, None, None]
                agree = (ev[label + "__factor_ids"] == ev[label + "__factor_ids"][:, :, :1]).all(2)
                exact(ev[label + "__modality_correct"], correct, "individual semantic correctness")
                exact(ev[label + "__all4correct"], correct.all(2), "joint semantic correctness")
                exact(ev[label + "__all4agree"], agree, "joint agreement distinct from correctness")
                means = {"utility": ev[label + "__utility"].astype("float64").mean(0),
                         "net": ev[label + "__utility"].astype("float64").mean(0) - KAPPA * PATH_MAC,
                         "losses": ev[label + "__losses"].astype("float64").mean(0),
                         "modality_factor_accuracy": correct.mean(0), "all4correct": correct.all(2).mean(0),
                         "all4agree": agree.mean(0)}
                for name, value in means.items():
                    close(summary["path_means"][label][name], value, 1e-12, "path means " + name)
                observed_means[label] = means
                float_ids = np.stack(replayed_ids, -1)
                output_checks[label] = {"heads": replay_checks, "maximum_loss_error": float(error.max()),
                    "maximum_loss_allowance": float(allowances.max()), "maximum_utility_error": float(u_error.max()),
                    "maximum_utility_allowance": float(u_allowance.max()),
                    "float64_all4correct_by_path": (float_ids == target_ids[:, None, None]).all(2).mean(0).tolist(),
                    "float64_all4agree_by_path": (float_ids == float_ids[:, :, :1]).all(2).mean(0).tolist()}
            if split == "select":
                selected = {label: int(observed_means[label]["net"].argmax()) for label in ("original", "repaired")}
                if record["selected_fixed"] != selected:
                    raise AssertionError("fair independent fixed selection")
                for label in ("original", "repaired"):
                    close(record["selection_scores"][label], observed_means[label]["net"], 1e-12, "fixed selection raw scores")
            contrasts = {"stop": (0, 0), "same_old_fixed": (old_fixed, old_fixed),
                         "independently_selected_fixed": (selected["original"], selected["repaired"])}

            comparisons = {}
            for name, (old_id, new_id) in contrasts.items():
                exact(ev[name + "__original_path_id"], old_id, "frozen original contrast path")
                exact(ev[name + "__repaired_path_id"], new_id, "frozen repaired contrast path")
                old_u = ev["original__utility"][:, old_id].astype("float64")
                new_u = ev["repaired__utility"][:, new_id].astype("float64")
                diff_u = new_u - old_u
                diff_net = diff_u - KAPPA * (PATH_MAC[new_id] - PATH_MAC[old_id])
                diff_correct = ev["repaired__all4correct"][:, new_id].astype("int8") - ev["original__all4correct"][:, old_id].astype("int8")
                diff_agree = ev["repaired__all4agree"][:, new_id].astype("int8") - ev["original__all4agree"][:, old_id].astype("int8")
                for suffix, expected in (("utility_difference", diff_u), ("net_difference", diff_net),
                                         ("all4correct_difference", diff_correct), ("all4agree_difference", diff_agree)):
                    close(ev[name + "__" + suffix], expected, 1e-12, "paired contrast evidence")
                report = summary["comparisons"][name]
                for field, expected in (("mean_utility_difference", diff_u.mean()), ("mean_net_difference", diff_net.mean()),
                                        ("all4correct_difference", diff_correct.mean()), ("all4agree_difference", diff_agree.mean())):
                    close(report[field], expected, 1e-12, "paired contrast summary")
                for label, pid in (("original", old_id), ("repaired", new_id)):
                    expected = observed_means[label]
                    item = report[label]
                    if item["path_id"] != pid or item["path"] != list(PATHS[pid]) or item["dense_macs"] != int(PATH_MAC[pid]):
                        raise AssertionError("contrast route/accounting")
                    for field in ("utility", "net", "losses", "modality_factor_accuracy", "all4correct", "all4agree"):
                        close(item[field], expected[field][pid], 1e-12, "contrast endpoint metrics")
                comparisons[name] = report
                totals["paired_policy_requests"] += n
            row["evaluation"][split] = {"output_replay": output_checks, "comparisons": comparisons,
                                       "selected_fixed": selected.copy()}
        expected_final = {"forward_dense_macs": 4096 * 114240 + 3 * 2 * 1024 * 90048,
                          "training_dense_macs": 0, "linear_calls": 16 * 202 + 6 * 198}
        if record["meter_final"] != expected_final:
            raise AssertionError("global neural forward ledger")
        rows.append(row)
    if used != set(files):
        raise AssertionError("unexamined numerical artifact")
    difference_file = Path(args.output).with_name("decoder_affine_numeric_differences.npz")
    np.savez_compressed(difference_file, **differences)
    return {"schema": "decoder-affine-independent-audit-v1", "complete": True,
            "result_sha256": sha(folder / "result.json"), "manifest_sha256": sha(folder / "artifact-manifest.json"),
            "analyzer_sha256": sha(__file__), "checkpoint_reader_sha256": READER_SHA,
            "numpy": np.__version__, "totals": totals, "runs": rows,
            "numeric_differences": {"path": str(difference_file), "bytes": difference_file.stat().st_size,
                                    "sha256": sha(difference_file), "arrays": len(differences)},
            "limitations": ["Training noisy inputs and clean targets were regenerated independently; training neural features were not regenerated.",
                            "Moment-to-weight equations were independently solved with LAPACK, and full original/repaired tensor hashes were reconstructed.",
                            "All heldout outputs were reconstructed from stored latent nodes and heads in float64 NumPy; native CPU float32 argmin disagreements/regrets are explicitly reported.",
                            "The numerical allowance is an explicit engineering comparison envelope, not a theorem for all CPU arithmetic.",
                            "Synthetic64-template correctness/agreement is not natural-media semantic evaluation.",
                            "No conclusion of full NDU training optimality, distribution-independent improvement or wall-time speedup follows from this audit."]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("result-directory", "base-results", "residual-results", "source", "streaming-source",
                 "protocol", "expected-result-sha", "output"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    try:
        checked = audit(args)
    except Exception as exc:
        checked = {"complete": False, "failure": type(exc).__name__ + ": " + str(exc), "traceback": traceback.format_exc()}
    Path(args.output).write_text(json.dumps(checked, indent=2, allow_nan=False) + "\n")
    print(json.dumps({k: checked.get(k) for k in ("complete", "totals", "failure")}))
    raise SystemExit(0 if checked["complete"] else 4)
