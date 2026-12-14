#!/usr/bin/env python3
"""Independent NumPy replay of direct generator repair and all reported choices.

This audits data, selected and candidate predictions, metrics, state hashes,
optimizer receipts, actual hook ledgers and paired contrasts. It does not
independently reexecute the complete AdamW trajectory. Float64 comparison
tolerances are engineering checks, not universal floating-point proofs.
"""
import argparse
import hashlib
import importlib.util
import json
import math
import time
import traceback
from pathlib import Path

import numpy as np
from checkpoint_reader import load_checkpoint, state_hash
from numpy_replay import (sha, exact, members, bind, archive, templates, regenerate,
                          close, sigmoid, root_forward, gamma, head_replay, labels_for)

SOURCE_SHA = "1b9fc429d1c57f712790f743b56057157ff509f80a3160d914ff30f8b6ab2563"
PROTOCOL_SHA = "af1529fafbaf87dccaece8147c29b8c64d83651dff2b74601a3d09bfb043fc86"
CONTRACT_SHA = "1b92ff71001d36c53fa2edfa79492b3bd44614b3d7f74b127ef2c2845b0b410a"
REPLAY_SHA = "16ef5efc387bd3f798fc9c2c404c30f1306cfa29ad9c4c978745cca15a4e3c19"
READER_SHA = "ac9b641ef042c60e9248b7956093bf5af59885a81edd7f021e905be457b35997"
BASE_SOURCE_SHA = "9ba7ff07db3a3666290b8911b6668cfae8aa93f387ed11ffc2ae860af7ec7804"
BASE_RESULT = "4b2f011a81c2ce97ea4d1166ef5abd73a5bca0abe3f6ecde8d2358051c5f2138"
BASE_MANIFEST = "520ddcf4982d881eb9daa7b4fe6543830904ceb999d02b050e004acf12536c1d"
DIMS = (32, 32, 36, 108)
SPLITS = {"train": (4096, 990101, False), "select": (1024, 990202, False),
          "test": (1024, 990303, False), "ood": (1024, 990404, True)}
ARMS = ("decoder_only", "initial_full", "initial_full_factor")
CANDIDATES = (0, 5, 10, 15, 20)
DIFFERENCES, ROOT_REPLAYS = {}, {}
TOTALS = {"requests_regenerated": 0, "candidate_checkpoints": 0, "evaluated_root_rows": 0,
          "head_outputs_replayed": 0, "semantic_argmins": 0, "auxiliary_argmaxes": 0,
          "semantic_float64_disagreements": 0, "auxiliary_float64_disagreements": 0,
          "max_root_float64_error": 0., "max_head_float64_error": 0.,
          "max_head_allowance": 0., "max_auxiliary_float64_error": 0.,
          "max_quality_float64_error": 0., "max_score_float64_error": 0.,
          "training_steps_verified": 0, "hook_layers_verified": 0}


def read_json(path):
    return json.loads(Path(path).read_text())


def save(path, value):
    Path(path).write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def hash_array(value):
    return hashlib.sha256(np.ascontiguousarray(value).tobytes()).hexdigest()


def subset_hash(state, names):
    return state_hash({name: state[name] for name in names})


def numeric_summary(values):
    out = {
        "requests": len(values["utility"]),
        "utility": float(values["utility"].astype("float64").mean()),
        "losses": values["losses"].astype("float64").mean(0).tolist(),
        "modality_full_factor_correctness": values["modality_correct"].mean(0).tolist(),
        "modality_individual_factor_correctness": values["modality_factor_correct"].mean(0).tolist(),
        "all4correct": float(values["all4correct"].mean()),
        "all4agree": float(values["all4agree"].mean())}
    if "aux_logits" in values:
        out.update(auxiliary_factor_accuracy=values["aux_factor_correct"].mean(0).tolist(),
                   auxiliary_all3correct=float(values["aux_all3correct"].mean()),
                   auxiliary_ce=float(values["aux_ce"].astype("float64").mean()))
    return out


def check_summary(report, computed):
    for name, want in computed.items():
        close(report[name], want, "summary/" + name, 2e-12, 2e-12)


def bounded(native, expected, allowance, label):
    native, expected = np.asarray(native), np.asarray(expected)
    if native.shape != expected.shape or expected.shape != allowance.shape:
        raise AssertionError("comparison geometry " + label)
    if not np.isfinite(native).all() or not np.isfinite(expected).all() or not np.isfinite(allowance).all():
        raise AssertionError("nonfinite comparison " + label)
    error = np.abs(native.astype("float64") - expected)
    if np.any(error > allowance):
        raise AssertionError(label + " exceeds predeclared arithmetic allowance: " + str(float(error.max())))
    return float(error.max(initial=0))


