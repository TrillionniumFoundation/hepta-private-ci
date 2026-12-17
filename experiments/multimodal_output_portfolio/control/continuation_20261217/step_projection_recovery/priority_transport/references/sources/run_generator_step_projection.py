#!/usr/bin/env python3
"""Prospective three-arm generator training; all code bound by source manifest."""
import argparse
import hashlib
import importlib.util
import json
import os
import random
import sys
import time
import traceback
from pathlib import Path
from types import SimpleNamespace

os.environ["CUBLAS_WORKSPACE_CONFIG"] = ":4096:8"
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_sources(args):
    manifest_path = Path(args.source_manifest).resolve()
    if sha(manifest_path) != args.source_manifest_sha256:
        raise ValueError("source manifest SHA mismatch")
    manifest = json.loads(manifest_path.read_text())
    expected_roles = {"runner", "contract", "base", "helper", "projection", "train", "preflight", "protocol"}
    if set(manifest["sources"]) != expected_roles:
        raise ValueError("source role mismatch")
    modules, paths = {}, {}
    for role, entry in manifest["sources"].items():
        if Path(entry["file"]).name != entry["file"]:
            raise ValueError("source entry must be a local basename")
        p = manifest_path.parent / entry["file"]
        if sha(p) != entry["sha256"] or p.stat().st_size != entry["bytes"]:
            raise ValueError("source binding mismatch: " + role)
        paths[role] = p
    if paths["runner"].resolve() != Path(__file__).resolve():
        raise ValueError("manifest points to a different runner")
    for role in ("contract", "base", "helper", "projection", "train", "preflight"):
        spec = importlib.util.spec_from_file_location("projection_v1_" + role, paths[role])
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        modules[role] = module
    c = modules["contract"]
    if sha(paths["base"]) != c.BASE_SHA or sha(paths["helper"]) != c.REPAIR_SHA:
        raise ValueError("legacy source constants disagree with manifest")
    return modules, manifest, paths


def enriched_summary(h, values):
    result = h.summary(values)
    if "aux_factor_correct" in values:
        aux_c = values["aux_factor_correct"][:, 2].astype(bool)
        media_c = values["modality_factor_correct"][:, :, 2]
        result.update(auxiliary_c_correct_requests=int(aux_c.sum()),
                      media_c_given_auxiliary_c_correct=media_c[aux_c].mean(0).tolist() if aux_c.any() else None,
                      media_c_given_auxiliary_c_incorrect=media_c[~aux_c].mean(0).tolist() if (~aux_c).any() else None,
                      auxiliary_minus_media_c_accuracy=(aux_c[:, None].astype(float) - media_c).mean(0).tolist())
    return result


def decode_saved(h, raw, prefix, dictionary_values, device):
    tokens, templates, factors = dictionary_values
    predictions = [torch.from_numpy(raw[prefix + f"__prediction_{m}"]).to(device) for m in range(4)]
    truth = torch.from_numpy(raw[prefix + "__factors"]).to(device)
    logits = torch.from_numpy(raw[prefix + "__aux_logits"]).to(device)
    scores = h.semantic_scores(predictions, tokens, templates)
    ids = scores.argmin(-1)
    true_id = 16 * truth[:, 0] + 4 * truth[:, 1] + truth[:, 2]
    correct = ids == true_id[:, None]
    values = {"semantic_scores": scores, "decoded_ids": ids, "decoded_factors": factors[ids],
              "modality_correct": correct, "modality_factor_correct": factors[ids] == truth[:, None],
              "all4correct": correct.all(1), "all4agree": (ids == ids[:, :1]).all(1),
              "aux_factor_correct": logits.argmax(-1) == truth,
              "aux_all3correct": (logits.argmax(-1) == truth).all(1),
              "aux_ce": F.cross_entropy(logits.reshape(-1, 4), truth.reshape(-1), reduction="none").reshape(-1, 3).mean(1)}
    out = {k: h.asarray(v) for k, v in values.items()}
    out.update(losses=raw[prefix + "__losses"], utility=raw[prefix + "__utility"],
               aux_logits=raw[prefix + "__aux_logits"])
    return out



