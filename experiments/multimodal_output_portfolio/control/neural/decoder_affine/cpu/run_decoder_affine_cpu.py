#!/usr/bin/env python3
"""Explicit CPU variant of frozen-feature decoder-affine repair; original CUDA source is unchanged."""
import argparse
import copy
import hashlib
import importlib.util
import itertools
import json
import os
import sys
import time
import traceback
from pathlib import Path

os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"
import numpy as np
import torch

BASE_SHA = "9ba7ff07db3a3666290b8911b6668cfae8aa93f387ed11ffc2ae860af7ec7804"
RESIDUAL_SHA = "ad5069bf236ee16b103a0def0dea2654886e0de7d7d24cfa521fc1cc6d67603e"
BASE_RESULT = "4b2f011a81c2ce97ea4d1166ef5abd73a5bca0abe3f6ecde8d2358051c5f2138"
BASE_MANIFEST = "520ddcf4982d881eb9daa7b4fe6543830904ceb999d02b050e004acf12536c1d"
RESIDUAL_RESULT = "fe8c5da8b87159b3039b8548dbce55947c6d9113be51036b8c8b15571cd9d850"
RESIDUAL_MANIFEST = "9dcc3b00f5b2f62b870779073c4a7a389060e6f57ede680d6d4ed795fc8a8b0a"
STREAMING_SHA = "319064829c32bca46e9f259614d9dd607fd026eaf901b382d7ac267f3e15faec"
PATHS = [()] + [(m,) for m in range(4)] + list(itertools.product(range(4), repeat=2))
ACTIONS, INITIAL, BUDGET, KAPPA = (3504, 3504, 3600, 5328), 10368, 25184, .01 / 18336
PATH_MAC = np.asarray([INITIAL + sum(ACTIONS[m] for m in p) for p in PATHS], dtype="int64")
SPLITS = {"train": (4096, 970101, False), "select": (1024, 970202, False),
          "test": (1024, 970303, False), "ood": (1024, 970404, True)}
BATCH = 256
ALLOWED = {f"base.heads.{m}.2.{kind}" for m in range(4) for kind in ("weight", "bias")}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save(path, value):
    tmp = Path(path).with_suffix(".tmp")
    tmp.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")
    tmp.replace(path)


def array(value):
    return value.detach().cpu().numpy()


def module(path, expected, name):
    if sha(path) != expected:
        raise ValueError(name + " source SHA mismatch")
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


def frozen(root, result_sha, manifest_sha):
    if sha(root / "result.json") != result_sha or sha(root / "artifact-manifest.json") != manifest_sha:
        raise ValueError("frozen input result/manifest mismatch")
    report = json.loads((root / "result.json").read_text())
    if not report["complete"]:
        raise ValueError("frozen input incomplete")
    members = {r["path"]: r for r in json.loads((root / "artifact-manifest.json").read_text())["files"]}
    if members["result.json"]["sha256"] != result_sha:
        raise ValueError("result binding mismatch")
    return report, members


def checkpoint(root, name, members, device):
    p = root / name
    if sha(p) != members[name]["sha256"] or p.stat().st_size != members[name]["bytes"]:
        raise ValueError("checkpoint binding mismatch")
    return torch.load(p, map_location=device, weights_only=True)


def non_affine_hash(model):
    value = hashlib.sha256()
    for name, tensor in sorted(model.state_dict().items()):
        if name not in ALLOWED:
            value.update(name.encode())
            value.update(np.ascontiguousarray(array(tensor)).tobytes())
    return value.hexdigest()


def transformed_targets(targets):
    y = [array(v).astype("float64") for v in targets]
    audio = np.arctanh(np.clip(y[1], -1 + 1e-4, 1 - 1e-4))
    out = [np.log(.9 * y[0] + .1 / 8), audio]
    for target in y[2:]:
        clipped = np.clip(target, 1e-4, 1 - 1e-4)
        out.append(np.log(clipped) - np.log1p(-clipped))
    return out