def check_values(values, data, generator, auxiliary, mode, clean, tokens, key):
    n = len(data["factor_id"])
    xs = [data[f"input_{m}"] for m in range(4)]
    target = [data[f"target_{m}"] for m in range(4)]
    true_factors, true_ids = data["factors"], data["factor_id"]
    exact(values["target_factors"], true_factors, key + "/truth")
    exact(values["target_id"], true_ids, key + "/truth ids")
    recomputed_root = root_forward(xs, generator, mode)
    native_root = values["root_z"]
    err = close(native_root, recomputed_root, key + "/root", 2e-5, 2e-5)
    TOTALS["max_root_float64_error"] = max(TOTALS["max_root_float64_error"], err)
    TOTALS["evaluated_root_rows"] += n
    ROOT_REPLAYS[key + "__root_float64"] = recomputed_root
    ROOT_REPLAYS[key + "__native_minus_float64"] = native_root.astype("float64") - recomputed_root
    outputs = []
    for m in range(4):
        observed = values[f"prediction_{m}"]
        expected, allowance = head_replay(native_root, generator, m)
        err = bounded(observed, expected, allowance, key + f"/head{m}")
        TOTALS["max_head_float64_error"] = max(TOTALS["max_head_float64_error"], err)
        TOTALS["max_head_allowance"] = max(TOTALS["max_head_allowance"], float(allowance.max()))
        TOTALS["head_outputs_replayed"] += n
        outputs.append(observed.astype("float64"))
    logits = outputs[0].reshape(n, 4, 8)
    lp = logits - np.logaddexp.reduce(logits, axis=-1, keepdims=True)
    true_tokens = target[0].reshape(n, 4, 8).argmax(-1)
    ce = -lp[np.arange(n)[:, None], np.arange(4)[None], true_tokens].mean(1) / math.log(8)
    loss = np.stack([ce] + [
        np.square(outputs[m] - target[m].astype("float64")).mean(1) / (1. if m == 1 else .25)
        for m in range(1, 4)], 1)
    quality = np.exp(-loss)
    utility = .55 * quality.mean(1) + .45 * quality.prod(1)
    err = close(values["utility"], utility, key + "/U", 3e-6, 3e-6)
    close(values["losses"], loss, key + "/losses", 3e-6, 3e-6)
    TOTALS["max_quality_float64_error"] = max(TOTALS["max_quality_float64_error"], err)
    scores = values["semantic_scores"]
    if scores.shape != (n, 4, 64):
        raise AssertionError("semantic scores geometry")
    ids = scores.argmin(-1)
    exact(values["decoded_ids"], ids, key + "/native score argmin")
    exact(values["decoded_factors"], labels_for(ids.reshape(-1)).reshape(n, 4, 3),
          key + "/decoded factor map")
    for m in range(4):
        if m == 0:
            expected = -sum(lp[:, j, tokens[:, j]] for j in range(4)) / 4.
            allowance = 3e-6 * (1 + np.abs(expected))
        else:
            expected = np.square(outputs[m][:, None]
                                 - clean[m].astype("float32").astype("float64")[None]).mean(-1)
            allowance = 2 * gamma(DIMS[m] + 2) * expected + 8 * np.finfo("float32").eps * (1 + expected)
        err = bounded(scores[:, m], expected, allowance, key + f"/scores{m}")
        TOTALS["max_score_float64_error"] = max(TOTALS["max_score_float64_error"], err)
        chosen, observed = expected.argmin(1), ids[:, m]
        rr = np.arange(n)
        regret = expected[rr, observed] - expected[rr, chosen]
        envelope = allowance[rr, observed] + allowance[rr, chosen]
        if np.any(regret > envelope):
            raise AssertionError("semantic argmin exceeds its numerical envelope")
        changed = np.flatnonzero(chosen != observed)
        if len(changed):
            for name, value in {"request": changed, "native": observed[changed],
                                "float64": chosen[changed], "regret": regret[changed],
                                "allowance": envelope[changed]}.items():
                DIFFERENCES[key + f"__head{m}__" + name] = value
        TOTALS["semantic_float64_disagreements"] += len(changed)
        TOTALS["semantic_argmins"] += n
    correct = ids == true_ids[:, None]
    factor_correct = values["decoded_factors"] == true_factors[:, None]
    exact(values["modality_correct"], correct, key + "/modality correct")
    exact(values["modality_factor_correct"], factor_correct, key + "/factor correct")
    exact(values["all4correct"], correct.all(1), key + "/joint correct")
    exact(values["all4agree"], (ids == ids[:, :1]).all(1), key + "/agreement")
    if auxiliary is not None:
        x = native_root.astype("float64")
        w, b = auxiliary["weight"].astype("float64"), auxiliary["bias"].astype("float64")
        expected = x @ w.T + b
        allowance = gamma(13) * (np.abs(x) @ np.abs(w).T + np.abs(b)) + 2 * np.finfo("float32").eps
        observed = values["aux_logits"].reshape(n, 12)
        err = bounded(observed, expected, allowance, key + "/aux logits")
        TOTALS["max_auxiliary_float64_error"] = max(TOTALS["max_auxiliary_float64_error"], err)
        native = observed.reshape(n, 3, 4).astype("float64")
        decision = native.argmax(-1)
        exact(values["aux_decisions"], decision, key + "/aux decisions")
        exact(values["aux_factor_correct"], decision == true_factors, key + "/aux factor correct")
        exact(values["aux_all3correct"], (decision == true_factors).all(1), key + "/aux joint correct")
        alp = native - np.logaddexp.reduce(native, axis=-1, keepdims=True)
        ace = -alp[np.arange(n)[:, None], np.arange(3)[None], true_factors].mean(1)
        close(values["aux_ce"], ace, key + "/aux CE", 3e-6, 3e-6)
        expected = expected.reshape(n, 3, 4)
        allowance = allowance.reshape(n, 3, 4)
        choice = expected.argmax(-1)
        rr, ff = np.arange(n)[:, None], np.arange(3)[None]
        regret = expected[rr, ff, choice] - expected[rr, ff, decision]
        bound = allowance[rr, ff, choice] + allowance[rr, ff, decision]
        if np.any(regret > bound):
            raise AssertionError("auxiliary argmax exceeds its numerical envelope")
        rows, factors = np.nonzero(choice != decision)
        if len(rows):
            for name, value in {"request": rows, "factor": factors,
                                "native": decision[rows, factors], "float64": choice[rows, factors],
                                "regret": regret[rows, factors], "allowance": bound[rows, factors]}.items():
                DIFFERENCES[key + "__aux__" + name] = value
        TOTALS["auxiliary_float64_disagreements"] += len(rows)
        TOTALS["auxiliary_argmaxes"] += 3 * n
    return numeric_summary(values)