def finalize_artifacts(result, output, started, cpu_started, max_seconds, request_id, helper,
                       clock=time.perf_counter):
    """Include artifact hashing in the cooperative cap and audit the final writes."""
    finalization_started = clock()
    scientific_complete = bool(result["complete"])
    result["complete"] = False
    files = [p for p in sorted(output.iterdir()) if p.is_file()
             and p.name not in {"result.json", "artifact-manifest.json"} and p.suffix != ".tmp"]
    members = []
    for path in files:
        if clock() - started > max_seconds:
            break
        members.append({"path": path.name, "bytes": path.stat().st_size, "sha256": sha(path)})
    result["unhashed_artifact_names"] = [p.name for p in files[len(members):]]
    elapsed = clock() - started
    expired = elapsed > max_seconds or bool(result["unhashed_artifact_names"])
    if expired:
        result["failure"] = {"type": "FinalizationTimeout",
                             "message": "source cap reached during artifact finalization",
                             "previous_failure": result.get("failure")}
    result["complete"] = scientific_complete and not expired
    result["source_elapsed_seconds"] = elapsed
    result["finalization_elapsed_seconds"] = clock() - finalization_started

    def emit():
        result["cpu_process_seconds"] = time.process_time() - cpu_started
        helper.save(output / "result.json", result)
        result_path = output / "result.json"
        manifest = {"complete": result["complete"], "request_id": request_id,
                    "unhashed_artifact_names": result["unhashed_artifact_names"],
                    "files": members + [{"path": "result.json", "bytes": result_path.stat().st_size,
                                          "sha256": sha(result_path)}]}
        helper.save(output / "artifact-manifest.json", manifest)

    emit()
    observed = clock() - started
    if observed > max_seconds:
        result["complete"] = False
        result["source_elapsed_seconds"] = observed
        result["finalization_elapsed_seconds"] = clock() - finalization_started
        if not expired:
            result["failure"] = {"type": "FinalizationTimeout",
                                 "message": "source cap reached during final result/manifest writes",
                                 "previous_failure": result.get("failure")}
        # Cleanup rewrites keep result and manifest mutually consistent. It is
        # reported as over-budget failed work, never as a successful capped run.
        emit()
    return clock() - started

