"""Registered covariance-preserving margin comparison on the fixed Pythia model."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1048576), b""):
            h.update(chunk)
    return h.hexdigest()


def write_json(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")


def finalize_results(results, *, output, source, freeze_path, freeze_sha, freeze,
                     model_path, restore_parent, state_digest, parent_state,
                     counter, started, cpu_started, protocol, failure):
    """Record cleanup failures without allowing them to imply a complete run."""
    integrity_errors = []
    results["restoration_required"] = restore_parent is not None
    if restore_parent is not None:
        try:
            restore_parent()
            results["final_parent_restored"] = state_digest() == parent_state
        except Exception as error:
            results["final_parent_restored"] = False
            results["final_restoration_error"] = repr(error)
        if not results["final_parent_restored"]:
            integrity_errors.append("final_parent_state_not_restored")
    else:
        results["final_parent_restored"] = None
    for key, check in [
        ("sources_unchanged", lambda: digest(freeze_path) == freeze_sha and all(
            digest(source / name) == expected for name, expected in freeze["files"].items())),
        ("model_files_unchanged", lambda: all(
            digest(model_path / name) == expected for name, expected in freeze["model"].items())),
        ("output_size_within_budget", lambda: sum(path.stat().st_size for path in output.iterdir()
            if path.is_file()) <= protocol["output_budget_bytes"]),
    ]:
        try:
            results[key] = bool(check())
        except Exception as error:
            results[key] = False
            results[key + "_verification_error"] = repr(error)
        if not results[key]:
            integrity_errors.append(key + "_failed")
    if time.monotonic() - started > protocol["whole_process_timeout_seconds"]:
        integrity_errors.append("registered_process_budget_exceeded")
    if failure is not None or integrity_errors:
        results["complete"] = False
    results.update(integrity_errors=integrity_errors, model_counts=counter,
                   wall_seconds=time.monotonic() - started,
                   process_cpu_seconds=time.process_time() - cpu_started,
                   max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    write_json(output / "RESULTS.json", results)
    return integrity_errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    source = Path(__file__).resolve().parent
    freeze_path = source / "SOURCE_FREEZE.json"
    freeze_raw = freeze_path.read_bytes()
    freeze = json.loads(freeze_raw)
    freeze_sha = hashlib.sha256(freeze_raw).hexdigest()
    protocol = json.loads((source / "PROTOCOL.json").read_text())
    required_sources = {"run_covariance_experiment.py", "covariance_margin.py", "PROTOCOL.json",
                        "INPUTS.npz", "INPUTS.json", "../output_margin/margin_qp.py"}
    if not required_sources.issubset(freeze["files"]):
        raise ValueError("source freeze omits a required source, input or inherited solver")
    for name, expected in freeze["files"].items():
        if digest(source / name) != expected:
            raise ValueError(f"frozen source differs: {name}")
    args.output.mkdir(exist_ok=False, parents=True)
    started, cpu_started = time.monotonic(), time.process_time()
    write_json(args.output / "STARTED.json", {"source_freeze_sha256": freeze_sha,
                                             "protocol": "pft-covariance-real-model-20261220-v1"})
    results = {"schema": "pft.covariance-model-results.v1", "protocol": protocol["id"],
               "source_freeze_sha256": freeze_sha, "complete": False, "cases": [],
               "new_reverse_ad_calls": 0, "physical_owner_jobs": 0,
               "hia_native_executions": 0, "cloud_jobs": 0}
    model = parent_head = parent_state = limits = inputs = np_errors = np = None
    restore_parent = state_digest = None
    failure, counter = None, {}
    def progress(stage):
        event = {"stage": stage, "wall_seconds": time.monotonic()-started,
                 "max_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                 "model_counts": counter.copy()}
        with (args.output / "EVENTS.jsonl").open("a") as stream:
            stream.write(json.dumps(event)+"\n")
            stream.flush()
            os.fsync(stream.fileno())
    progress("before_model_loading")
    try:
        for name, expected in freeze["model"].items():
            if digest(args.model / name) != expected:
                raise ValueError(f"frozen model differs: {name}")
        import numpy as np
        from scipy.special import logsumexp
        import torch
        import transformers
        from transformers import GPTNeoXForCausalLM
        from threadpoolctl import threadpool_limits
        from covariance_margin import solve_covariance_margin
        for name, actual in [("numpy", np.__version__), ("torch", torch.__version__),
                             ("transformers", transformers.__version__)]:
            if actual != protocol[name]:
                raise ValueError(f"registered runtime version differs: {name}={actual}")

        torch.set_num_threads(4)
        torch.set_num_interop_threads(1)
        torch.use_deterministic_algorithms(True)
        np_errors = np.seterr(over="raise", invalid="raise", divide="raise")
        limits = threadpool_limits(limits=4)
        inputs = np.load(source / "INPUTS.npz", allow_pickle=False)
        manifest = json.loads((source / "INPUTS.json").read_text())
        loading = time.monotonic()
        model = GPTNeoXForCausalLM.from_pretrained(
            str(args.model), local_files_only=True, use_safetensors=True,
            torch_dtype=torch.float32, attn_implementation="eager").eval()
        model.requires_grad_(False)
        if model.config.tie_word_embeddings:
            raise ValueError("the registered experiment requires an untied head")
        if model.embed_out.weight.data_ptr() == model.gpt_neox.embed_in.weight.data_ptr():
            raise ValueError("head and input embeddings share storage")
        if model.config.eos_token_id != 0 or model.embed_out.bias is not None:
            raise ValueError("unexpected EOS or output-head bias")
        load_seconds = time.monotonic() - loading
        counter = {"backbone_calls": 0, "head_calls": 0,
                   "design_f64_full_head_products": 0, "prompts": 0, "input_tokens": 0}

        def state_digest():
            h = hashlib.sha256()
            for kind, pairs in [("parameter", model.named_parameters()), ("buffer", model.named_buffers())]:
                for name, tensor in pairs:
                    h.update((kind + name + str(tuple(tensor.shape)) + str(tensor.dtype)).encode())
                    h.update(tensor.detach().cpu().contiguous().numpy().tobytes())
            return h.hexdigest()

        def restore_parent():
            with torch.no_grad():
                model.embed_out.weight.copy_(parent_head)

        def backbone(contexts):
            values = np.asarray(contexts, dtype=np.int64)
            if values.ndim == 1:
                values = values[None, :]
            ids = torch.from_numpy(values.copy())
            counter["backbone_calls"] += 1
            counter["prompts"] += len(values)
            counter["input_tokens"] += int(values.size)
            with torch.inference_mode():
                hidden = model.gpt_neox(input_ids=ids, attention_mask=torch.ones_like(ids),
                                        use_cache=False, return_dict=True).last_hidden_state
            return hidden

        def observation(contexts):
            hidden = backbone(contexts)[:, -1, :]
            counter["head_calls"] += 1
            with torch.inference_mode():
                logits = model.embed_out(hidden)
            hidden, logits = hidden.numpy().copy(), logits.numpy().copy()
            if not np.isfinite(hidden).all() or not np.isfinite(logits).all():
                raise FloatingPointError("nonfinite actual model observation")
            return hidden, logits

        def panel(contexts):
            pairs = [observation(contexts[i:i + 16]) for i in range(0, len(contexts), 16)]
            return np.concatenate([p[0] for p in pairs]), np.concatenate([p[1] for p in pairs])

        def compare(parent, candidate, labels):
            if (parent.ndim != 2 or parent.shape != candidate.shape or len(parent) != len(labels)
                    or not len(labels) or not np.isfinite(parent).all() or not np.isfinite(candidate).all()):
                raise ValueError("inconsistent or nonfinite panel logits")
            old_nll, new_nll, kl, drift = [], [], [], []
            for old_row, new_row, label in zip(parent, candidate, labels):
                old, new = old_row.astype(np.float64), new_row.astype(np.float64)
                drift.append(float(np.max(np.abs(new-old))))
                old_centered, new_centered = old-old.max(), new-new.max()
                lp = old_centered-logsumexp(old_centered)
                lq = new_centered-logsumexp(new_centered)
                if not np.isfinite(lp).all() or not np.isfinite(lq).all():
                    raise FloatingPointError("nonfinite panel log probabilities")
                old_nll.append(-lp[label]); new_nll.append(-lq[label])
                kl.append(float(np.sum(np.exp(lp)*(lp-lq))))
            old_nll, new_nll, kl, drift = map(np.asarray, (old_nll, new_nll, kl, drift))
            changes = new_nll-old_nll
            if not all(np.isfinite(value).all() for value in (changes, kl, drift)):
                raise FloatingPointError("nonfinite panel metric")
            return {"rows": len(labels), "parent_mean_nll": float(old_nll.mean()),
                    "candidate_mean_nll": float(new_nll.mean()), "mean_nll_change": float(changes.mean()),
                    "nll_changes": changes.tolist(), "max_abs_nll_change": float(np.abs(changes).max()),
                    "top1_changes": int(np.count_nonzero(parent.argmax(1) != candidate.argmax(1))),
                    "parent_top1": parent.argmax(1).tolist(), "candidate_top1": candidate.argmax(1).tolist(),
                    "max_logit_drift": float(drift.max()), "row_max_logit_drift": drift.tolist(),
                    "mean_forward_kl": float(kl.mean()), "forward_kl": kl.tolist()}

        parent_state = state_digest()
        parent_head = model.embed_out.weight.detach().clone()
        head64 = parent_head.numpy().astype(np.float64)
        progress("model_loaded_parent_sealed")
        p, parent_protected = panel(inputs["protection_contexts"])
        _, parent_holdout = panel(inputs["holdout_contexts"])
        reference_h, parent_reference = panel(inputs["reference_contexts"])
        shared_counter = counter.copy()
        progress("parent_panels_complete")
        results.update({"schema": "pft.covariance-model-results.v1", "complete": False,
                   "protocol": "pft-covariance-real-model-20261220-v1", "cases": [],
                   "environment": {"python": sys.version, "numpy": np.__version__,
                                   "torch": torch.__version__, "transformers": transformers.__version__,
                                   "torch_threads": torch.get_num_threads()},
                   "parameter_count": sum(p.numel() for p in model.parameters()),
                   "parent_state_sha256": parent_state, "load_seconds": load_seconds,
                   "shared_parent_panel_counts": shared_counter,
                   "counter_semantics": {
                       "head_calls": "actual Torch embed_out on final-token hidden states",
                       "design_f64_full_head_products": "NumPy F64 teacher hidden @ full parent head transpose"},
                   "new_reverse_ad_calls": 0, "physical_owner_jobs": 0,
                   "hia_native_executions": 0, "cloud_jobs": 0})
        for case_index, item in enumerate(manifest["cases"]):
            name = item["id"]
            prompt, targets = inputs[name + "_prompt"], inputs[name + "_target"]
            feature_started = time.monotonic()
            count_before = counter.copy()
            teacher = np.r_[prompt, targets[:-1]]
            all_hidden = backbone(teacher)[0].numpy()
            h = all_hidden[len(prompt) - 1:len(prompt) + len(targets) - 1].astype(np.float64)
            counter["design_f64_full_head_products"] += 1
            z = h @ head64.T
            writable = np.unique(targets)
            feature_seconds = time.monotonic() - feature_started
            record = {"id": name, "role": item["role"], "target_tokens": targets.tolist(),
                      "writable_tokens": writable.tolist(), "feature_seconds": feature_seconds,
                      "parent_teacher_exact": bool(np.array_equal(z.argmax(1), targets)),
                      "feature_counts": {k: counter[k] - count_before[k] for k in counter}, "arms": []}
            results["cases"].append(record)
            penalties = [0.0, 1.0, 10.0]
            penalties = penalties[case_index:] + penalties[:case_index]
            methods = [f"covariance_{int(value)}" for value in penalties]
            for method in methods:
                arm_started = time.monotonic()
                count_before = counter.copy()
                penalty = float(method.split("_")[-1])
                update, solve = solve_covariance_margin(
                    h, z, targets, writable, p.astype(np.float64),
                    reference_h.astype(np.float64), penalty, margin=1.0)
                arm = {"method": method, "solver": solve, "evaluated": False}
                record["arms"].append(arm)
                if update is None or not solve["accepted"]:
                    arm["wall_seconds"] = time.monotonic() - arm_started
                    continue
                progress(name + ":" + method + ":solver_complete")
                install_started = time.monotonic()
                index = torch.from_numpy(writable.copy())
                parent_rows = parent_head[index].numpy().copy()
                installed = (parent_rows.astype(np.float64) + update.T).astype(np.float32)
                if not np.isfinite(installed).all():
                    raise FloatingPointError("nonfinite proposed F32 head installation")
                generated, margins, actual_logits = [], [], []
                try:
                    with torch.no_grad():
                        model.embed_out.weight.index_copy_(0, index, torch.from_numpy(installed))
                    words = model.embed_out.weight[index].detach().numpy()
                    if not np.array_equal(words.view(np.uint32), installed.view(np.uint32)):
                        raise ValueError("installed head words differ")
                    arm["installation_seconds"] = time.monotonic() - install_started
                    decode_started = time.monotonic()
                    for target in targets:
                        _, logits = observation(np.r_[prompt, generated])
                        row = logits[0].astype(np.float64)
                        token = int(row.argmax())
                        rivals = row.copy()
                        rivals[int(target)] = -np.inf
                        margins.append(float(row[int(target)] - rivals.max()))
                        generated.append(token)
                        actual_logits.append([float(row[int(target)]), float(rivals.max())])
                        if token != target or token == 0:
                            break
                    arm["decode_seconds"] = time.monotonic() - decode_started
                    _, protected = panel(inputs["protection_contexts"])
                    _, heldout = panel(inputs["holdout_contexts"])
                    _, reference_logits = panel(inputs["reference_contexts"])
                    keep = compare(parent_protected, protected, inputs["protection_labels"])
                    retention = compare(parent_holdout, heldout, inputs["holdout_labels"])
                    reference = compare(parent_reference, reference_logits, inputs["reference_labels"])
                    target_pass = generated == targets.tolist() and min(margins) >= 0.5
                    protection_pass = (keep["top1_changes"] == 0 and keep["max_logit_drift"] <= 1e-5
                                       and keep["max_abs_nll_change"] <= 2e-5)
                    arm.update(evaluated=True, generated_tokens=generated, actual_margins=margins,
                               target_and_rival_logits=actual_logits, target_passed=target_pass,
                               protection_passed=protection_pass,
                               joint_boundary_passed=target_pass and protection_pass,
                               protection=keep, retention=retention, reference=reference,
                               installation_error_frobenius=float(np.linalg.norm(
                                   installed.astype(np.float64) - parent_rows - update.T)))
                    np.savez_compressed(args.output / f"{name}_{method}_candidate.npz",
                                        update=update, parent_rows=parent_rows, installed_rows=installed,
                                        hidden=h, protection_hidden=p, reference_hidden=reference_h,
                                        writable=writable, targets=targets, penalty=np.asarray(penalty))
                finally:
                    with torch.no_grad():
                        model.embed_out.weight.copy_(parent_head)
                    arm["parent_restored"] = state_digest() == parent_state
                    if not arm["parent_restored"]:
                        raise ValueError("parent state failed restoration")
                arm["model_counts"] = {k: counter[k] - count_before[k] for k in counter}
                arm["wall_seconds"] = time.monotonic() - arm_started
                write_json(args.output / f"{name}_{method}.json", arm)
                progress(name + ":" + method + ":saved_parent_restored")
                if sum(f.stat().st_size for f in args.output.iterdir() if f.is_file()) > 32 * 1024 * 1024:
                    raise ValueError("registered output budget exceeded")
                print(json.dumps({"case": name, "method": method, "joint": arm["joint_boundary_passed"],
                                  "energy": solve["energy"], "retention_nll_change": retention["mean_nll_change"]}),
                      flush=True)
        results["complete"] = True
    except BaseException as error:
        failure, results["error"] = error, repr(error)
    finally:
        try:
            integrity_errors = finalize_results(
                results, output=args.output, source=source, freeze_path=freeze_path,
                freeze_sha=freeze_sha, freeze=freeze, model_path=args.model,
                restore_parent=restore_parent if parent_head is not None else None,
                state_digest=state_digest, parent_state=parent_state, counter=counter,
                started=started, cpu_started=cpu_started, protocol=protocol, failure=failure)
        finally:
            if inputs is not None:
                inputs.close()
            if limits is not None:
                limits.restore_original_limits()
            if np_errors is not None:
                np.seterr(**np_errors)
    if failure is not None:
        raise failure
    if integrity_errors:
        raise RuntimeError("; ".join(integrity_errors))


if __name__ == "__main__":
    main()