def trainable(name, arm):
    if name.startswith("heads."):
        return True
    if arm == "decoder_only":
        return False
    return not (name.startswith("refine.") or name.startswith("core.gates.")
                or name in {"core.recovery", "core.regeneration", "core.adaptation", "core.decay"})


def check_execution(row, forward, training, calls):
    exact(row["forward_dense_macs"], forward, "phase forward MAC")
    exact(row["training_dense_macs"], training, "phase train MAC")
    exact(row["linear_calls"], calls, "phase Linear calls")
    if row["seconds"] < 0 or row.get("cpu_process_seconds", 0) < 0:
        raise AssertionError("negative execution timing")


def check_ledger(ledger, weights, arm, batches, training, auxiliary=True):
    expected_names = {"generator." + name.removesuffix(".weight"): value
                      for name, value in weights.items()
                      if name.endswith(".weight") and value.ndim == 2}
    if auxiliary:
        expected_names["auxiliary."] = np.zeros((12, 12))
    exact(set(ledger["layers"]), set(expected_names), "hook layer coverage")
    forward = backward = count = 0
    for key, weight in expected_names.items():
        name = key.removeprefix("generator.")
        is_aux = key == "auxiliary."
        called = not name.startswith("refine.")
        calls = batches if called else 0
        contraction = int(np.prod(weight.shape)) * 256
        full = arm != "decoder_only"
        if is_aux:
            input_grad, weight_grad = full, True
        elif name.startswith("enc."):
            input_grad, weight_grad = False, full
        elif name.startswith("heads."):
            input_grad, weight_grad = full or name.endswith(".2"), True
        elif name.startswith("core.gates"):
            input_grad, weight_grad = full, False
        elif name.startswith("refine."):
            input_grad = weight_grad = False
        else:
            input_grad = weight_grad = full
        reached = training and called and (input_grad or weight_grad)
        expected = {
            "forward_calls": calls, "forward_macs": calls * contraction,
            "training_forward_calls": calls if training else 0,
            "output_gradient_calls": calls if reached else 0,
            "input_gradient_macs": calls * contraction if reached and input_grad else 0,
            "weight_gradient_macs": calls * contraction if reached and weight_grad else 0}
        exact(ledger["layers"][key], expected, "actual reached gradient layer " + key)
        forward += expected["forward_macs"]
        backward += expected["input_gradient_macs"] + expected["weight_gradient_macs"]
        count += calls
        TOTALS["hook_layers_verified"] += 1
    exact(ledger["forward_dense_macs"], forward, "hook total forward")
    exact(ledger["training_forward_dense_macs"], forward if training else 0, "hook training forward")
    exact(ledger["actual_reached_backward_dense_macs"], backward, "hook actual backward")
    exact(ledger["training_dense_macs"], backward + (forward if training else 0), "hook total train")
    exact(ledger["linear_calls"], count, "hook total calls")


def checked_descriptor(report, path):
    exact(report["file"], Path(path).name, "artifact filename descriptor")
    exact(report["bytes"], Path(path).stat().st_size, "artifact size descriptor")
    exact(report["sha256"], sha(path), "artifact hash descriptor")