def main(args):
    modules, manifest, source_paths = load_sources(args)
    c, h, b, s = (modules[name] for name in ("contract", "helper", "base", "projection"))
    output, original = Path(args.output).resolve(), Path(args.base_results).resolve()
    if output == original or output.is_relative_to(original) or original.is_relative_to(output):
        raise ValueError("output overlaps original inputs")
    if output.exists() and any(output.iterdir()):
        raise ValueError("output must be empty or absent")
    output.mkdir(parents=True, exist_ok=True)
    started, cpu_started = time.perf_counter(), time.process_time()
    result = {"protocol": "generator-step-projection-v1", "complete": False, "runs": [],
              "original_baselines": {}, "data_artifacts": {}, "events": [],
              "test_generated": False, "ood_generated": False, "heldout_splits_generated": [],
              "test_evaluated": False,
              "known_support_fresh_sample_ood": True, "critic_reused": False,
              "dictionary_used_for_generation": False, "old_heldout_arrays_opened": False,
              "config": vars(args), "sources": manifest,
              "source_manifest_sha256": args.source_manifest_sha256,
              "contract": c.contract(), "contract_sha256": c.canonical_hash(c.contract())}
    ctx = SimpleNamespace(c=c, h=h, b=b, s=s, result=result, output=output, meters=[])
    device, science_started = None, None

    def guard():
        if time.perf_counter() - started > args.max_seconds:
            raise TimeoutError("cooperative source time cap reached")

    def event(name, **extra):
        result["events"].append({"name": name, "seconds": time.perf_counter() - started, **extra})

    def data(name):
        guard()
        xs, ys = b.dataset(*c.SPLITS[name], device)
        if name in ("test", "ood"):
            result[name + "_generated"] = True
            result["heldout_splits_generated"].append(name)
            event("heldout_data_constructed", split=name)
        truth = ys[0].reshape(-1, 4, 8).argmax(-1)[:, :3]
        if not bool(((((truth[:, 0] == 3) & (truth[:, 1] == 3))) == c.SPLITS[name][2]).all()):
            raise AssertionError("data support mismatch")
        values = {"factors": h.asarray(truth)}
        values.update({f"input_{m}": h.asarray(v) for m, v in enumerate(xs)})
        values.update({f"target_{m}": h.asarray(v) for m, v in enumerate(ys)})
        path = output / f"data_{name}.npz"
        np.savez_compressed(path, **values)
        result["data_artifacts"][name] = h.file_record(path)
        event("data_generated", split=name)
        return xs, ys, truth

    def model_from_base(seed, mode):
        payload = torch.load(original / f"checkpoint_{seed}_{mode}.pt", map_location="cpu", weights_only=True)
        if payload["width"] != 12 or payload["mode"] != mode:
            raise ValueError("base checkpoint identity mismatch")
        model = b.Generator(12, mode).to(device)
        model.load_state_dict(payload["generator"], strict=True)
        if sum(p.numel() for p in model.parameters()) != 11512:
            raise AssertionError("base generator parameter count mismatch")
        if not all(bool(torch.isfinite(p).all()) for p in model.parameters()):
            raise ArithmeticError("nonfinite base checkpoint")
        return model

    def auxiliary(seed):
        random.seed(c.aux_seed(seed))
        np.random.seed(c.aux_seed(seed))
        torch.manual_seed(c.aux_seed(seed))
        torch.cuda.manual_seed_all(c.aux_seed(seed))
        return nn.Linear(12, 12).to(device)

    def evaluate(model, aux, dataset, dictionary_values, label):
        guard()
        meter = h.ReachableMeter(generator=model, **({"auxiliary": aux} if aux is not None else {}))
        ctx.meters.append(meter)
        b.sync(device)
        tick, cpu_tick = time.perf_counter(), time.process_time()
        with torch.no_grad():
            values = h.evidence(b, model, aux, dataset, dictionary_values, c, guard)
        b.sync(device)
        log = {"label": label, "seconds": time.perf_counter() - tick,
               "cpu_process_seconds": time.process_time() - cpu_tick, **meter.report()}
        meter.remove()
        expected = len(dataset[0][0]) * (10512 if aux is not None else 10368)
        if meter.forward != expected or meter.backward != 0 or meter.train_forward != 0:
            raise AssertionError("evaluation forward ledger mismatch")
        return values, log

    try:
        if not 0 < args.max_seconds <= 480:
            raise ValueError("source cap must be in (0,480]")
        if not torch.cuda.is_available():
            raise RuntimeError("actual T4 required; no CPU fallback")
        device = ctx.device = torch.device("cuda")
        torch.set_num_threads(1)
        torch.use_deterministic_algorithms(True)
        torch.backends.cuda.matmul.allow_tf32 = False
        torch.backends.cudnn.allow_tf32 = False
        torch.backends.cudnn.benchmark = False
        torch.backends.cudnn.deterministic = True
        torch.cuda.reset_peak_memory_stats(device)
        result["runtime"] = {"torch": torch.__version__, "numpy": np.__version__, "python": sys.version,
                             "device": torch.cuda.get_device_name(device), "cuda": torch.version.cuda,
                             "threads": torch.get_num_threads(), "tf32": False,
                             "deterministic": torch.are_deterministic_algorithms_enabled(), "dtype": "float32"}
        if "T4" not in result["runtime"]["device"]:
            raise RuntimeError("frozen contract requires actual T4")
        result["bindings"] = h.bind_inputs(original, c)
        preflight = modules["preflight"].run(b, h, c, s, device)
        preflight_path = output / "engineering_preflight.json"
        h.save(preflight_path, preflight)
        result["engineering_preflight"] = h.file_record(preflight_path)
        if not preflight["complete"]:
            raise AssertionError("engineering preflight incomplete")
        event("engineering_preflight_complete")
        science_started = time.perf_counter()
        ctx.guard, ctx.load_model, ctx.new_auxiliary = guard, model_from_base, auxiliary
        ctx.train, selection = data("train"), data("select")
        ctx.permutations = {seed: [np.random.default_rng(c.shuffle_seed(seed, epoch)).permutation(4096)
                                   for epoch in range(1, c.EPOCHS + 1)] for seed in c.BASE_SEEDS}
        permutation_path = output / "shuffle_permutations.npz"
        np.savez_compressed(permutation_path, **{f"seed_{seed}": np.stack(v) for seed, v in ctx.permutations.items()})
        result["permutations"] = h.file_record(permutation_path)
        for seed in c.BASE_SEEDS:
            for mode in c.MODES:
                for arm in c.ARMS:
                    event("training_started", seed=seed, mode=mode, arm=arm)
                    modules["train"].train_one(ctx, seed, mode, arm)
                    event("training_finished", seed=seed, mode=mode, arm=arm)
                    h.save(output / "result.json", result)
        if len(result["runs"]) != 18 or not all(row["complete"] for row in result["runs"]):
            raise AssertionError("whole cohort incomplete")
        event("all_training_complete")
        dictionary_values = h.dictionary(device)
        template_path = output / "semantic_templates.npz"
        np.savez_compressed(template_path, tokens=h.asarray(dictionary_values[0]), factors=h.asarray(dictionary_values[2]),
                            **{f"template_{m}": h.asarray(v) for m, v in enumerate(dictionary_values[1])})
        result["semantic_templates"] = h.file_record(template_path)
        event("measurement_dictionary_created_after_all_training")
        for dataset in (ctx.train, selection):
            ids = 16 * dataset[2][:, 0] + 4 * dataset[2][:, 1] + dataset[2][:, 2]
            if not all(torch.equal(target, dictionary_values[1][m][ids]) for m, target in enumerate(dataset[1])):
                raise AssertionError("measurement template law differs from data targets")
        result["finite_step_diagnostics"] = {}
        for record in result["runs"]:
            guard()
            key, finite_rows, decoded = record["key"], [], {}
            raw_path = output / record["finite_step_raw"]["file"]
            if sha(raw_path) != record["finite_step_raw"]["sha256"]:
                raise ValueError("finite-step raw evidence changed")
            with np.load(raw_path, allow_pickle=False) as raw, torch.no_grad():
                for step in c.DIAGNOSTIC_STEPS:
                    prefix = f"s{step:04d}"
                    summaries = {}
                    for kind in ("before", "primary", "mixed", "projected"):
                        label = prefix + "_" + kind
                        values = decode_saved(h, raw, label, dictionary_values, device)
                        summaries[kind] = enriched_summary(h, values)
                        decoded.update({label + "__" + k: v for k, v in values.items()})
                    deltas = {}
                    for left, right in (("primary", "before"), ("mixed", "before"),
                                        ("projected", "before"), ("mixed", "primary"),
                                        ("projected", "primary"), ("projected", "mixed")):
                        deltas[left + "_minus_" + right] = {
                            "native_loss": summaries[right]["utility"] - summaries[left]["utility"],
                            "all4correct": summaries[left]["all4correct"] - summaries[right]["all4correct"]}
                    finite_rows.append({"step": step, "candidates": summaries, "deltas": deltas})
            path = output / f"finite_step_decoded_{key}.npz"
            np.savez_compressed(path, **decoded)
            result["finite_step_diagnostics"][key] = {"rows": finite_rows, "evidence": h.file_record(path)}
        event("finite_step_outputs_decoded_without_new_neural_forward")
        frozen_choices, initial_reference = [], {}
        for record in result["runs"]:
            guard()
            key = record["key"]
            weight_path = output / record["weights"]["file"]
            if sha(weight_path) != record["weights"]["sha256"]:
                raise ValueError("trained weights changed before selection")
            payload = torch.load(weight_path, map_location="cpu", weights_only=True)
            model = b.Generator(12, record["mode"]).to(device).eval()
            aux = nn.Linear(12, 12).to(device).eval()
            candidates, raw = [], {}
            for epoch in c.CANDIDATES:
                state = payload["candidates"][str(epoch)]
                model.load_state_dict(state["generator"], strict=True)
                aux.load_state_dict(state["auxiliary"], strict=True)
                if h.state_hash(model.state_dict()) != state["generator_sha256"] or h.state_hash(aux.state_dict()) != state["auxiliary_sha256"]:
                    raise ValueError("candidate state hash mismatch")
                values, timing = evaluate(model, aux, selection, dictionary_values, f"select_{key}_{epoch}")
                summary = enriched_summary(h, values)
                candidates.append({"epoch": epoch, "summary": summary, "execution": timing,
                                   "generator_sha256": state["generator_sha256"],
                                   "auxiliary_sha256": state["auxiliary_sha256"]})
                raw.update({f"epoch_{epoch}__" + k: v for k, v in values.items()})
                if epoch == 0:
                    identity = (record["seed"], record["mode"])
                    hashes = {k: h.ndarray_hash(values[k]) for k in ("root_z", "aux_logits", "prediction_0",
                                                                    "prediction_1", "prediction_2", "prediction_3")}
                    if identity in initial_reference and initial_reference[identity] != hashes:
                        raise AssertionError("arms did not start at identical outputs")
                    initial_reference[identity] = hashes
            chosen = max(candidates, key=lambda row: (row["summary"]["utility"], -row["epoch"]))
            path = output / f"selection_{key}.npz"
            np.savez_compressed(path, **raw)
            record.update(selection_complete=True, selected_epoch=chosen["epoch"],
                          selection_candidates=candidates, selection_evidence=h.file_record(path))
            frozen_choices.append({"key": key, "epoch": chosen["epoch"],
                                   "scores": [{"epoch": row["epoch"], "utility": row["summary"]["utility"]}
                                              for row in candidates],
                                   "generator_sha256": chosen["generator_sha256"],
                                   "auxiliary_sha256": chosen["auxiliary_sha256"],
                                   "weights_sha256": record["weights"]["sha256"]})
            h.save(output / "result.json", result)
        if len(frozen_choices) != 18 or not all(row["selection_complete"] for row in result["runs"]):
            raise AssertionError("whole-cohort selection incomplete")
        freeze_path = output / "selection_freeze.json"
        h.save(freeze_path, {"choices": frozen_choices, "all_training_complete": True,
                             "test_or_ood_generated": False, "contract_sha256": result["contract_sha256"],
                             "source_manifest_sha256": args.source_manifest_sha256})
        result["selection_freeze"] = h.file_record(freeze_path)
        event("selection_frozen", sha256=result["selection_freeze"]["sha256"])
        heldouts = {name: data(name) for name in ("test", "ood")}
        vectors = {}
        for seed in c.BASE_SEEDS:
            for mode in c.MODES:
                model = model_from_base(seed, mode).eval()
                key = f"{seed}_{mode}"
                result["original_baselines"][key] = {}
                for split, dataset in heldouts.items():
                    values, timing = evaluate(model, None, dataset, dictionary_values, f"baseline_{key}_{split}")
                    path = output / f"baseline_{key}_{split}.npz"
                    np.savez_compressed(path, **values)
                    result["original_baselines"][key][split] = {"summary": enriched_summary(h, values),
                                                               "execution": timing, "evidence": h.file_record(path)}
        for record in result["runs"]:
            guard()
            key = record["key"]
            weight_path = output / record["weights"]["file"]
            if sha(weight_path) != record["weights"]["sha256"]:
                raise ValueError("trained weights changed after selection")
            payload = torch.load(weight_path, map_location="cpu", weights_only=True)
            state = payload["candidates"][str(record["selected_epoch"])]
            model = b.Generator(12, record["mode"]).to(device).eval()
            aux = nn.Linear(12, 12).to(device).eval()
            model.load_state_dict(state["generator"], strict=True)
            aux.load_state_dict(state["auxiliary"], strict=True)
            record["evaluation"] = {}
            for split, dataset in heldouts.items():
                values, timing = evaluate(model, aux, dataset, dictionary_values, f"heldout_{key}_{split}")
                path = output / f"heldout_{key}_{split}.npz"
                np.savez_compressed(path, **values)
                record["evaluation"][split] = {"summary": enriched_summary(h, values),
                                                "execution": timing, "evidence": h.file_record(path)}
                vectors[(record["seed"], record["mode"], record["arm"], split)] = {
                    k: values[k] for k in ("utility", "all4correct", "all4agree", "modality_correct",
                                          "modality_factor_correct", "aux_factor_correct")}
            h.save(output / "result.json", result)
        if sha(freeze_path) != result["selection_freeze"]["sha256"]:
            raise AssertionError("selection freeze changed after heldout")
        result["test_evaluated"] = True
        paired, rows = {}, []
        for seed in c.BASE_SEEDS:
            for mode in c.MODES:
                for split in heldouts:
                    for left, right in (("factor", "native"), ("factor_projected", "factor"), ("factor_projected", "native")):
                        row = {"seed": seed, "mode": mode, "split": split, "contrast": left + "_minus_" + right}
                        label = f"{seed}_{mode}_{split}_{row['contrast']}"
                        for name in vectors[(seed, mode, left, split)]:
                            delta = vectors[(seed, mode, left, split)][name].astype("float64") - vectors[(seed, mode, right, split)][name].astype("float64")
                            paired[label + "__" + name] = delta
                            value = delta.mean(0)
                            row[name + "_delta"] = float(value) if np.ndim(value) == 0 else value.tolist()
                        rows.append(row)
        path = output / "paired_deltas.npz"
        np.savez_compressed(path, **paired)
        result["paired_deltas"] = h.file_record(path)
        result["paired_contrasts"] = rows
        updates = sum(row["actual_updates"] for row in result["runs"])
        actual = {"training_forward_dense_macs": sum(m.train_forward for m in ctx.meters),
                  "training_backward_dense_macs": sum(m.backward for m in ctx.meters),
                  "all_forward_dense_macs": sum(m.forward for m in ctx.meters),
                  "all_forward_backward_dense_macs": sum(m.forward + m.backward for m in ctx.meters),
                  "all_linear_calls": sum(m.calls for m in ctx.meters),
                  "actual_model_updates": updates,
                  "shadow_adamw_steps": sum(row["shadow_adamw_steps"] for row in result["runs"]),
                  "shadow_parameter_update_entries": 2 * updates * c.TRAINABLE_PARAMETERS,
                  "actual_parameter_assignment_entries": updates * c.TRAINABLE_PARAMETERS,
                  "projection_vectors": updates, "projection_dimension": c.TRAINABLE_PARAMETERS,
                  "runs": len(result["runs"]), "steps_per_run": 320}
        if any(value != c.planned_cost()[name] for name, value in actual.items()):
            raise AssertionError("whole-cohort actual work disagrees with frozen ledger")
        result.update(actual_cost=actual, planned_cost=c.planned_cost())
        guard()
        result["complete"] = True
    except Exception as exc:
        result["failure"] = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
    finally:
        for meter in ctx.meters:
            meter.remove()
        if device is not None:
            b.sync(device)
            result["peak_cuda_allocated_bytes"] = torch.cuda.max_memory_allocated(device)
            result["peak_cuda_reserved_bytes"] = torch.cuda.max_memory_reserved(device)
        result.update(source_elapsed_seconds=time.perf_counter() - started,
                      cpu_process_seconds=time.process_time() - cpu_started,
                      scientific_elapsed_seconds=None if science_started is None else time.perf_counter() - science_started,
                      all_executed_hook_cost={"forward_dense_macs": sum(m.forward for m in ctx.meters),
                                              "backward_dense_macs": sum(m.backward for m in ctx.meters),
                                              "linear_calls": sum(m.calls for m in ctx.meters)})
        completion_elapsed = finalize_artifacts(result, output, started, cpu_started,
                                                args.max_seconds, args.request_id, h)
    print(json.dumps({"complete": result["complete"], "runs": len(result["runs"]),
                      "test_evaluated": result["test_evaluated"], "output": str(output),
                      "source_completion_observed_seconds": completion_elapsed}))
    return 0 if result["complete"] else 4


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-results", required=True)
    parser.add_argument("--source-manifest", required=True)
    parser.add_argument("--source-manifest-sha256", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--request-id", default="ndu-generator-step-projection-20261215-v1")
    parser.add_argument("--max-seconds", type=float, default=480)
    raise SystemExit(main(parser.parse_args()))
