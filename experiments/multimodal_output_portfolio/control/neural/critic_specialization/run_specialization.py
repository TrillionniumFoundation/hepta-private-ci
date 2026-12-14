#!/usr/bin/env python3
"""Algebraic specialization of frozen critics; no training or v2 data access."""
import argparse
import hashlib
import importlib.util
import itertools
import json
import os
import time
import traceback
from pathlib import Path
os.environ["CUBLAS_WORKSPACE_CONFIG"] = ":4096:8"
import numpy as np
import torch
from torch import nn

BASE_SHA = "9ba7ff07db3a3666290b8911b6668cfae8aa93f387ed11ffc2ae860af7ec7804"
RESIDUAL_SHA = "ad5069bf236ee16b103a0def0dea2654886e0de7d7d24cfa521fc1cc6d67603e"
BASE_RESULT = "4b2f011a81c2ce97ea4d1166ef5abd73a5bca0abe3f6ecde8d2358051c5f2138"
RESIDUAL_RESULT = "fe8c5da8b87159b3039b8548dbce55947c6d9113be51036b8c8b15571cd9d850"
BASE_MANIFEST = "520ddcf4982d881eb9daa7b4fe6543830904ceb999d02b050e004acf12536c1d"
RESIDUAL_MANIFEST = "9dcc3b00f5b2f62b870779073c4a7a389060e6f57ede680d6d4ed795fc8a8b0a"
INITIAL, BUDGET, ACTIONS, OLD_QUERY = 10368, 25184, (3504, 3504, 3600, 5328), 2080
KAPPA = .01 / 18336
PATHS = [()] + [(m,) for m in range(4)] + list(itertools.product(range(4), repeat=2))


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save(path, data):
    temporary = Path(path).with_suffix(".tmp")
    temporary.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")
    temporary.replace(path)


def load_source(path, expected, name):
    if sha(path) != expected:
        raise ValueError("frozen source binding mismatch")
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def frozen_input(folder, result_hash, manifest_hash):
    if sha(folder / "result.json") != result_hash or sha(folder / "artifact-manifest.json") != manifest_hash:
        raise ValueError("frozen report binding mismatch")
    result = json.loads((folder / "result.json").read_text())
    files = {v["path"]: v for v in json.loads((folder / "artifact-manifest.json").read_text())["files"]}
    if not result["complete"] or files["result.json"]["sha256"] != result_hash:
        raise ValueError("frozen report incomplete or outside manifest")
    return result, files


def load_weights(folder, name, files, device):
    path = folder / name
    if sha(path) != files[name]["sha256"] or path.stat().st_size != files[name]["bytes"]:
        raise ValueError("frozen checkpoint binding mismatch")
    return torch.load(path, map_location=device, weights_only=True)


def tail_constants(first, device):
    left = torch.tensor([float(BUDGET - INITIAL if first < 0 else BUDGET - INITIAL - OLD_QUERY - ACTIONS[first])], device=device)
    extra = torch.stack([left / BUDGET, torch.full_like(left, 1. if first < 0 else .5), torch.full_like(left, .01)], 1)[0]
    counts = torch.zeros(4, device=device)
    if first >= 0:
        counts[first] = .5
    return torch.cat([counts, extra])


def compact(full, first):
    if first < 0:
        return torch.cat([full[:, :12], full[:, 48:96], full[:, 240:248]], 1)
    other = 0 if first != 0 else 1
    return torch.cat([full[:, 12 * first:12 * (first + 1)], full[:, 48 + 48 * first:96 + 48 * first],
                      full[:, 12 * other:12 * (other + 1)], full[:, 48 + 48 * other:96 + 48 * other],
                      full[:, 240:248]], 1)


def expand(features, first, tail):
    full = torch.zeros((len(features), 255), device=features.device, dtype=features.dtype)
    for m in range(4):
        if first < 0 or m == first:
            z, state = features[:, :12], features[:, 12:60]
        else:
            z, state = features[:, 60:72], features[:, 72:120]
        full[:, 12 * m:12 * (m + 1)] = z
        full[:, 48 + 48 * m:96 + 48 * m] = state
    full[:, 240:248] = features[:, 60:68] if first < 0 else features[:, 120:128]
    full[:, 248:] = tail
    return full