def check_optimizer(payload, generator, auxiliary, record):
    state = payload["optimizer_state_final"]
    if len(state["param_groups"]) != 1:
        raise AssertionError("single fixed AdamW parameter group required")
    group = state["param_groups"][0]
    for key, expected in {"lr": .001, "weight_decay": .0001, "betas": (.9, .999),
                          "eps": 1e-8, "amsgrad": False, "foreach": False}.items():
        exact(group[key], expected, "fixed optimizer " + key)
    names = [name for name in generator if trainable(name, record["arm"])]
    # State_dict order follows registered parameters. The runner records the
    # named_parameters order; verify names, then follow that exact audited order.
    exact(set(names), set(record["generator_trainable_names"]), "optimizer active names")
    names = record["generator_trainable_names"]
    parameters = [generator[name] for name in names] + [auxiliary["weight"], auxiliary["bias"]]
    ids = group["params"]
    if len(ids) != len(parameters) or len(set(ids)) != len(ids) or set(ids) != set(state["state"]):
        raise AssertionError("optimizer parameter state coverage")
    for idx, parameter in zip(ids, parameters):
        row = state["state"][idx]
        if float(row["step"]) != 320 or np.asarray(row["step"]).shape != ():
            raise AssertionError("optimizer step receipt is not320")
        for moment in ("exp_avg", "exp_avg_sq"):
            value = row[moment]
            if value.shape != parameter.shape or not np.isfinite(value).all():
                raise AssertionError("optimizer moment geometry/finite")
        if np.any(row["exp_avg_sq"] < 0):
            raise AssertionError("negative second moment")
    exact(record["trainable_parameter_count"], sum(p.size for p in parameters), "trainable size")
    TOTALS["training_steps_verified"] += 320