def dictionary(device):
    factors = np.array(list(itertools.product(range(4), repeat=3)))
    a, b, c = factors.T
    amp, phase = .4 + .15 * c, b / 4
    tokens = np.stack([a, b, c, (a + b + c) % 8], 1)
    text = np.eye(8, dtype="float32")[tokens].reshape(64, 32)
    t = np.arange(32) / 32
    audio = amp[:, None] * np.sin(2 * np.pi * ((a[:, None] + 1) * t + phase[:, None]))
    y, x = np.mgrid[-1:1:6j, -1:1:6j]
    cx, cy = (a - 1.5) / 2, (b - 1.5) / 2
    image = amp[:, None, None] * np.exp(-((x - cx[:, None, None]) ** 2 + (y - cy[:, None, None]) ** 2) / .25)
    video = np.stack([amp[:, None, None] * np.exp(-((x - cx[:, None, None] - .15 * k * (c[:, None, None] - 1.5)) ** 2 + (y - cy[:, None, None]) ** 2) / .25) for k in range(3)], 1)
    values = [text, audio, image.reshape(64, -1), video.reshape(64, -1)]
    return torch.tensor(tokens, device=device), [torch.tensor(v, dtype=torch.float32, device=device) for v in values]


def decode(predictions, tokens, templates):
    lp = predictions[0].reshape(-1, 4, 8).log_softmax(-1)
    scores = -torch.stack([lp[:, j, tokens[:, j]] for j in range(4)]).mean(0)
    ids = [scores.argmin(1)]
    for m in range(1, 4):
        distance = (predictions[m][:, None] - templates[m][None]).square().mean(-1)
        ids.append(distance.argmin(1))
    return torch.stack(ids, 1).cpu().numpy().astype("uint8")


def node_z(states):
    if any(not torch.equal(states[()][0][m], states[()][0][0]) for m in range(4)):
        raise AssertionError("root latent branches differ")
    nodes = []
    for path in PATHS:
        state = states[path]
        if path:
            if any(not torch.equal(state[0][m], states[path[:-1]][0][m]) for m in range(4) if m != path[-1]):
                raise AssertionError("inactive branch changed; node encoding invalid")
            nodes.append(state[0][path[-1]])
        else:
            nodes.append(state[0][0])
    return array(torch.stack(nodes, 1))


def metrics(evidence, prefix, path_id):
    uid, loss = evidence[prefix + "__utility"][:, path_id], evidence[prefix + "__losses"][:, path_id]
    return {"path_id": int(path_id), "path": list(PATHS[path_id]),
            "utility": float(uid.astype("float64").mean()), "net": float(uid.astype("float64").mean() - KAPPA * PATH_MAC[path_id]),
            "dense_macs": int(PATH_MAC[path_id]), "losses": loss.astype("float64").mean(0).tolist(),
            "modality_factor_accuracy": evidence[prefix + "__modality_correct"][:, path_id].mean(0).tolist(),
            "all4correct": float(evidence[prefix + "__all4correct"][:, path_id].mean()),
            "all4agree": float(evidence[prefix + "__all4agree"][:, path_id].mean())}