def specialize(old, first, device):
    width = 68 if first < 0 else 128
    weight = old[0].weight.double()
    merged = torch.zeros((8, width), dtype=torch.float64, device=device)
    if first < 0:
        merged[:, :12] = torch.stack([weight[:, 12 * m:12 * (m + 1)] for m in range(4)]).sum(0)
        merged[:, 12:60] = torch.stack([weight[:, 48 + 48 * m:96 + 48 * m] for m in range(4)]).sum(0)
        merged[:, 60:68] = weight[:, 240:248]
    else:
        merged[:, :12] = weight[:, 12 * first:12 * (first + 1)]
        merged[:, 12:60] = weight[:, 48 + 48 * first:96 + 48 * first]
        merged[:, 60:72] = torch.stack([weight[:, 12 * m:12 * (m + 1)] for m in range(4) if m != first]).sum(0)
        merged[:, 72:120] = torch.stack([weight[:, 48 + 48 * m:96 + 48 * m] for m in range(4) if m != first]).sum(0)
        merged[:, 120:128] = weight[:, 240:248]
    tail = tail_constants(first, device)
    bias = old[0].bias.double() + weight[:, 248:] @ tail.double()
    net = nn.Sequential(nn.Linear(width, 8), nn.Tanh(), nn.Linear(8, 5)).to(device)
    net[0].weight.copy_(merged.float())
    net[0].bias.copy_(bias.float())
    net[2].load_state_dict(old[2].state_dict())
    for p in net.parameters():
        p.requires_grad_(False)
    return net.eval(), tail


def execute(model, xs, kind, old_root, old_terminal, specialized, tails, residual, fixed):
    """True targets are absent from this executor."""
    state = model.initial(xs)
    n, device = len(xs[0]), xs[0].device
    actual = torch.full((n,), INITIAL, device=device, dtype=torch.int64)
    virtual, query, virtual_query = actual.clone(), torch.zeros_like(actual), torch.zeros_like(actual)
    active = torch.ones(n, device=device, dtype=torch.bool)
    traces = torch.full((n, 2), -1, device=device, dtype=torch.int64)
    evidence = {}
    for depth in range(2):
        action = torch.full((n,), -1, device=device, dtype=torch.int64)
        if kind == "fixed":
            if depth < len(fixed):
                action[active] = fixed[depth]
        else:
            ids = torch.where(active)[0]
            scores_log = np.zeros((n, 5), dtype="float32")
            feature_log = np.zeros((n, 68 if depth == 0 else 128), dtype="float32")
            queried = np.zeros(n, dtype="bool")
            if len(ids):
                full = residual.features(residual.take(state, ids), (BUDGET - virtual[ids]).float(), 2 - depth)
                if depth == 0:
                    unique = compact(full, -1)
                    if not torch.equal(expand(unique, -1, tails["root"]), full):
                        raise AssertionError("root feature subspace reconstruction mismatch")
                    scores = (old_root(full) if kind == "legacy" else specialized["root"](unique))
                    feature_log[ids.cpu().numpy()] = unique.cpu().numpy()
                else:
                    scores = old_terminal(full) if kind == "legacy" else torch.zeros((len(ids), 5), device=device)
                    firsts = traces[ids, 0]
                    for m in range(4):
                        rows = torch.where(firsts == m)[0]
                        if len(rows):
                            unique = compact(full[rows], m)
                            if not torch.equal(expand(unique, m, tails[str(m)]), full[rows]):
                                raise AssertionError("terminal feature subspace reconstruction mismatch")
                            if kind == "specialized":
                                scores[rows] = specialized[str(m)](unique)
                            feature_log[ids[rows].cpu().numpy()] = unique.cpu().numpy()
                if not bool(torch.isfinite(scores).all()):
                    raise ArithmeticError("nonfinite policy scores")
                fee = OLD_QUERY if kind == "legacy" else (584 if depth == 0 else 1064)
                actual[ids] += fee
                query[ids] += fee
                virtual[ids] += OLD_QUERY
                virtual_query[ids] += OLD_QUERY
                masked = scores.clone()
                for m, cost in enumerate(ACTIONS):
                    masked[:, m + 1].masked_fill_(virtual[ids] + cost > BUDGET, -float("inf"))
                action[ids] = masked.argmax(1) - 1
                scores_log[ids.cpu().numpy()] = scores.cpu().numpy()
                queried[ids.cpu().numpy()] = True
            evidence["scores_" + str(depth)] = scores_log
            evidence["features_" + str(depth)] = feature_log
            evidence["queried_" + str(depth)] = queried
        active &= action >= 0
        for m, cost in enumerate(ACTIONS):
            ids = torch.where(active & (action == m))[0]
            if len(ids):
                if bool((actual[ids] + cost > BUDGET).any()) or bool((virtual[ids] + cost > BUDGET).any()):
                    raise AssertionError("actual or virtual hard budget exceeded")
                residual.scatter(state, model.advance(residual.take(state, ids), m)[0], ids)
                actual[ids] += cost
                virtual[ids] += cost
                traces[ids, depth] = m
    if bool((actual > virtual).any()):
        raise AssertionError("virtual ledger is not conservative")
    evidence.update(actual_mac=actual.cpu().numpy(), virtual_mac=virtual.cpu().numpy(),
                    query_mac=query.cpu().numpy(), virtual_query_mac=virtual_query.cpu().numpy(),
                    traces=traces.cpu().numpy())
    return state, evidence


