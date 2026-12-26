"""Frozen actual-model probability experiment; importing this file loads no model."""

import argparse
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import resource
import sys
import time


def array_digest(value):
    return hashlib.sha256(value.tobytes()).hexdigest()


def full_log_probabilities(logits):
    import numpy as np
    from scipy.special import logsumexp
    values = np.asarray(logits, dtype=np.float64)
    if values.ndim != 2 or not values.size or not np.isfinite(values).all():
        raise ValueError("full-vocabulary logits must be a nonempty finite matrix")
    centered = values - values.max(axis=1, keepdims=True)
    return centered - logsumexp(centered, axis=1, keepdims=True)


def target_metrics(parent, candidate, targets, probabilities, writable, boundary):
    """Full-V target KL and teacher path, independent of grouped diagnostics."""
    import numpy as np
    from scipy.special import logsumexp
    old = np.asarray(parent, dtype=np.float64)
    new = np.asarray(candidate, dtype=np.float64)
    lp0, lp = full_log_probabilities(old), full_log_probabilities(new)
    if old.shape != new.shape or len(targets) != len(old):
        raise ValueError("target observation shapes differ")
    qlog = lp0.copy()
    for row, target in enumerate(targets):
        other = np.arange(old.shape[1]) != int(target)
        qlog[row] += np.log1p(-probabilities[row]) - logsumexp(lp0[row, other])
        qlog[row, target] = np.log(probabilities[row])
    kl = np.sum(np.exp(qlog) * (qlog - lp), axis=1)
    actual_logs = lp[np.arange(len(targets)), targets]
    desired_logs = np.log(probabilities)
    total_error = new - old
    total_error[:, writable] -= boundary
    oscillation = np.ptp(total_error, axis=1)
    kl_bound = np.minimum(np.sum(total_error ** 2, axis=1) / 4, oscillation ** 2 / 8)
    if not all(np.isfinite(x).all() for x in [qlog, kl, actual_logs, total_error, kl_bound]):
        raise FloatingPointError("nonfinite full-vocabulary probability metric")
    path_logp = float(actual_logs.sum())
    return {"teacher_target_log_probabilities": actual_logs.tolist(),
            "teacher_target_probabilities": np.exp(actual_logs).tolist(),
            "teacher_path_log_probability": path_logp,
            "teacher_path_probability": math.exp(path_logp),
            "desired_path_log_probability": float(desired_logs.sum()),
            "path_log_probability_error": float(actual_logs.sum() - desired_logs.sum()),
            "max_abs_token_log_probability_error": float(np.abs(actual_logs - desired_logs).max()),
            "target_to_actual_full_vocabulary_kl": kl.tolist(),
            "max_target_to_actual_full_vocabulary_kl": float(kl.max()),
            "min_target_to_actual_full_vocabulary_kl": float(kl.min()),
            "full_vocabulary_kl_error_upper_bound": kl_bound.tolist(),
            "max_kl_minus_bound": float((kl - kl_bound).max()),
            "max_abs_full_vocabulary_logit_residual": float(np.abs(total_error).max()),
            "max_abs_nonwritable_logit_change": float(np.abs((new - old)[:, np.setdiff1d(np.arange(old.shape[1]), writable)]).max()),
            "actual_full_vocabulary_logits_sha256": array_digest(candidate),
            "teacher_top1": new.argmax(axis=1).tolist(),
            "arithmetic": "full_vocabulary_float64_metrics_of_actual_float32_forwards"}


