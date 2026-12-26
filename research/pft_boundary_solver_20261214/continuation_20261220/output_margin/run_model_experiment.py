"""One registered frozen-head margin/equality comparison on a real Pythia model."""
import argparse
import hashlib
import json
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    source = Path(__file__).resolve().parent
    freeze = json.loads((source / "SOURCE_FREEZE.json").read_text())
    for name, expected in freeze["files"].items():
        if digest(source / name) != expected:
            raise ValueError(f"frozen source differs: {name}")
    args.output.mkdir(exist_ok=False, parents=True)
    started, cpu_started = time.monotonic(), time.process_time()
    write_json(args.output / "STARTED.json", {"source_freeze_sha256": digest(source / "SOURCE_FREEZE.json"),
                                             "protocol": "pft-margin-real-model-20261220-v1"})
    for name, expected in freeze["model"].items():
        if digest(args.model / name) != expected:
            raise ValueError(f"frozen model differs: {name}")
    import numpy as np
    from scipy.special import logsumexp
    import torch
    import transformers
    from transformers import GPTNeoXForCausalLM
    from threadpoolctl import threadpool_limits
    from margin_qp import make_problem, solve_margin, solve_cross_equalities

    torch.set_num_threads(4)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    np.seterr(over="raise", invalid="raise", divide="raise")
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
        return hidden.numpy().copy(), logits.numpy().copy()

    def panel(contexts):
        pairs = [observation(contexts[i:i + 16]) for i in range(0, len(contexts), 16)]
        return np.concatenate([p[0] for p in pairs]), np.concatenate([p[1] for p in pairs])

    def compare(parent, candidate, labels):
        old, new = parent.astype(np.float64), candidate.astype(np.float64)
        lp, lq = old - logsumexp(old, axis=1)[:, None], new - logsumexp(new, axis=1)[:, None]
        old_nll, new_nll = -lp[np.arange(len(labels)), labels], -lq[np.arange(len(labels)), labels]
        changes = new_nll - old_nll
        kl = np.sum(np.exp(lp) * (lp - lq), axis=1)
        drift = np.max(np.abs(new - old), axis=1)
        return {"rows": len(labels), "parent_mean_nll": float(old_nll.mean()),
                "candidate_mean_nll": float(new_nll.mean()), "mean_nll_change": float(changes.mean()),
                "nll_changes": changes.tolist(), "max_abs_nll_change": float(np.abs(changes).max()),
                "top1_changes": int(np.count_nonzero(old.argmax(1) != new.argmax(1))),
                "parent_top1": old.argmax(1).tolist(), "candidate_top1": new.argmax(1).tolist(),
                "max_logit_drift": float(drift.max()), "row_max_logit_drift": drift.tolist(),
                "mean_forward_kl": float(kl.mean()), "forward_kl": kl.tolist()}

    parent_state = state_digest()
    parent_head = model.embed_out.weight.detach().clone()
    head64 = parent_head.numpy().astype(np.float64)
    p, parent_protected = panel(inputs["protection_contexts"])
    _, parent_holdout = panel(inputs["holdout_contexts"])
    shared_counter = counter.copy()
    results = {"schema": "pft.margin-model-results.v1", "complete": False,
               "protocol": "pft-margin-real-model-20261220-v1", "cases": [],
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
               "hia_native_executions": 0, "cloud_jobs": 0}
    try:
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
            problem = make_problem(h, z, targets, writable, p.astype(np.float64), margin=1.0)
            feature_seconds = time.monotonic() - feature_started
            record = {"id": name, "role": item["role"], "target_tokens": targets.tolist(),
                      "writable_tokens": writable.tolist(), "feature_seconds": feature_seconds,
                      "parent_teacher_exact": bool(np.array_equal(z.argmax(1), targets)),
                      "feature_counts": {k: counter[k] - count_before[k] for k in counter}, "arms": []}
            results["cases"].append(record)
            methods = ["equalities", "margin_qp"] if case_index % 2 == 0 else ["margin_qp", "equalities"]
            for method in methods:
                arm_started = time.monotonic()
                count_before = counter.copy()
                update, solve = (solve_margin(problem) if method == "margin_qp"
                                 else solve_cross_equalities(problem))
                arm = {"method": method, "solver": solve, "evaluated": False}
                record["arms"].append(arm)
                if update is None or not solve["accepted"]:
                    arm["wall_seconds"] = time.monotonic() - arm_started
                    continue
                install_started = time.monotonic()
                index = torch.from_numpy(writable.copy())
                parent_rows = parent_head[index].numpy().copy()
                installed = (parent_rows.astype(np.float64) + update.T).astype(np.float32)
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
                    keep = compare(parent_protected, protected, inputs["protection_labels"])
                    retention = compare(parent_holdout, heldout, inputs["holdout_labels"])
                    target_pass = generated == targets.tolist() and min(margins) >= 0.5
                    protection_pass = (keep["top1_changes"] == 0 and keep["max_logit_drift"] <= 1e-5
                                       and keep["max_abs_nll_change"] <= 2e-5)
                    arm.update(evaluated=True, generated_tokens=generated, actual_margins=margins,
                               target_and_rival_logits=actual_logits, target_passed=target_pass,
                               protection_passed=protection_pass,
                               joint_boundary_passed=target_pass and protection_pass,
                               protection=keep, retention=retention,
                               installation_error_frobenius=float(np.linalg.norm(
                                   installed.astype(np.float64) - parent_rows - update.T)))
                    np.savez_compressed(args.output / f"{name}_{method}_candidate.npz",
                                        update=update, parent_rows=parent_rows, installed_rows=installed,
                                        hidden=h, protection_hidden=p, writable=writable, targets=targets)
                finally:
                    with torch.no_grad():
                        model.embed_out.weight.copy_(parent_head)
                    arm["parent_restored"] = state_digest() == parent_state
                    if not arm["parent_restored"]:
                        raise ValueError("parent state failed restoration")
                arm["model_counts"] = {k: counter[k] - count_before[k] for k in counter}
                arm["wall_seconds"] = time.monotonic() - arm_started
                write_json(args.output / f"{name}_{method}.json", arm)
                if sum(f.stat().st_size for f in args.output.iterdir() if f.is_file()) > 32 * 1024 * 1024:
                    raise ValueError("registered output budget exceeded")
                print(json.dumps({"case": name, "method": method, "joint": arm["joint_boundary_passed"],
                                  "energy": solve["energy"], "retention_nll_change": retention["mean_nll_change"]}),
                      flush=True)
        results["complete"] = True
    except BaseException as error:
        results["error"] = repr(error)
        raise
    finally:
        with torch.no_grad():
            model.embed_out.weight.copy_(parent_head)
        results.update(final_parent_restored=state_digest() == parent_state,
                       model_counts=counter, wall_seconds=time.monotonic() - started,
                       process_cpu_seconds=time.process_time() - cpu_started,
                       max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        results["sources_unchanged"] = all(digest(source / name) == expected
                                           for name, expected in freeze["files"].items())
        write_json(args.output / "RESULTS.json", results)
        inputs.close()
        limits.restore_original_limits()


if __name__ == "__main__":
    main()