def main(args):
    output = Path(args.output).resolve()
    roots = [Path(args.base_results).resolve(), Path(args.residual_results).resolve()]
    if any(output == p or output.is_relative_to(p) or p.is_relative_to(output) for p in roots):
        raise ValueError("output overlaps frozen inputs")
    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        raise ValueError("output must be empty or absent")
    output.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    result = {"protocol": "decoder-affine-repair-cpu-v1", "complete": False, "runs": [], "data_artifacts": {},
              "source_sha256": sha(__file__), "streaming_source_sha256": sha(args.streaming_source),
              "protocol_sha256": sha(args.protocol), "config": vars(args), "splits": SPLITS,
              "paths": PATHS, "path_macs": PATH_MAC.tolist(), "kappa": KAPPA, "budget": BUDGET,
              "ridge_lambda": .001, "batch_requests": BATCH, "allowed_changed_parameter_count": 5200,
              "training_path_rows_per_head": 4096 * 21, "test_evaluated": False,
              "old_sealed_data_opened": False, "critic_reused": False,
              "derived_from": {"cuda_source_sha256": "23653231750478ca61d8b911d7886b41cc480082d0cf38ffef0bbf203910c08b",
                               "cuda_protocol_sha256": "b32af0d66d418632f1220d7aebee71892a6303519db806a671d14950217adac8",
                               "scope": "Separate prospective CPU execution; no CUDA result or bitwise device replay claim."}}
    try:
        if not 0 < args.max_seconds <= 480:
            raise ValueError("source bound must be positive and <=480 seconds")
        base = module(args.base_source, BASE_SHA, "frozen_decoder_base")
        residual = module(args.residual_source, RESIDUAL_SHA, "frozen_decoder_residual")
        streaming = module(args.streaming_source, STREAMING_SHA, "frozen_streaming_ridge")
        if torch.__version__ != "2.14.1+cpu":
            raise RuntimeError("CPU contract requires torch 2.14.1+cpu")
        device = torch.device("cpu")
        torch.set_num_threads(1)
        torch.set_grad_enabled(False)
        torch.use_deterministic_algorithms(True)
        result.update(torch=torch.__version__, numpy=np.__version__, device="cpu",
                      device_name="CPU", cuda_available=torch.cuda.is_available(),
                      cuda_execution=False, cpu_threads=torch.get_num_threads())
        _, base_members = frozen(roots[0], BASE_RESULT, BASE_MANIFEST)
        prior, residual_members = frozen(roots[1], RESIDUAL_RESULT, RESIDUAL_MANIFEST)
        old_records = {(r["seed"], r["mode"], r["arm"]): r for r in prior["runs"]}
        result["bindings"] = {"base_source": BASE_SHA, "residual_source": RESIDUAL_SHA,
                              "base_result": BASE_RESULT, "base_manifest": BASE_MANIFEST,
                              "residual_result": RESIDUAL_RESULT, "residual_manifest": RESIDUAL_MANIFEST}
        result["scope"] = {"fit": "One closed-form residual ridge block, conditional on frozen24-dimensional decoder features.",
                           "semantic": "Synthetic64-template argmin; all4 agreement may be jointly wrong.",
                           "selection": "Both heads independently select strongest fixed path by synthetic net utility.",
                           "cost": "Actual Linear forward MAC plus separately counted CPU contractions; no throughput claim."}
        tokens, templates = dictionary(device)
        template_file = output / "semantic_templates.npz"
        np.savez_compressed(template_file, tokens=array(tokens), **{f"template_{m}": array(v) for m, v in enumerate(templates)})
        result["semantic_templates"] = {"file": template_file.name, "bytes": template_file.stat().st_size, "sha256": sha(template_file)}

        def guard():
            if time.perf_counter() - started > args.max_seconds:
                raise TimeoutError("cooperative source bound reached")

        def phase(fn, meter):
            guard()
            before = meter.snap()
            base.sync(device)
            tick = time.perf_counter()
            value = fn()
            base.sync(device)
            elapsed = time.perf_counter() - tick
            guard()
            return value, {"seconds": elapsed, **base.difference(before, meter.snap())}

        def dataset(name):
            values = base.dataset(*SPLITS[name], device)
            xs, ys = values
            factors = ys[0].reshape(-1, 4, 8).argmax(-1)[:, :3]
            ids = factors[:, 0] * 16 + factors[:, 1] * 4 + factors[:, 2]
            if not all(torch.equal(y, templates[m][ids]) for m, y in enumerate(ys)):
                raise AssertionError("clean target/template dictionary mismatch")
            arrays = {"target_factor": array(ids).astype("uint8")}
            arrays.update({f"input_{m}": array(v) for m, v in enumerate(xs)})
            arrays.update({f"target_{m}": array(v) for m, v in enumerate(ys)})
            p = output / f"data_{name}.npz"
            np.savez_compressed(p, **arrays)
            result["data_artifacts"][name] = {"file": p.name, "bytes": p.stat().st_size, "sha256": sha(p),
                                             "requests": len(xs[0]), "seed": SPLITS[name][1]}
            return values, arrays["target_factor"]

        train, train_ids = dataset("train")
        selection, select_ids = dataset("select")
        tick = time.perf_counter()
        targets = transformed_targets(train[1])
        result["transformed_target_seconds"] = time.perf_counter() - tick
        result["transformed_target_hashes"] = [hashlib.sha256(np.ascontiguousarray(t).tobytes()).hexdigest() for t in targets]
        fitted = []
        for seed in (11, 23, 37):
            for mode in ("hepta", "ordinary"):
                for arm in ("latest", "initial_only"):
                    guard()
                    old_record = old_records[(seed, mode, arm)]
                    base_name, adapter_name = f"checkpoint_{seed}_{mode}.pt", f"residual_{seed}_{mode}_{arm}.pt"
                    cp = checkpoint(roots[0], base_name, base_members, device)
                    if cp["width"] != 12 or cp["mode"] != mode:
                        raise AssertionError("base checkpoint identity")
                    generator = base.Generator(12, mode).to(device)
                    generator.load_state_dict(cp["generator"])
                    original = residual.ResidualGenerator(generator, arm).to(device)
                    adapter = checkpoint(roots[1], adapter_name, residual_members, device)
                    if (adapter["seed"], adapter["mode"], adapter["arm"], adapter["selected_step"]) != (seed, mode, arm, old_record["selected_step"]):
                        raise AssertionError("adapter identity")
                    original.drive.load_state_dict(adapter["drive"])
                    original.delta.load_state_dict(adapter["delta"])
                    residual.freeze(original)
                    if residual.state_hash(original) != old_record["frozen_generator_sha256"]:
                        raise AssertionError("frozen generator hash")
                    repaired = copy.deepcopy(original)
                    residual.freeze(repaired)
                    frozen_hash = non_affine_hash(original)
                    if non_affine_hash(repaired) != frozen_hash:
                        raise AssertionError("copied non-affine tensor mismatch")
                    meter = base.Meter(original, repaired)
                    record = {"seed": seed, "mode": mode, "arm": arm,
                              "original_generator_sha256": residual.state_hash(original),
                              "frozen_non_affine_sha256": frozen_hash,
                              "input_checkpoints": {"base": base_members[base_name], "adapter": residual_members[adapter_name]},
                              "registered_parameters_per_model": sum(p.numel() for p in original.parameters()),
                              "old_fixed_path": old_record["fixed_path"], "old_fixed_path_id": PATHS.index(tuple(old_record["fixed_path"])),
                              "training_batches": [], "fits": [], "evaluation": {}}
                    result["runs"].append(record)
                    moments = [streaming.Moments(d) for d in base.DIMS]
                    for begin in range(0, len(train[0][0]), BATCH):
                        finish = min(begin + BATCH, len(train[0][0]))
                        xs = [v[begin:finish] for v in train[0]]
                        states, tree_phase = phase(lambda: residual.tree(original, xs), meter)
                        n = finish - begin
                        if tree_phase["forward_dense_macs"] != n * 90048 or tree_phase["linear_calls"] != 198 or tree_phase["training_dense_macs"] != 0:
                            raise AssertionError("training tree hook accounting")

                        def features():
                            return [array(original.base.heads[m][0](torch.cat([states[p][0][m] for p in PATHS], 0)).tanh()).reshape(21, n, 24) for m in range(4)]

                        values, feature_phase = phase(features, meter)
                        if feature_phase["forward_dense_macs"] != n * 24192 or feature_phase["linear_calls"] != 4 or feature_phase["training_dense_macs"] != 0:
                            raise AssertionError("training feature hook accounting")
                        tick = time.perf_counter()
                        for m in range(4):
                            moments[m].add(values[m], targets[m][begin:finish])
                        record["training_batches"].append({"begin": begin, "end": finish, "tree": tree_phase,
                                                            "features": feature_phase, "cpu_moments_seconds": time.perf_counter() - tick})
                        del states, values
                    arrays = {}
                    for m in range(4):
                        before = original.base.heads[m][2]
                        tick = time.perf_counter()
                        weight, bias, stats, values = moments[m].solve(array(before.weight), array(before.bias), guard)
                        stats["cpu_solve_seconds"] = time.perf_counter() - tick
                        stats["head"] = m
                        record["fits"].append(stats)
                        values["first_weight"] = array(original.base.heads[m][0].weight)
                        values["first_bias"] = array(original.base.heads[m][0].bias)
                        arrays.update({f"head_{m}__{key}": value for key, value in values.items()})
                        repaired.base.heads[m][2].weight.copy_(torch.as_tensor(weight, device=device))
                        repaired.base.heads[m][2].bias.copy_(torch.as_tensor(bias, device=device))
                    if sum(v.numel() for k, v in repaired.named_parameters() if k in ALLOWED) != 5200:
                        raise AssertionError("allowed affine parameter count")
                    changes = {k: int((v != original.state_dict()[k]).sum()) for k, v in repaired.state_dict().items() if not torch.equal(v, original.state_dict()[k])}
                    if not set(changes).issubset(ALLOWED) or non_affine_hash(repaired) != frozen_hash:
                        raise AssertionError("repair changed frozen tensors")
                    record["changed_tensors"], record["changed_parameter_entries"] = changes, sum(changes.values())
                    record["repaired_generator_sha256"] = residual.state_hash(repaired)
                    record["cpu_dense_contractions"] = sum(v["total_cpu_dense_contractions"] for v in record["fits"])
                    p = output / f"repair_{seed}_{mode}_{arm}.npz"
                    np.savez_compressed(p, **arrays)
                    record["repair_evidence"] = {"file": p.name, "bytes": p.stat().st_size, "sha256": sha(p)}
                    fitted.append((original, repaired, meter, record))
                    save(output / "result.json", result)
                    del moments, arrays

        def assess(original, repaired, meter, record, split, data, target_ids):
            xs, ys = data
            n = len(xs[0])
            evidence = {"target_factor": target_ids, "path_macs": PATH_MAC.copy()}
            report = {"executions": {}, "semantic_seconds": {}, "path_means": {}, "comparisons": {}}
            for label, model in (("original", original), ("repaired", repaired)):
                states, timing = phase(lambda: residual.tree(model, xs), meter)
                if timing["forward_dense_macs"] != n * 90048 or timing["linear_calls"] != 198 or timing["training_dense_macs"] != 0:
                    raise AssertionError("paired evaluation hook accounting")
                report["executions"][label] = timing
                evidence[label + "__node_z"] = node_z(states)
                base.sync(device)
                tick = time.perf_counter()
                evidence[label + "__utility"] = array(torch.stack([base.utility(states[p][2], ys) for p in PATHS], 1))
                evidence[label + "__losses"] = array(torch.stack([base.losses(states[p][2], ys) for p in PATHS], 1))
                factor_ids = np.stack([decode(states[p][2], tokens, templates) for p in PATHS], 1)
                evidence[label + "__factor_ids"] = factor_ids
                correct = factor_ids == target_ids[:, None, None]
                evidence[label + "__modality_correct"] = correct
                evidence[label + "__all4correct"] = correct.all(2)
                evidence[label + "__all4agree"] = (factor_ids == factor_ids[:, :, :1]).all(2)
                base.sync(device)
                report["semantic_seconds"][label] = time.perf_counter() - tick
                report["path_means"][label] = {
                    "utility": evidence[label + "__utility"].astype("float64").mean(0).tolist(),
                    "net": (evidence[label + "__utility"].astype("float64").mean(0) - KAPPA * PATH_MAC).tolist(),
                    "losses": evidence[label + "__losses"].astype("float64").mean(0).tolist(),
                    "modality_factor_accuracy": correct.mean(0).tolist(),
                    "all4correct": correct.all(2).mean(0).tolist(),
                    "all4agree": evidence[label + "__all4agree"].mean(0).tolist()}
                del states
            nodes_equal = np.array_equal(evidence["original__node_z"], evidence["repaired__node_z"])
            node_error = float(np.max(np.abs(evidence["original__node_z"].astype("float64") - evidence["repaired__node_z"].astype("float64"))))
            report["latent_nodes"] = {"equal": nodes_equal, "maximum_absolute_difference": node_error,
                "original_sha256": hashlib.sha256(evidence["original__node_z"].tobytes()).hexdigest(),
                "repaired_sha256": hashlib.sha256(evidence["repaired__node_z"].tobytes()).hexdigest()}
            if split == "select":
                record["selected_fixed"] = {label: int(np.argmax(report["path_means"][label]["net"])) for label in ("original", "repaired")}
                record["selection_scores"] = {label: report["path_means"][label]["net"] for label in ("original", "repaired")}
            if "selected_fixed" not in record:
                raise AssertionError("heldout assessment before fixed selection")
            paths = {"stop": (0, 0), "same_old_fixed": (record["old_fixed_path_id"], record["old_fixed_path_id"]),
                     "independently_selected_fixed": (record["selected_fixed"]["original"], record["selected_fixed"]["repaired"])}

            for name, (old_id, new_id) in paths.items():
                old_u = evidence["original__utility"][:, old_id].astype("float64")
                new_u = evidence["repaired__utility"][:, new_id].astype("float64")
                utility_gap = new_u - old_u
                net_gap = utility_gap - KAPPA * (PATH_MAC[new_id] - PATH_MAC[old_id])
                correct_gap = evidence["repaired__all4correct"][:, new_id].astype("int8") - evidence["original__all4correct"][:, old_id].astype("int8")
                agree_gap = evidence["repaired__all4agree"][:, new_id].astype("int8") - evidence["original__all4agree"][:, old_id].astype("int8")
                evidence[name + "__original_path_id"] = np.asarray(old_id, dtype="int64")
                evidence[name + "__repaired_path_id"] = np.asarray(new_id, dtype="int64")
                evidence[name + "__utility_difference"] = utility_gap
                evidence[name + "__net_difference"] = net_gap
                evidence[name + "__all4correct_difference"] = correct_gap
                evidence[name + "__all4agree_difference"] = agree_gap
                report["comparisons"][name] = {"original": metrics(evidence, "original", old_id),
                    "repaired": metrics(evidence, "repaired", new_id), "mean_utility_difference": float(utility_gap.mean()),
                    "mean_net_difference": float(net_gap.mean()), "all4correct_difference": float(correct_gap.mean()),
                    "all4agree_difference": float(agree_gap.mean()), "positive_utility_requests": int((utility_gap > 0).sum())}
            report["semantic_work_scope"] = {"continuous_template_coordinate_comparisons": 2 * n * 21 * 64 * sum(base.DIMS[1:]),
                "text_template_token_score_entries": 2 * n * 21 * 64 * 4,
                "statement": "These pointwise semantic evaluation operations are outside Linear MAC; their elapsed work is recorded."}
            p = output / f"evidence_{record['seed']}_{record['mode']}_{record['arm']}_{split}.npz"
            np.savez_compressed(p, **evidence)
            report.update(evidence_file=p.name, evidence_bytes=p.stat().st_size, evidence_sha256=sha(p))
            record["evaluation"][split] = report
            save(output / "result.json", result)
            if not nodes_equal:
                raise AssertionError("head repair changed latent transitions; both node arrays retained")
            guard()

        for original, repaired, meter, record in fitted:
            assess(original, repaired, meter, record, "select", selection, select_ids)
        result["selection_frozen_before_heldout_generation"] = True
        save(output / "result.json", result)
        for split in ("test", "ood"):
            values, ids = dataset(split)
            for original, repaired, meter, record in fitted:
                assess(original, repaired, meter, record, split, values, ids)
            del values, ids
        result["test_evaluated"] = True
        for original, repaired, meter, record in fitted:
            if residual.state_hash(original) != record["original_generator_sha256"] or residual.state_hash(repaired) != record["repaired_generator_sha256"]:
                raise AssertionError("model changed during evaluation")
            if non_affine_hash(original) != record["frozen_non_affine_sha256"] or non_affine_hash(repaired) != record["frozen_non_affine_sha256"]:
                raise AssertionError("non-affine tensors changed")
            record["meter_final"] = meter.snap()
            expected_mac = 4096 * (90048 + 24192) + 3 * 2 * 1024 * 90048
            expected_calls = 16 * (198 + 4) + 3 * 2 * 198
            if record["meter_final"] != {"forward_dense_macs": expected_mac, "training_dense_macs": 0, "linear_calls": expected_calls}:
                raise AssertionError("full-run forward/call/gradient accounting")
        result["complete"] = True
        result["outcome"] = "completed_all_predeclared_splits_without_test_selection"
    except Exception as exc:
        result["failure"] = type(exc).__name__ + ": " + str(exc)
        result["failure_traceback"] = traceback.format_exc()
    result["elapsed_seconds"] = time.perf_counter() - started
    save(output / "result.json", result)
    files = [{"path": p.name, "bytes": p.stat().st_size, "sha256": sha(p)}
             for p in sorted(output.iterdir()) if p.is_file() and p.name != "artifact-manifest.json"]
    save(output / "artifact-manifest.json", {"schema": "hepta-artifact-manifest-v1", "request_id": args.request_id, "files": files})
    print(json.dumps({k: result.get(k) for k in ("complete", "test_evaluated", "outcome", "elapsed_seconds", "failure")}))
    return 0 if result["complete"] else 4


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("base-source", "residual-source", "streaming-source", "base-results", "residual-results",
                 "protocol", "output", "request-id"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--max-seconds", type=float, default=480)
    raise SystemExit(main(parser.parse_args()))