def panel_metrics(parent, candidate, labels):
    import numpy as np
    old, new = np.asarray(parent, dtype=np.float64), np.asarray(candidate, dtype=np.float64)
    lp, lq = full_log_probabilities(old), full_log_probabilities(new)
    old_nll, new_nll = -lp[np.arange(len(labels)), labels], -lq[np.arange(len(labels)), labels]
    changes, drift = new_nll - old_nll, np.max(np.abs(new - old), axis=1)
    kl = np.sum(np.exp(lp) * (lp - lq), axis=1)
    return {"rows": len(labels), "parent_mean_nll": float(old_nll.mean()),
            "candidate_mean_nll": float(new_nll.mean()), "mean_nll_change": float(changes.mean()),
            "nll_changes": changes.tolist(), "max_abs_nll_change": float(np.abs(changes).max()),
            "top1_changes": int(np.count_nonzero(old.argmax(1) != new.argmax(1))),
            "max_logit_drift": float(drift.max()), "row_max_logit_drift": drift.tolist(),
            "mean_forward_kl": float(kl.mean()), "forward_kl": kl.tolist(),
            "actual_full_vocabulary_logits_sha256": array_digest(candidate)}


class ActualModel:
    """Explicit equivalents of the inherited runner's nested observation helpers."""
    def __init__(self, model, np, torch, deadline):
        self.model, self.np, self.torch, self.deadline = model, np, torch, deadline
        self.counter = {"backbone_calls": 0, "head_calls": 0, "prompts": 0, "input_tokens": 0}

    def state_digest(self):
        h = hashlib.sha256()
        for kind, pairs in [("parameter", self.model.named_parameters()), ("buffer", self.model.named_buffers())]:
            for name, tensor in pairs:
                h.update((kind + name + str(tuple(tensor.shape)) + str(tensor.dtype)).encode())
                h.update(tensor.detach().cpu().contiguous().numpy().tobytes())
        return h.hexdigest()

    def observation(self, contexts):
        if time.monotonic() > self.deadline:
            raise TimeoutError("registered process budget exceeded")
        values = self.np.asarray(contexts, dtype=self.np.int64)
        if values.ndim == 1:
            values = values[None, :]
        ids = self.torch.from_numpy(values.copy())
        self.counter["backbone_calls"] += 1
        self.counter["head_calls"] += 1
        self.counter["prompts"] += len(values)
        self.counter["input_tokens"] += int(values.size)
        with self.torch.inference_mode():
            hidden = self.model.gpt_neox(input_ids=ids, attention_mask=self.torch.ones_like(ids),
                                         use_cache=False, return_dict=True).last_hidden_state[:, -1, :]
            logits = self.model.embed_out(hidden)
        hidden, logits = hidden.numpy().copy(), logits.numpy().copy()
        if not self.np.isfinite(hidden).all() or not self.np.isfinite(logits).all():
            raise FloatingPointError("nonfinite actual model observation")
        return hidden, logits

    def panel(self, contexts):
        pairs = [self.observation(contexts[i:i + 16]) for i in range(0, len(contexts), 16)]
        return self.np.concatenate([x[0] for x in pairs]), self.np.concatenate([x[1] for x in pairs])

    def teacher(self, prompt, targets):
        pairs = [self.observation(self.np.r_[prompt, targets[:i]]) for i in range(len(targets))]
        return self.np.concatenate([x[0] for x in pairs]), self.np.concatenate([x[1] for x in pairs])

    def greedy(self, prompt, targets, eos):
        generated, margins = [], []
        for target in targets:
            _, logits = self.observation(self.np.r_[prompt, generated])
            row, target = logits[0].astype(self.np.float64), int(target)
            token = int(row.argmax())
            rivals = row.copy()
            rivals[target] = -self.np.inf
            generated.append(token)
            margins.append(float(row[target] - rivals.max()))
            if token != target or token == eos:
                break
        return {"generated_tokens": generated, "target_margins": margins,
                "exact_sequence_including_eos": generated == targets.tolist()}