def main(args):
    output, prior, residual_folder = Path(args.output).resolve(), Path(args.base_results).resolve(), Path(args.residual_results).resolve()
    for folder in (prior, residual_folder):
        if output == folder or output.is_relative_to(folder) or folder.is_relative_to(output):
            raise ValueError("output overlaps input")
    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        raise ValueError("output must be absent or empty")
    output.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    result = {"protocol": "frozen-critic-specialization-v1", "complete": False, "source_sha256": sha(__file__),
              "protocol_sha256": sha(args.protocol), "config": vars(args), "runs": [], "training_steps": 0,
              "budget": BUDGET, "kappa": KAPPA, "initial_mac": INITIAL, "action_macs": ACTIONS,
              "old_query_mac": OLD_QUERY, "specialized_query_macs": [584, 1064],
              "splits": {"iid": [512, 940101, False], "ood": [512, 940202, True]}}
    try:
        if not 0 < args.max_seconds <= 90:
            raise ValueError("work limit must be positive and <=90 seconds")
        base = load_source(args.base_source, BASE_SHA, "frozen_specialization_base")
        residual = load_source(args.residual_source, RESIDUAL_SHA, "frozen_specialization_residual")
        if not torch.cuda.is_available():
            raise RuntimeError("CUDA mandatory")
        device = torch.device("cuda")
        torch.set_num_threads(1)
        torch.set_grad_enabled(False)
        torch.use_deterministic_algorithms(True)
        torch.backends.cuda.matmul.allow_tf32 = False
        result.update(torch=torch.__version__, device="cuda", device_name=torch.cuda.get_device_name(device), cuda_available=True)
        _, base_files = frozen_input(prior, BASE_RESULT, BASE_MANIFEST)
        old_report, residual_files = frozen_input(residual_folder, RESIDUAL_RESULT, RESIDUAL_MANIFEST)
        result["bindings"] = {"base_source": BASE_SHA, "residual_source": RESIDUAL_SHA,
                              "base_result": BASE_RESULT, "residual_result": RESIDUAL_RESULT,
                              "base_manifest": BASE_MANIFEST, "residual_manifest": RESIDUAL_MANIFEST}
        data = {name: base.dataset(*spec, device) for name, spec in result["splits"].items()}

        def guard():
            if time.perf_counter() - started > args.max_seconds:
                raise TimeoutError("cooperative90-second source limit exceeded")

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

        for old_record in old_report["runs"]:
            guard()
            seed, mode, arm = [old_record[k] for k in ("seed", "mode", "arm")]
            cp = load_weights(prior, f"checkpoint_{seed}_{mode}.pt", base_files, device)
            if cp["mode"] != mode or cp["width"] != 12:
                raise ValueError("generator geometry mismatch")
            generator = base.Generator(12, mode).to(device)
            generator.load_state_dict(cp["generator"])
            model = residual.ResidualGenerator(generator, arm).to(device)
            adapter = load_weights(residual_folder, f"residual_{seed}_{mode}_{arm}.pt", residual_files, device)
            if (adapter["seed"], adapter["mode"], adapter["arm"], adapter["selected_step"]) != (seed, mode, arm, old_record["selected_step"]):
                raise ValueError("adapter identity mismatch")
            model.drive.load_state_dict(adapter["drive"])
            model.delta.load_state_dict(adapter["delta"])
            residual.freeze(model)
            if residual.state_hash(model) != old_record["frozen_generator_sha256"]:
                raise ValueError("frozen generator tensor mismatch")
            cp = load_weights(residual_folder, f"controllers_{seed}_{mode}_{arm}.pt", residual_files, device)
            root, terminal = residual.critic(device), residual.critic(device)
            root.load_state_dict(cp["root"])
            terminal.load_state_dict(cp["terminal"])
            residual.freeze(root)
            residual.freeze(terminal)
            base.sync(device)
            tick = time.perf_counter()
            specialized, tails = {}, {}
            for name, first in (("root", -1), ("0", 0), ("1", 1), ("2", 2), ("3", 3)):
                specialized[name], tails[name] = specialize(root if first < 0 else terminal, first, device)
            base.sync(device)
            transform_seconds = time.perf_counter() - tick
            meter = base.Meter(model, root, terminal, *specialized.values())
            record = {"seed": seed, "mode": mode, "arm": arm, "fixed_path": old_record["fixed_path"],
                      "frozen_generator_sha256": residual.state_hash(model),
                      "old_root_tensor_sha256": residual.state_hash(root), "old_terminal_tensor_sha256": residual.state_hash(terminal),
                      "specialized_tensor_sha256": {k: residual.state_hash(v) for k, v in specialized.items()},
                      "registered_old_parameters": sum(p.numel() for net in (root, terminal) for p in net.parameters()),
                      "registered_specialized_parameters": sum(p.numel() for net in specialized.values() for p in net.parameters()),
                      "transform": {"seconds": transform_seconds, "dtype": "float64_then_float32",
                                    "bias_dense_mac": 5 * 8 * 7, "duplicate_coefficient_additions": 5280,
                                    "scope": "Logical arithmetic of coefficient folding, separate from neural forward and not total hardware FLOPs"},
                      "tail_constants": {k: v.cpu().tolist() for k, v in tails.items()}, "evaluation": {}}
            assert record["registered_old_parameters"] == 4186 and record["registered_specialized_parameters"] == 4905
            result["runs"].append(record)
            filename = f"specialized_{seed}_{mode}_{arm}.pt"
            torch.save({"seed": seed, "mode": mode, "arm": arm, "policies": {k: v.state_dict() for k, v in specialized.items()},
                        "tail_constants": tails}, output / filename)
            record["controller_file"] = filename
            for split, (xs, targets) in data.items():
                reports, artifacts = {}, {}
                for kind in ("legacy", "specialized", "fixed"):
                    (state, evidence), timing = phase(lambda: execute(model, xs, kind, root, terminal, specialized, tails, residual, tuple(record["fixed_path"])), meter)
                    evidence["utility"] = base.utility(state[2], targets).cpu().numpy()
                    evidence["losses"] = base.losses(state[2], targets).cpu().numpy()
                    evidence["net"] = evidence["utility"].astype("float64") - KAPPA * evidence["actual_mac"]
                    if timing["forward_dense_macs"] != int(evidence["actual_mac"].sum()):
                        raise AssertionError("charged deployment MAC differs from actual hooks")
                    reports[kind] = {"utility": float(evidence["utility"].astype("float64").mean()),
                                     "net": float(evidence["net"].mean()), "mean_mac": float(evidence["actual_mac"].mean()),
                                     "mean_query_mac": float(evidence["query_mac"].mean()), "execution": timing}
                    artifacts[kind] = evidence
                def replay_old():
                    ev = artifacts["specialized"]
                    reference = {}
                    for depth in range(2):
                        ids = np.flatnonzero(ev["queried_" + str(depth)])
                        scores = np.zeros((len(xs[0]), 5), dtype="float32")
                        if len(ids):
                            unique = torch.as_tensor(ev["features_" + str(depth)][ids], device=device)
                            if depth == 0:
                                expanded = expand(unique, -1, tails["root"])
                            else:
                                expanded = torch.zeros((len(ids), 255), device=device)
                                for m in range(4):
                                    rows = np.flatnonzero(ev["traces"][ids, 0] == m)
                                    if len(rows):
                                        index = torch.as_tensor(rows, device=device)
                                        expanded[index] = expand(unique[index], m, tails[str(m)])
                            scores[ids] = (root(expanded) if depth == 0 else terminal(expanded)).cpu().numpy()
                        reference["same_state_old_scores_" + str(depth)] = scores
                    return reference
                reference, replay_timing = phase(replay_old, meter)
                query_count = sum(int(artifacts["specialized"]["queried_" + str(t)].sum()) for t in range(2))
                if replay_timing["forward_dense_macs"] != query_count * OLD_QUERY:
                    raise AssertionError("diagnostic replay accounting mismatch")
                differences = []
                for depth in range(2):
                    ev = artifacts["specialized"]
                    ids = np.flatnonzero(ev["queried_" + str(depth)])
                    before, after = reference["same_state_old_scores_" + str(depth)][ids], ev["scores_" + str(depth)][ids]
                    changed = np.flatnonzero(before.argmax(1) != after.argmax(1)) if len(ids) else np.asarray([], dtype="int64")
                    differences.append({"depth": depth, "queries": len(ids), "max_score_difference": float(np.abs(before - after).max(initial=0)),
                                        "same_state_argmax_disagreements": len(changed), "first_disagreement_requests": ids[changed[:16]].tolist()})
                old, new = artifacts["legacy"], artifacts["specialized"]
                equal = np.all(old["traces"] == new["traces"], 1)
                quality_delta = new["utility"].astype("float64") - old["utility"]
                action_delta = (new["actual_mac"] - new["query_mac"]) - (old["actual_mac"] - old["query_mac"])
                query_saved = old["query_mac"] - new["query_mac"]
                difference = new["net"] - old["net"]
                reconstructed = quality_delta - KAPPA * action_delta + KAPPA * query_saved
                if np.max(np.abs(difference - reconstructed)) > 2e-12:
                    raise AssertionError("net improvement decomposition mismatch")
                if equal.any() and np.max(np.abs(quality_delta[equal])) > 3e-6:
                    raise AssertionError("matching traces produced inconsistent generator utility")
                comparison = {"matching_trace_requests": int(equal.sum()), "total_requests": len(equal),
                              "mean_net_specialized_minus_legacy": float(difference.mean()),
                              "mean_quality_difference": float(quality_delta.mean()),
                              "mean_action_mac_difference": float(action_delta.mean()),
                              "mean_query_mac_saved": float(query_saved.mean()),
                              "same_trace_utility_max_difference": float(np.abs(quality_delta[equal]).max(initial=0)),
                              "specialized_minus_frozen_fixed": reports["specialized"]["net"] - reports["fixed"]["net"]}
                arrays = dict(reference, matching_trace=equal, quality_difference=quality_delta,
                              action_mac_difference=action_delta, query_mac_saved=query_saved, net_difference=difference)
                for key in artifacts["legacy"]:
                    arrays["paired__" + key] = np.stack([artifacts["legacy"][key], artifacts["specialized"][key]], axis=1)
                arrays.update({"fixed__" + k: v for k, v in artifacts["fixed"].items()})
                filename = f"evidence_{seed}_{mode}_{arm}_{split}.npz"
                np.savez_compressed(output / filename, **arrays)
                record["evaluation"][split] = {"policies": reports, "comparison": comparison, "same_state_scores": differences,
                    "diagnostic_old_critic_replay": replay_timing, "policy_axis": ["legacy", "specialized"],
                    "evidence_file": filename, "evidence_sha256": sha(output / filename),
                    "evidence_bytes": (output / filename).stat().st_size}
                save(output / "result.json", result)
            if residual.state_hash(model) != record["frozen_generator_sha256"] or residual.state_hash(root) != record["old_root_tensor_sha256"] or residual.state_hash(terminal) != record["old_terminal_tensor_sha256"]:
                raise AssertionError("frozen source model changed")
            if any(residual.state_hash(v) != record["specialized_tensor_sha256"][k] for k, v in specialized.items()):
                raise AssertionError("specialized controller changed")
            record["meter_final"] = meter.snap()
        result["complete"] = True
        result["outcome"] = "completed_all_paired_evaluations"
    except Exception as exc:
        result["failure"] = type(exc).__name__ + ": " + str(exc)
        result["failure_traceback"] = traceback.format_exc()
    result["elapsed_seconds"] = time.perf_counter() - started
    save(output / "result.json", result)
    save(output / "artifact-manifest.json", {"schema": "hepta-artifact-manifest-v1", "request_id": args.request_id,
        "files": [{"path": p.name, "bytes": p.stat().st_size, "sha256": sha(p)} for p in sorted(output.iterdir())
                  if p.is_file() and p.name != "artifact-manifest.json"]})
    print(json.dumps({k: result.get(k) for k in ("complete", "outcome", "elapsed_seconds", "failure")}))
    return 0 if result["complete"] else 4


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("base-source", "residual-source", "base-results", "residual-results", "protocol", "output", "request-id"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--max-seconds", type=float, default=90)
    raise SystemExit(main(parser.parse_args()))
