"""GPU/CPU forward qualification of CPU-authored weights; no training."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import time

import numpy as np

from compile_weights import HERE, PRESETS, SCHEMA, canonical, digest
from rules import INPUT_NAMES, RULE_NAMES, make_rules, scalar_reference, validate_inputs

PROTOCOL = {
    "schema": "hepta.hcsn.direct-programmed-evaluation.v1",
    "fixture_seed": 270127, "batch": 16, "sequence_length": 16,
    "rule_atol": 1e-4, "semantic_atol": 1e-4, "stream_atol": 2e-4,
    "state_atol": 2e-6, "minimum_dynamic_effect": 1e-6,
    "fixture_type": "independent numeric domain checks, no fitting",
    "general_language_or_rsi_evaluation": False,
}


def fixture(batch=16, steps=16):
    rng = np.random.default_rng(PROTOCOL["fixture_seed"])
    meta = make_rules()[2]
    lower = np.array([row["minimum"] for row in meta["inputs"]])
    upper = np.array([row["maximum"] for row in meta["inputs"]])
    values = rng.uniform(lower, upper, (batch, steps, len(INPUT_NAMES)))
    values[..., 15] = rng.integers(0, 9, (batch, steps))
    values[..., 16] = np.floor(rng.uniform(size=(batch, steps)) * (values[..., 15] + 1))
    values[..., 24:] = 0
    for i, row in enumerate(values.reshape(-1, 32)):
        if i % 9:
            row[24 + i % 8] = 1
    values[0, 0] = 0
    values = values.astype(np.float32)
    validate_inputs(values)
    return values


def checked_json(path):
    manifest = json.loads(Path(path).read_text())
    identity = manifest.pop("identity")
    if hashlib.sha256(canonical(manifest)).hexdigest() != identity:
        raise ValueError("Manifest content identity mismatch")
    manifest["identity"] = identity
    return manifest


def read_manifest(directory):
    root = Path(directory).resolve()
    manifest = checked_json(root / "manifest.json")
    if manifest["schema"] != SCHEMA or manifest["construction_kind"] != "explicit_analytic_cpu_program":
        raise ValueError("Only direct-programmed artifacts may be loaded")
    if manifest["preset"] not in PRESETS:
        raise ValueError("Unknown construction preset")
    if ((manifest["config"]["layers"], manifest["config"]["width"]) != PRESETS[manifest["preset"]]
            or manifest["config"]["input_dim"] != len(INPUT_NAMES)
            or manifest["config"]["heads"] != {"rules": {"kind": "mse", "dim": len(RULE_NAMES)}}
            or manifest["rule_contract"] != make_rules()[2]):
        raise ValueError("Unexpected model configuration or semantic contract")
    for relative, sha in manifest["source_hashes"].items():
        if digest(HERE.parent / relative) != sha:
            raise ValueError("Construction source differs: " + relative)
    return root, manifest


def read_tensor(root, item):
    path = root / item["path"]
    if path.is_symlink() or path.resolve().parent != root:
        raise ValueError("Unsafe tensor path")
    with path.open("rb") as stream:
        actual = hashlib.sha256()
        for chunk in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            actual.update(chunk)
        if actual.hexdigest() != item["sha256"]:
            raise ValueError("Tensor payload identity mismatch")
        stream.seek(0)
        value = np.load(stream, allow_pickle=False)
    if value.dtype != np.dtype("<f4") or list(value.shape) != item["shape"] or not np.isfinite(value).all():
        raise ValueError("Invalid tensor dtype, shape or values")
    return value


def evaluate(directory, output, device="cuda", patch_directory=None):
    import torch
    from config import HCSNConfig
    from model import HCSNStem

    output = Path(output)
    if output.exists():
        raise FileExistsError(output)
    started = time.monotonic()
    root, manifest = read_manifest(directory)
    if device == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("Requested evaluation GPU is unavailable")
    torch.set_grad_enabled(False)
    torch.set_num_threads(4)
    if device == "cuda":
        torch.backends.cuda.matmul.allow_tf32 = False
        torch.cuda.reset_peak_memory_stats()
    config = HCSNConfig(**manifest["config"])
    model = HCSNStem(config, device="meta", dtype=torch.float32)
    model.to_empty(device=device)
    model.requires_grad_(False)
    model.eval()
    by_name = {item["name"]: item for item in manifest["tensors"]}
    if len(by_name) != len(manifest["tensors"]) or set(by_name) != set(dict(model.named_parameters())):
        raise ValueError("Model tensor inventory differs from construction")
    for name, parameter in model.named_parameters():
        array = read_tensor(root, by_name[name])
        if (array.shape != tuple(parameter.shape) or by_name[name]["elements"] != parameter.numel()
                or by_name[name]["dtype"] != "float32"):
            raise ValueError("Tensor does not exactly match its parameter: " + name)
        parameter.copy_(torch.from_numpy(array))
    actual_parameters = sum(p.numel() for p in model.parameters())
    if actual_parameters != manifest["total_parameters"]:
        raise ValueError("Loaded parameter count differs")
    semantic = read_tensor(root, by_name["input_projection.weight"])
    parent_head = read_tensor(root, by_name["heads.rules.weight"])
    values = fixture(PROTOCOL["batch"], PROTOCOL["sequence_length"])
    expected = scalar_reference(values)
    inputs = torch.from_numpy(values).to(device)
    semantic_device = torch.from_numpy(semantic).to(device)
    calls, hooks = Counter(), []
    for name, site in model.editable_sites().items():
        hooks.append(site.register_forward_hook(lambda module, args, result, n=name: calls.update([n])))

    def sync():
        if device == "cuda":
            torch.cuda.synchronize()

    def cpu(tensor):
        return tensor.detach().cpu().numpy()

    def maximum(value):
        return float(np.max(np.abs(value)))

    with torch.inference_mode():
        sync()
        t0 = time.perf_counter()
        baseline = model(inputs)
        sync()
        seconds = time.perf_counter() - t0
        for hook in hooks:
            hook.remove()
        predicted, hidden = cpu(baseline["heads"]["rules"]), cpu(baseline["hidden"])
        rule_error = maximum(predicted - expected)
        semantic_error = maximum(cpu(baseline["hidden"] @ semantic_device) - values)
        states = [cpu(part) for pair in baseline["state"] for part in pair]
        state_min, state_max = min(float(a.min()) for a in states), max(float(a.max()) for a in states)
        alternate_state = [(torch.zeros((16, config.width), device=device),
                            torch.zeros((16, config.width), device=device)) for _ in range(config.layers)]
        alternate = model(inputs, state=alternate_state)
        dynamic_effect = maximum(cpu(alternate["hidden"]) - hidden)
        alternate_rule_error = maximum(cpu(alternate["heads"]["rules"]) - expected)
        full_small, current, streamed = model(inputs[:2]), None, []
        for index in range(inputs.shape[1]):
            item = model(inputs[:2, index:index + 1], state=current)
            current = item["state"]
            streamed.append(item["hidden"])
        streaming_error = maximum(cpu(torch.cat(streamed, dim=1)) - cpu(full_small["hidden"]))
        direct_b, direct_bias, _ = make_rules()
        t0 = time.perf_counter()
        direct = values @ direct_b.T + direct_bias
        direct_cpu_seconds = time.perf_counter() - t0
        ablation = model.heads["rules"](model.input_projection(inputs))
        patch_result = None
        if patch_directory is not None:
            patch_root = Path(patch_directory).resolve()
            receipt = checked_json(patch_root / "manifest.json")
            if (receipt["schema"] != "hepta.hcsn.direct-discount-patch.v1"
                    or receipt["base_identity"] != manifest["identity"]
                    or receipt["parent_head_sha256"] != by_name["heads.rules.weight"]["sha256"]
                    or receipt["semantic_basis_sha256"] != by_name["input_projection.weight"]["sha256"]
                    or receipt["head_shape"] != list(parent_head.shape)
                    or receipt["source_gamma"] != 0.95 or not 0 <= receipt["gamma"] <= 1
                    or abs(receipt["gamma"] - 0.95 - receipt["delta_gamma"]) > 1e-12
                    or receipt["target_rule_names"] != ["continuation_value", "chosen_ndu_score", "bellman_residual"]):
                raise ValueError("Patch belongs to another model generation")
            patch_sources = {"edit_rules.py": HERE / "edit_rules.py", "rules.py": HERE / "rules.py",
                "anchored_edit.py": HERE.parent / "rsi_stem_20261227/anchored_edit_candidate/anchored_edit.py"}
            if receipt["source_hashes"] != {name: digest(path) for name, path in patch_sources.items()}:
                raise ValueError("Patch source identities differ")
            new_head = read_tensor(patch_root, {"path": receipt["head_path"],
                "sha256": receipt["new_head_sha256"], "shape": receipt["head_shape"]})
            model.heads["rules"].weight.copy_(torch.from_numpy(new_head))
            edited, desired = cpu(model(inputs)["heads"]["rules"]), expected.copy()
            for name in ("continuation_value", "chosen_ndu_score", "bellman_residual"):
                desired[..., RULE_NAMES.index(name)] += receipt["delta_gamma"] * values[..., 3]
            model.heads["rules"].weight.copy_(torch.from_numpy(parent_head))
            restored = cpu(model(inputs)["heads"]["rules"])
            patch_result = {"gamma": receipt["gamma"], "error_after_edit": maximum(edited - desired),
                "rollback_output_error": maximum(restored - predicted),
                "actual_changed_head_scalars": int(np.count_nonzero(new_head != parent_head)),
                "parent_weight_restored_exactly": bool(np.array_equal(cpu(model.heads["rules"].weight), parent_head)),
                "cpu_patch_loaded_for_gpu_evaluation": True}
    checks = {
        "all_tensor_sites_executed": set(calls) == set(model.editable_sites()) and all(v == 1 for v in calls.values()),
        "known_rule_accuracy": rule_error <= PROTOCOL["rule_atol"],
        "protected_semantic_lane": semantic_error <= PROTOCOL["semantic_atol"],
        "state_region": state_min >= -PROTOCOL["state_atol"] and state_max <= 1 + PROTOCOL["state_atol"],
        "temporal_branch_changes_hidden": dynamic_effect > PROTOCOL["minimum_dynamic_effect"],
        "rules_survive_state_change": alternate_rule_error <= PROTOCOL["rule_atol"],
        "chunk_one_stream_matches": streaming_error <= PROTOCOL["stream_atol"],
        "no_autograd_or_optimizer": all(not p.requires_grad for p in model.parameters()),
    }
    if patch_result is not None:
        checks["actual_weight_edit_correct"] = patch_result["error_after_edit"] <= PROTOCOL["rule_atol"]
        checks["rollback_correct"] = patch_result["parent_weight_restored_exactly"] and patch_result["rollback_output_error"] <= PROTOCOL["rule_atol"]
    report = {"schema": PROTOCOL["schema"], "protocol": PROTOCOL, "model_identity": manifest["identity"],
        "preset": manifest["preset"], "actual_loaded_parameters": actual_parameters, "tensor_hashes_verified": len(by_name),
        "fixture_sha256": hashlib.sha256(values.tobytes()).hexdigest(), "cases": int(np.prod(values.shape[:2])),
        "rule_outputs": int(expected.size), "rule_max_abs_error": rule_error, "semantic_max_abs_error": semantic_error,
        "state_range": [state_min, state_max], "dynamic_hidden_effect": dynamic_effect,
        "alternate_state_rule_error": alternate_rule_error, "stream_hidden_error": streaming_error,
        "dense_forward_seconds": seconds, "direct_affine_cpu_seconds": direct_cpu_seconds,
        "direct_affine_error": maximum(direct - expected), "ablation_without_hcsn_rule_error": maximum(cpu(ablation) - expected),
        "known_rules_require_hcsn": False, "foundation_generalization_proved": False,
        "nonlinear_dynamic_task_advantage_proved": False, "patch": patch_result, "checks": checks,
        "passed": all(checks.values()), "device": device, "torch": torch.__version__,
        "gpu": torch.cuda.get_device_name() if device == "cuda" else None,
        "peak_gpu_allocated_bytes": torch.cuda.max_memory_allocated() if device == "cuda" else None,
        "optimization_steps": 0, "elapsed_seconds": time.monotonic() - started}
    report["evaluation_source_hashes"] = {str(path.relative_to(HERE.parent)): digest(path)
        for path in (HERE / "evaluate.py", HERE / "rules.py", HERE / "edit_rules.py",
                     HERE.parent / "rsi_stem_20261227/model.py")}
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(canonical(report) + b"\n")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cuda")
    parser.add_argument("--patch")
    args = parser.parse_args()
    result = evaluate(args.model, args.output, args.device, args.patch)
    print(json.dumps(result, sort_keys=True))
    raise SystemExit(0 if result["passed"] else 1)