def serializable(value):
    if isinstance(value, dict):
        return {key: serializable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [serializable(item) for item in value]
    return value.tolist() if hasattr(value, "tolist") else value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--check-only", action="store_true")
    parser.add_argument("--case-id", choices=["case_01", "case_02", "case_03"])
    args = parser.parse_args()
    if not args.check_only and args.output is None:
        parser.error("--output is required for the registered actual-model run")
    source = Path(__file__).resolve().parent
    freeze_path = source / "SOURCE_FREEZE.json"
    freeze = json.loads(freeze_path.read_text())
    helper_path = source / "../output_margin/run_model_experiment.py"
    if hashlib.sha256(helper_path.read_bytes()).hexdigest() != freeze["files"]["../output_margin/run_model_experiment.py"]:
        raise ValueError("inherited helper source differs from freeze")
    spec = importlib.util.spec_from_file_location("frozen_margin_helpers", helper_path)
    inherited = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(inherited)
    digest, write_json = inherited.digest, inherited.write_json
    freeze_sha = digest(freeze_path)
    for name, expected in freeze["files"].items():
        if digest(source / name) != expected:
            raise ValueError(f"frozen source/input differs: {name}")
    for name, expected in freeze["model"].items():
        if digest(args.model / name) != expected:
            raise ValueError(f"frozen model differs: {name}")
    import numpy as np
    protocol = json.loads((source / "PROTOCOL.json").read_text())
    selection = json.loads((source / "INPUT_SELECTION.json").read_text())
    with np.load(source / selection["archive"], allow_pickle=False) as archive:
        inputs = {name: archive[name].copy() for name in selection["arrays"]}
    for name, expected in selection["arrays"].items():
        value = inputs[name]
        if list(value.shape) != expected["shape"] or str(value.dtype) != expected["dtype"] or array_digest(value) != expected["sha256"]:
            raise ValueError(f"selected array differs: {name}")
    if args.check_only:
        print(json.dumps({"source_freeze_sha256": freeze_sha, "cases": protocol["case_ids"],
                          "sources_inputs_model_bytes_verified": True, "torch_imported": "torch" in sys.modules,
                          "model_loaded": False}, indent=2))
        return
    if args.case_id is None:
        parser.error("one previously unfinished --case-id is required")
    selection["cases"] = [item for item in selection["cases"] if item["id"] == args.case_id]
    if len(selection["cases"]) != 1:
        raise ValueError("registered remaining case missing")
    from bounded_metrics import target_metrics, panel_metrics
    args.output.mkdir(exist_ok=False, parents=True)
    started, cpu_started = time.monotonic(), time.process_time()
    results = {"schema": "pft.probability-resume-model-results.v2", "protocol": protocol["id"],
               "source_freeze_sha256": freeze_sha, "complete": False, "cases": [],
               "new_reverse_ad_calls": 0, "physical_owner_jobs": 0,
               "hia_native_executions": 0, "cloud_jobs": 0}
    write_json(args.output / "STARTED.json", {"protocol": protocol["id"], "source_freeze_sha256": freeze_sha})
    runtime, parent_head, parent_state, limits, np_errors, failure = None, None, None, None, None, None
    def progress(stage):
        event = {"stage": stage, "case_id": args.case_id, "wall_seconds": time.monotonic()-started,
                 "max_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                 "model_counts": runtime.counter.copy() if runtime is not None else None}
        with (args.output / "EVENTS.jsonl").open("a") as stream:
            stream.write(json.dumps(event)+"\n"); stream.flush(); os.fsync(stream.fileno())
    progress("before_torch_import")
    try:
        import torch
        import transformers
        from transformers import GPTNeoXForCausalLM
        from threadpoolctl import threadpool_limits
        from probability_boundary import token_probability_boundary, decompose_protected
        for name, actual in [("numpy", np.__version__), ("torch", torch.__version__), ("transformers", transformers.__version__)]:
            if actual != protocol["runtime"][name]:
                raise ValueError(f"registered runtime version differs: {name}={actual}")
        torch.set_num_threads(4)
        torch.set_num_interop_threads(1)
        torch.use_deterministic_algorithms(True)
        limits = threadpool_limits(limits=4)
        np_errors = np.seterr(over="raise", invalid="raise", divide="raise")
        loading = time.monotonic()
        model = GPTNeoXForCausalLM.from_pretrained(str(args.model), local_files_only=True,
                use_safetensors=True, torch_dtype=torch.float32, attn_implementation="eager").eval()
        model.requires_grad_(False)
        if model.config.tie_word_embeddings or model.embed_out.weight.data_ptr() == model.gpt_neox.embed_in.weight.data_ptr():
            raise ValueError("the registered experiment requires an untied head")
        if model.config.eos_token_id != protocol["eos_token"] or model.embed_out.bias is not None:
            raise ValueError("unexpected EOS or output-head bias")
        runtime = ActualModel(model, np, torch, started + protocol["resource_limit"]["whole_process_seconds"])
        parent_state, parent_head = runtime.state_digest(), model.embed_out.weight.detach().clone()
        results.update(load_seconds=time.monotonic() - loading, parent_state_sha256=parent_state,
                       parameter_count=sum(p.numel() for p in model.parameters()),
                       environment={"python": sys.version, "numpy": np.__version__, "torch": torch.__version__,
                                    "transformers": transformers.__version__, "torch_threads": torch.get_num_threads()})
        progress("model_loaded_parent_sealed")
        p, parent_protected = runtime.panel(inputs["protection_contexts"])
        _, parent_retention = runtime.panel(inputs["holdout_contexts"])
        results["shared_parent_panel_counts"] = runtime.counter.copy()
        progress("parent_panels_complete")
        for case_index, item in enumerate(selection["cases"]):
            case_started, before = time.monotonic(), runtime.counter.copy()
            prompt, targets = inputs[item["prompt_key"]], inputs[item["target_key"]]
            progress("parent_teacher_start")
            h32, parent_logits = runtime.teacher(prompt, targets)
            progress("parent_teacher_complete")
            h, writable = h32.astype(np.float64), np.unique(targets)
            probabilities = np.full(len(targets), math.exp(math.log(protocol["desired_path_probability"]) / len(targets)))
            boundary = token_probability_boundary(parent_logits, targets, writable, probabilities)
            decomposition_started = time.monotonic()
            decomposition = decompose_protected(h, p.astype(np.float64), relative_rank_cutoff=protocol["relative_rank_cutoff"])
            zero = decomposition.solve(boundary.logit_target)
            decomposition_seconds = time.monotonic() - decomposition_started
            budget = protocol["budget_fraction"] * zero["energy"]
            exact_feasible = (np.linalg.norm(zero["target_residual"]) / max(1., np.linalg.norm(boundary.logit_target))
                              <= protocol["algebraic_gate"]["relative_target_frobenius_residual"]
                              and np.max(np.abs(zero["preservation_residual"]), initial=0.)
                              <= protocol["algebraic_gate"]["max_abs_preservation_residual"])
            record = {"id": item["id"], "alias": item["alias"], "target_tokens": targets.tolist(),
                      "writable_tokens": writable.tolist(), "per_token_probability": float(probabilities[0]),
                      "zero_regularization_algebraically_feasible": bool(exact_feasible),
                      "reference_proposal_energy": zero["energy"], "quarter_energy_budget": budget,
                      "decomposition_and_reference_seconds": decomposition_seconds,
                      "parent_teacher": target_metrics(parent_logits, parent_logits, targets, probabilities, writable, boundary.logit_target),
                      "parent_F64_shadow_max_logit_error": float(np.max(np.abs(h @ parent_head.numpy().astype(np.float64).T - parent_logits))),
                      "preparation_seconds": time.monotonic() - case_started,
                      "preparation_counts": {k: runtime.counter[k] - before[k] for k in before}, "arms": []}
            results["cases"].append(record)
            original_case_index = int(item["id"].split("_")[-1])
            methods = protocol["methods"] if original_case_index % 2 == 0 else list(reversed(protocol["methods"]))
            for method in methods:
                arm_started, before = time.monotonic(), runtime.counter.copy()
                arm = {"method": method, "evaluated": False, "accepted": False}
                record["arms"].append(arm)
                if not exact_feasible:
                    arm.update(rejection="exact_reference_boundary_failed_algebraic_gate",
                               reference_solver=serializable({k: v for k, v in zero.items() if k != "increment"}))
                    write_json(args.output / f"{item['id']}_{method}.json", arm)
                    continue
                progress(method + ":solve_start")
                solve_started = time.monotonic()
                solved = (zero if method == protocol["methods"][0] else decomposition.solve_budget(
                    boundary.logit_target, budget, protocol["budget"]["relative_tolerance"], protocol["budget"]["max_steps"]))
                arm.update(solver_seconds=time.monotonic() - solve_started,
                           solver=serializable({k: v for k, v in solved.items() if k != "increment"}))
                if method == protocol["methods"][1] and not (solved["energy"] <= budget and
                        (solved.get("budget_search_converged", False) or solved.get("budget_status") in ["zero_budget", "unconstrained_solution"])):
                    arm["rejection"] = "budget_search_not_converged_or_proposal_not_feasible"
                    write_json(args.output / f"{item['id']}_{method}.json", arm)
                    continue
                update, index = solved["increment"], torch.from_numpy(writable.copy())
                parent_rows = parent_head[index].numpy().copy()
                installed = (parent_rows.astype(np.float64) + update.T).astype(np.float32)
                if not np.isfinite(installed).all():
                    raise FloatingPointError("nonfinite proposed F32 head installation")
                installed_increment = installed.astype(np.float64) - parent_rows.astype(np.float64)
                arm.update(accepted=True, proposal_energy=solved["energy"],
                           installed_increment_energy=float(np.sum(installed_increment ** 2) / 2),
                           installation_error_frobenius=float(np.linalg.norm(installed_increment - update.T)))
                try:
                    install_started = time.monotonic()
                    with torch.no_grad():
                        model.embed_out.weight.index_copy_(0, index, torch.from_numpy(installed))
                    if not np.array_equal(model.embed_out.weight[index].detach().numpy().view(np.uint32), installed.view(np.uint32)):
                        raise ValueError("installed head words differ")
                    arm["installation_seconds"] = time.monotonic() - install_started
                    evaluation_started = time.monotonic()
                    progress(method + ":candidate_teacher_start")
                    actual_h, actual_logits = runtime.teacher(prompt, targets)
                    progress(method + ":candidate_teacher_complete")
                    if not np.array_equal(h32, actual_h):
                        raise ValueError("frozen-backbone true-prefix features changed")
                    measured = target_metrics(parent_logits, actual_logits, targets, probabilities, writable, boundary.logit_target)
                    progress(method + ":target_metrics_complete")
                    greedy = runtime.greedy(prompt, targets, protocol["eos_token"])
                    progress(method + ":greedy_complete")
                    _, actual_protected = runtime.panel(inputs["protection_contexts"])
                    _, actual_retention = runtime.panel(inputs["holdout_contexts"])
                    progress(method + ":candidate_panels_complete")
                    keep = panel_metrics(parent_protected, actual_protected, inputs["protection_labels"])
                    retention = panel_metrics(parent_retention, actual_retention, inputs["holdout_labels"])
                    gate, pg = protocol["probability_gate"], protocol["protection"]
                    probability_pass = (measured["max_abs_token_log_probability_error"] <= gate["max_abs_token_log_probability_error"]
                        and abs(measured["path_log_probability_error"]) <= gate["abs_path_log_probability_error"]
                        and measured["max_target_to_actual_full_vocabulary_kl"] <= gate["max_target_to_actual_full_vocabulary_kl"]
                        and measured["min_target_to_actual_full_vocabulary_kl"] >= -gate["kl_roundoff_tolerance"]
                        and measured["max_kl_minus_bound"] <= gate["kl_roundoff_tolerance"])
                    keep_pass = (keep["top1_changes"] == pg["top1_changes"] and keep["max_logit_drift"] <= pg["max_logit_drift"]
                                 and keep["max_abs_nll_change"] <= pg["max_abs_nll_change"])
                    arm.update(evaluated=True, teacher=measured, greedy=greedy, protection=keep, retention=retention,
                               probability_boundary_passed=probability_pass, protection_passed=keep_pass,
                               strict_path_probability_at_least_rho=measured["teacher_path_log_probability"] >= math.log(protocol["desired_path_probability"]),
                               joint_boundary_passed=probability_pass and keep_pass and greedy["exact_sequence_including_eos"],
                               strict_installed_quarter_budget_satisfied=(arm["installed_increment_energy"] <= budget if method == protocol["methods"][1] else None),
                               evaluation_seconds=time.monotonic() - evaluation_started)
                    np.savez_compressed(args.output / f"{item['id']}_{method}_candidate.npz", update=update,
                        parent_rows=parent_rows, installed_rows=installed, hidden=h, protection_hidden=p,
                        writable=writable, targets=targets, logodds_boundary=boundary.logit_target)
                finally:
                    with torch.no_grad():
                        model.embed_out.weight.copy_(parent_head)
                    arm["parent_restored"] = runtime.state_digest() == parent_state
                    if not arm["parent_restored"]:
                        raise ValueError("parent state failed restoration")
                arm.update(model_counts={k: runtime.counter[k] - before[k] for k in before},
                           wall_seconds=time.monotonic() - arm_started)
                write_json(args.output / f"{item['id']}_{method}.json", arm)
                progress(method + ":arm_saved_and_parent_restored")
                if sum(path.stat().st_size for path in args.output.iterdir() if path.is_file()) > protocol["resource_limit"]["new_output_bytes"]:
                    raise ValueError("registered output budget exceeded")
                print(json.dumps({"case": item["id"], "method": method, "joint": arm["joint_boundary_passed"],
                                  "path_probability": measured["teacher_path_probability"], "proposal_energy": solved["energy"]}), flush=True)
        results["complete"] = True
    except BaseException as error:
        failure, results["error"] = error, repr(error)
    finally:
        integrity_errors = []
        if runtime is not None and parent_head is not None:
            try:
                with runtime.torch.no_grad():
                    runtime.model.embed_out.weight.copy_(parent_head)
                results["final_parent_restored"] = runtime.state_digest() == parent_state
            except Exception as error:
                results["final_parent_restored"] = False
                results["final_restoration_error"] = repr(error)
            results["model_counts"] = runtime.counter
            if not results["final_parent_restored"]:
                integrity_errors.append("final_parent_state_not_restored")
        for key, check in [
            ("sources_unchanged", lambda: digest(freeze_path) == freeze_sha and all(
                digest(source / name) == expected for name, expected in freeze["files"].items())),
            ("model_files_unchanged", lambda: all(
                digest(args.model / name) == expected for name, expected in freeze["model"].items())),
            ("output_size_within_budget", lambda: sum(path.stat().st_size for path in args.output.iterdir()
                if path.is_file()) <= protocol["resource_limit"]["new_output_bytes"]),
        ]:
            try:
                results[key] = bool(check())
            except Exception as error:
                results[key] = False
                results[key + "_verification_error"] = repr(error)
            if not results[key]:
                integrity_errors.append(key + "_failed")
        if time.monotonic() - started > protocol["resource_limit"]["whole_process_seconds"]:
            integrity_errors.append("registered_process_budget_exceeded")
        if integrity_errors:
            results["complete"] = False
        if failure is not None:
            results["complete"] = False
        results.update(integrity_errors=integrity_errors, wall_seconds=time.monotonic() - started,
                       process_cpu_seconds=time.process_time() - cpu_started,
                       max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        try:
            write_json(args.output / "RESULTS.json", serializable(results))
        finally:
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