def audit(args):
    folder, original = Path(args.result_directory), Path(args.base_results)
    for path, expected in ((args.source, SOURCE_SHA), (args.protocol, PROTOCOL_SHA),
                           (args.contract_source, CONTRACT_SHA), (args.base_source, BASE_SOURCE_SHA),
                           (Path(__file__).with_name("numpy_replay.py"), REPLAY_SHA),
                           (Path(__file__).with_name("checkpoint_reader.py"), READER_SHA)):
        exact(sha(path), expected, "audited source binding")
    exact(sha(folder / "result.json"), args.expected_result_sha, "provider result identity")
    report = read_json(folder / "result.json")
    manifest = members(folder, args.expected_manifest_sha)
    if len(manifest) != 112:
        raise AssertionError("complete cohort must contain112 scientific artifacts")
    for name in manifest:
        bind(folder, name, manifest)
    exact(sha(original / "result.json"), BASE_RESULT, "original result")
    original_manifest = members(original, BASE_MANIFEST)
    if not report["complete"] or not report["test_evaluated"] or not report["test_data_generated"]:
        raise AssertionError("incomplete cohort cannot pass full audit")
    exact(report["protocol"], "direct-generator-repair-v1", "protocol identity")
    for name, expected in (("source_sha256", SOURCE_SHA), ("protocol_sha256", PROTOCOL_SHA),
                           ("contract_source_sha256", CONTRACT_SHA)):
        exact(report[name], expected, "source receipt")
    if report["old_sealed_data_opened"] or report["critic_reused"] or report["dictionary_used_for_generation"]:
        raise AssertionError("scientific scope violation")
    runtime = report["runtime"]
    if (runtime["device"] != "cuda" or "T4" not in runtime["device_name"]
            or runtime["matmul_tf32"] or runtime["cudnn_tf32"]
            or not runtime["deterministic_algorithms"]
            or runtime["threads"] != 1 or runtime["dtype"] != "float32"
            or runtime["AMP"] or runtime["torch_compile"]
            or runtime["CUBLAS_WORKSPACE_CONFIG"] != ":4096:8"):
        raise AssertionError("actual runtime contract")
    spec = importlib.util.spec_from_file_location("audited_repair_contract", args.contract_source)
    config = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(config)
    exact(report["contract_sha256"], config.canonical_hash(config.contract()), "contract identity")
    exact(report["contract"], json.loads(json.dumps(config.contract())), "complete contract")
    if len(report["runs"]) != 18:
        raise AssertionError("eighteen trajectories required")
    expected_keys = {(seed, mode, arm) for seed in (11, 23, 37)
                     for mode in ("hepta", "ordinary") for arm in ARMS}
    by_key = {(r["seed"], r["mode"], r["arm"]): r for r in report["runs"]}
    exact(set(by_key), expected_keys, "cohort identities")
    events = report["events"]
    train_done = [e for e in events if e["name"] == "training_finished"]
    select_started = [e for e in events if e["name"] == "selection_started"]
    select_done = [e for e in events if e["name"] == "selection_finished"]
    freeze_events = [e for e in events if e["name"] == "all_selection_frozen"]
    if len(train_done) != 18 or len(select_started) != 18 or len(select_done) != 18 or len(freeze_events) != 1:
        raise AssertionError("phase event coverage")
    if max(e["seconds_from_start"] for e in train_done) >= min(e["seconds_from_start"] for e in select_started):
        raise AssertionError("candidate selection preceded all training")
    if max(e["seconds_from_start"] for e in select_done) >= freeze_events[0]["seconds_from_start"]:
        raise AssertionError("freeze preceded all selections")
    for e in events:
        if e["name"] == "data_generated" and e["split"] in ("test", "ood"):
            if e["seconds_from_start"] <= freeze_events[0]["seconds_from_start"]:
                raise AssertionError("heldout data generated before freeze")
    if not all(events[i]["seconds_from_start"] <= events[i + 1]["seconds_from_start"]
               for i in range(len(events) - 1)):
        raise AssertionError("nonmonotone event times")
    tokens, clean = templates()
    dictionary = archive(bind(folder, "semantic_templates.npz", manifest))
    exact(dictionary["tokens"], tokens, "measurement token dictionary")
    exact(dictionary["factors"], labels_for(np.arange(64)), "measurement factor dictionary")
    for m in range(4):
        exact(dictionary[f"template_{m}"], clean[m].astype("float32"), "measurement template")
    data = {}
    for split, (n, seed, ood) in SPLITS.items():
        p = bind(folder, f"data_{split}.npz", manifest)
        checked_descriptor(report["data_artifacts"][split], p)
        data[split] = archive(p)
        ids, xs, ys = regenerate(n, seed, ood, clean)
        exact(data[split]["factor_id"], ids, "fresh support ids")
        exact(data[split]["factors"], labels_for(ids), "fresh factors")
        for m in range(4):
            exact(data[split][f"input_{m}"], xs[m], "fresh noisy input")
            exact(data[split][f"target_{m}"], ys[m], "fresh target")
        TOTALS["requests_regenerated"] += n
    permutations = archive(bind(folder, "shuffle_permutations.npz", manifest))
    for seed in (11, 23, 37):
        expected = np.stack([np.random.default_rng(992000 + seed + epoch).permutation(4096)
                             for epoch in range(1, 21)])
        exact(permutations[f"seed_{seed}"], expected, "fixed paired shuffle")
        exact(report["shuffle_epoch_hashes"][str(seed)], [hash_array(row) for row in expected],
              "shuffle epoch hashes")
    freeze_path = bind(folder, "selection_freeze.json", manifest)
    checked_descriptor(report["selection_freeze"], freeze_path)
    freeze = read_json(freeze_path)
    if freeze["test_or_ood_generated"] or not freeze["all_training_complete"] or len(freeze["choices"]) != 18:
        raise AssertionError("selection freeze coverage/causality")
    choices = {r["key"]: r for r in freeze["choices"]}
    baseline_values, selected_values, initial_auxiliary = {}, {}, {}
    original_weights = {}
    for seed in (11, 23, 37):
        for mode in ("hepta", "ordinary"):
            p = bind(original, f"checkpoint_{seed}_{mode}.pt", original_manifest)
            original_weights[(seed, mode)] = load_checkpoint(p)["generator"]
            base_key = f"{seed}_{mode}"
            base_report = report["original_baselines"][base_key]
            exact(base_report["generator_sha256"], state_hash(original_weights[(seed, mode)]),
                  "paired original checkpoint hash")
            for split in ("test", "ood"):
                p = bind(folder, f"baseline_{base_key}_{split}.npz", manifest)
                values = archive(p)
                found = check_values(values, data[split], original_weights[(seed, mode)],
                                     None, mode, clean, tokens, f"baseline_{base_key}_{split}")
                check_summary(base_report["evaluation"][split], found)
                checked_descriptor(base_report["evaluation"][split]["evidence"], p)
                check_execution(base_report["evaluation"][split]["execution"], 1024 * 10368, 0, 72)
                baseline_values[(seed, mode, split)] = values
            check_ledger(base_report["hook_ledger"], original_weights[(seed, mode)],
                         "initial_full", 8, False, False)

    summaries = []
    for record in report["runs"]:
        seed, mode, arm, key = record["seed"], record["mode"], record["arm"], record["key"]
        original_state = original_weights[(seed, mode)]
        names = [name for name in original_state if trainable(name, arm)]
        frozen_names = [name for name in original_state if not trainable(name, arm)]
        exact(set(record["generator_trainable_names"]), set(names), "trainable parameter names")
        exact(set(record["generator_frozen_names"]), set(frozen_names), "frozen parameter names")
        exact(record["initial_generator_sha256"], state_hash(original_state), "identical original initializer")
        exact(record["frozen_parameter_sha256"], subset_hash(original_state, frozen_names), "frozen parameter hash")
        exact(record["auxiliary_seed"], 991000 + seed, "paired auxiliary seed")
        coefficient = .25 if arm == "initial_full_factor" else 0.
        exact(record["auxiliary_coefficient"], coefficient, "fixed auxiliary coefficient")
        expected_witness = {
            **{"generator." + name: trainable(name, arm) for name in original_state},
            "auxiliary.weight": True, "auxiliary.bias": True}
        exact(record["first_backward_parameter_reachability"], expected_witness, "actual parameter gradient reach")
        train_mac = 21792 if arm == "decoder_only" else 28464
        exact(record["first_backward_hook_counts"],
              {"forward_dense_macs": 256 * 10512, "training_dense_macs": 256 * train_mac,
               "linear_calls": 19}, "first actual backward counts")
        check_execution(record["training"], 4096 * 20 * 10512, 4096 * 20 * train_mac, 320 * 19)
        check_ledger(record["training_hook_ledger"], original_state, arm, 320, True)
        weight_path = bind(folder, f"weights_{key}.pt", manifest)
        checked_descriptor(record["weights"], weight_path)
        payload = load_checkpoint(weight_path)
        exact((payload["seed"], payload["mode"], payload["arm"], payload["width"]),
              (seed, mode, arm, 12), "trained checkpoint identity")
        exact(payload["source_sha256"], SOURCE_SHA, "checkpoint source identity")
        exact(payload["contract_sha256"], report["contract_sha256"], "checkpoint contract identity")
        exact(payload["steps"], 320, "checkpoint update count")
        exact(set(payload["candidates"]), {str(e) for e in CANDIDATES}, "checkpoint candidate coverage")
        for epoch in CANDIDATES:
            candidate = payload["candidates"][str(epoch)]
            for name, value in candidate["generator"].items():
                if name not in original_state or value.shape != original_state[name].shape or not np.isfinite(value).all():
                    raise AssertionError("candidate parameter geometry")
                if name in frozen_names or epoch == 0:
                    exact(value, original_state[name], "unchanged declared frozen parameter")
            exact(set(candidate["generator"]), set(original_state), "candidate parameter coverage")
            exact(set(candidate["auxiliary"]), {"weight", "bias"}, "auxiliary parameter coverage")
            if candidate["auxiliary"]["weight"].shape != (12, 12) or candidate["auxiliary"]["bias"].shape != (12,):
                raise AssertionError("auxiliary geometry")
            for name in ("generator", "auxiliary"):
                observed = state_hash(candidate[name])
                exact(candidate[name + "_sha256"], observed, "candidate tensor state hash")
                exact(record["candidate_hashes"][str(epoch)][name], observed, "candidate result state hash")
            TOTALS["candidate_checkpoints"] += 1
        auxiliary0 = payload["candidates"]["0"]["auxiliary"]
        exact(record["initial_auxiliary_sha256"], state_hash(auxiliary0), "initial auxiliary hash")
        if seed not in initial_auxiliary:
            initial_auxiliary[seed] = auxiliary0
        for name in auxiliary0:
            exact(auxiliary0[name], initial_auxiliary[seed][name], "shared paired auxiliary initialization")
        final = payload["candidates"]["20"]
        exact(record["final_generator_sha256"], state_hash(final["generator"]), "final generator state")
        exact(record["final_auxiliary_sha256"], state_hash(final["auxiliary"]), "final auxiliary state")
        check_optimizer(payload, final["generator"], final["auxiliary"], record)
        trace_path = bind(folder, f"training_{key}.npz", manifest)
        checked_descriptor(record["training_trace"], trace_path)
        trace = archive(trace_path)
        exact(trace["columns"], np.asarray(["epoch", "step", "batch", "total_loss", "main_loss",
                                            "aux_loss", "utility", "preclip_norm", "loss_text",
                                            "loss_audio", "loss_image", "loss_video"]), "training trace columns")
        v = trace["values"]
        if v.shape != (320, 12) or not np.isfinite(v).all():
            raise AssertionError("training trace finite/shape")
        exact(v[:, 0], np.repeat(np.arange(1, 21), 16), "epoch trace")
        exact(v[:, 1], np.arange(1, 321), "step trace")
        exact(v[:, 2], np.tile(np.arange(16), 20), "batch trace")
        close(v[:, 3], v[:, 4] + coefficient * v[:, 5], "optimized objective trace", 3e-6, 3e-6)
        close(v[:, 4], 1 - v[:, 6], "main utility trace", 3e-6, 3e-6)
        if np.any(v[:, 5] < 0) or np.any(v[:, 7:] < 0) or np.any(v[:, 6] < 0) or np.any(v[:, 6] > 1):
            raise AssertionError("loss/norm/utility range")
        exact(record["clipped_steps"], int((v[:, 7] > 1.).sum()), "clipped step count")
        close(record["gradient_norm_max"], v[:, 7].max(), "maximum gradient norm", 0, 0)
        selection_path = bind(folder, f"selection_{key}.npz", manifest)
        checked_descriptor(record["selection_evidence"], selection_path)
        selection = archive(selection_path)
        exact(selection["candidate_epochs"], np.asarray(CANDIDATES), "selection epoch sequence")
        candidate_summaries = []
        for epoch in CANDIDATES:
            prefix = f"epoch_{epoch}__"
            values = {name.removeprefix(prefix): value for name, value in selection.items()
                      if name.startswith(prefix)}
            candidate = payload["candidates"][str(epoch)]
            found = check_values(values, data["select"], candidate["generator"], candidate["auxiliary"],
                                 mode, clean, tokens, f"select_{key}_epoch{epoch}")
            source_record = record["candidate_selection"][CANDIDATES.index(epoch)]
            exact(source_record["epoch"], epoch, "candidate epoch row")
            check_summary(source_record, found)
            check_execution(source_record["execution"], 1024 * 10512, 0, 76)
            candidate_summaries.append(found)
        scores = np.asarray([v["utility"] for v in candidate_summaries])
        exact(selection["selection_scores"], scores, "raw selection scores")
        best_epoch = CANDIDATES[int(scores.argmax())]
        exact(record["selected_epoch"], best_epoch, "earliest maximum select choice")
        exact(int(selection["selected_epoch"]), best_epoch, "raw selected epoch")
        chosen = choices[key]
        exact(chosen["selected_epoch"], best_epoch, "frozen selected epoch")
        exact(chosen["candidate_scores"], scores.tolist(), "frozen candidate scores")
        exact(chosen["weights_sha256"], sha(weight_path), "frozen training weights")
        exact(chosen["selection_evidence_sha256"], sha(selection_path), "frozen selection evidence")
        selected = payload["candidates"][str(best_epoch)]
        for name in ("generator", "auxiliary"):
            exact(chosen["selected_" + name + "_sha256"], state_hash(selected[name]), "frozen selected state")
        check_ledger(record["selection_hook_ledger"], original_state, arm, 20, False)
        for split in ("test", "ood"):
            p = bind(folder, f"heldout_{key}_{split}.npz", manifest)
            values = archive(p)
            found = check_values(values, data[split], selected["generator"], selected["auxiliary"],
                                 mode, clean, tokens, f"heldout_{key}_{split}")
            check_summary(record["evaluation"][split], found)
            checked_descriptor(record["evaluation"][split]["evidence"], p)
            check_execution(record["evaluation"][split]["execution"], 1024 * 10512, 0, 76)
            selected_values[(seed, mode, arm, split)] = values
            summaries.append({"seed": seed, "mode": mode, "arm": arm, "split": split,
                              "selected_epoch": best_epoch, **found})
        check_ledger(record["heldout_hook_ledger"], original_state, arm, 8, False)
    paired_path = bind(folder, "paired_deltas.npz", manifest)
    paired = archive(paired_path)
    comparison_path = bind(folder, "paired_comparisons.json", manifest)
    compared = read_json(comparison_path)["rows"]
    if len(compared) != 36:
        raise AssertionError("three contrasts x six bases x two splits")
    expected_pairs, comparisons = {}, []
    for seed in (11, 23, 37):
        for mode in ("hepta", "ordinary"):
            for split in ("test", "ood"):
                for name, left_arm, right_arm in (
                    ("decoder_minus_original", "decoder_only", None),
                    ("full_minus_decoder", "initial_full", "decoder_only"),
                    ("factor_minus_full", "initial_full_factor", "initial_full")):
                    left = selected_values[(seed, mode, left_arm, split)]
                    right = baseline_values[(seed, mode, split)] if right_arm is None else selected_values[(seed, mode, right_arm, split)]
                    row = {"seed": seed, "mode": mode, "split": split, "contrast": name}
                    for metric in ("utility", "all4correct", "all4agree", "modality_correct"):
                        delta = left[metric].astype("float64") - right[metric].astype("float64")
                        expected_pairs[f"{seed}_{mode}_{split}_{name}__{metric}"] = delta
                        mean = delta.mean(0)
                        row[metric + "_delta"] = float(mean) if np.ndim(mean) == 0 else mean.tolist()
                    comparisons.append(row)
    exact(set(paired), set(expected_pairs), "paired raw metric coverage")
    for name in paired:
        exact(paired[name], expected_pairs[name], "paired per-request delta")
    exact(compared, comparisons, "paired descriptive rows")
    checked_descriptor(report["paired_deltas"], paired_path)
    checked_descriptor(report["paired_comparisons"], comparison_path)
    planned = config.planned_cost()
    exact(report["planned_cost"], planned, "declared whole-cohort ledger")
    actual = {
        "all_forward_dense_macs": 16984276992,
        "training_forward_dense_macs": 15500574720,
        "training_backward_dense_macs": 23191879680,
        "all_forward_backward_dense_macs": 40176156672,
        "all_linear_calls": 119880,
        "optimizer_steps": 5760,
        "parameter_update_entries": 52600320}
    exact(report["actual_cost"], actual, "actual whole-cohort ledger")
    exact(report["all_executed_hook_cost"],
          {"forward_dense_macs": 16984276992, "training_forward_dense_macs": 15500574720,
           "reached_backward_dense_macs": 23191879680, "linear_calls": 119880},
          "terminal executed hook ledger")
    if TOTALS["candidate_checkpoints"] != 90 or TOTALS["training_steps_verified"] != 5760:
        raise AssertionError("candidate/optimizer coverage")
    if TOTALS["evaluated_root_rows"] != (18 * 7 + 6 * 2) * 1024:
        raise AssertionError("root replay coverage")
    groups = []
    for mode in ("hepta", "ordinary"):
        for split in ("test", "ood"):
            for arm in ARMS:
                rows = [r for r in summaries if (r["mode"], r["split"], r["arm"]) == (mode, split, arm)]
                groups.append({
                    "mode": mode, "split": split, "arm": arm,
                    "base_seeds": [r["seed"] for r in rows],
                    "all4correct_by_seed": [r["all4correct"] for r in rows],
                    "all4correct_mean_across_base_seeds": float(np.mean([r["all4correct"] for r in rows])),
                    "all4agree_by_seed": [r["all4agree"] for r in rows],
                    "utility_by_seed": [r["utility"] for r in rows],
                    "utility_mean_across_base_seeds": float(np.mean([r["utility"] for r in rows])),
                    "auxiliary_all3correct_by_seed": [r["auxiliary_all3correct"] for r in rows],
                    "selected_epochs": [r["selected_epoch"] for r in rows]})
    contrasts = []
    for mode in ("hepta", "ordinary"):
        for split in ("test", "ood"):
            for name in ("decoder_minus_original", "full_minus_decoder", "factor_minus_full"):
                rows = [r for r in comparisons if (r["mode"], r["split"], r["contrast"]) == (mode, split, name)]
                contrasts.append({
                    "mode": mode, "split": split, "contrast": name,
                    "base_seeds": [r["seed"] for r in rows],
                    "all4correct_delta_by_seed": [r["all4correct_delta"] for r in rows],
                    "all4correct_delta_mean_across_base_seeds": float(np.mean([r["all4correct_delta"] for r in rows])),
                    "utility_delta_by_seed": [r["utility_delta"] for r in rows],
                    "utility_delta_mean_across_base_seeds": float(np.mean([r["utility_delta"] for r in rows]))})
    return {"complete": True, "result_sha256": sha(folder / "result.json"),
            "manifest_sha256": sha(folder / "artifact-manifest.json"),
            "members_verified": len(manifest), "source_sha256": SOURCE_SHA,
            "protocol_sha256": PROTOCOL_SHA, "actual_runtime": runtime,
            "scientific_elapsed_seconds": report["elapsed_seconds"],
            "scope": "Independent data/checkpoint/value/selection/metric/actual-hook/optimizer-receipt replay; full AdamW trajectory was not reexecuted.",
            "numerical_scope": "Float64 arithmetic comparisons plus explicit engineering allowances; no universal floating-point certificate.",
            "replication_scope": "Three paired pretrained base seeds within each mode; requests/arms share data and initialization.",
            "totals": TOTALS, "cost": actual, "heldout_rows": summaries,
            "paired_contrasts": comparisons, "seed_groups": groups, "seed_contrast_groups": contrasts}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--result-directory", required=True)
    parser.add_argument("--base-results", required=True)
    parser.add_argument("--base-source", required=True)
    parser.add_argument("--source", required=True)
    parser.add_argument("--protocol", required=True)
    parser.add_argument("--contract-source", required=True)
    parser.add_argument("--expected-result-sha", required=True)
    parser.add_argument("--expected-manifest-sha", required=True)
    parser.add_argument("--output-prefix", required=True)
    args = parser.parse_args()
    started, cpu_started = time.perf_counter(), time.process_time()
    prefix = Path(args.output_prefix)
    prefix.parent.mkdir(parents=True, exist_ok=True)
    try:
        result = audit(args)
    except Exception as exc:
        result = {"complete": False, "error": type(exc).__name__ + ": " + str(exc),
                  "traceback": traceback.format_exc(), "totals": TOTALS}
    difference_path = prefix.with_name(prefix.name + "_numeric_differences.npz")
    root_path = prefix.with_name(prefix.name + "_root_replay.npz")
    np.savez_compressed(difference_path, **DIFFERENCES)
    np.savez_compressed(root_path, **ROOT_REPLAYS)
    result.update(auditor_sha256=sha(__file__),
                  elapsed_seconds=time.perf_counter() - started,
                  cpu_process_seconds=time.process_time() - cpu_started,
                  numeric_difference_artifact={"path": str(difference_path), "sha256": sha(difference_path),
                                               "bytes": difference_path.stat().st_size},
                  root_replay_artifact={"path": str(root_path), "sha256": sha(root_path),
                                        "bytes": root_path.stat().st_size})
    output = prefix.with_suffix(".json")
    save(output, result)
    if result["complete"]:
        brief = {k: result[k] for k in ("complete", "result_sha256", "manifest_sha256",
                  "members_verified", "totals", "cost", "actual_runtime",
                  "scientific_elapsed_seconds", "seed_groups", "seed_contrast_groups",
                  "scope", "numerical_scope", "replication_scope")}
        save(prefix.with_name(prefix.name + "_brief.json"), brief)
    print(json.dumps({"complete": result["complete"], "output": str(output),
                      "sha256": sha(output), "totals": TOTALS,
                      "error": result.get("error")}))
    raise SystemExit(0 if result["complete"] else 3)



