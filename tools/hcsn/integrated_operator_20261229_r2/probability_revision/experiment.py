"""Prospectively frozen probability revision on the exact archived byte pool."""
import argparse
import json
import os
from pathlib import Path
import platform
import resource
import time
import traceback

import numpy as np
import torch

import external
from fit import direct_grid, edit_selected, run_bp
from metrics import Metrics
from model import ROOT
from probability import select_validation
from support import (HERE, LegacyInputs, digest, evaluate, evaluate_logits, external_batches,
                     features, save_field, write_json)


def locked_qualification(path):
    qualification = json.loads(Path(path).read_text())
    if qualification.get("passed") is not True:
        raise ValueError("new mathematical qualification must pass before corpus fitting")
    for name, expected in qualification["source_sha256"].items():
        if digest(HERE/name) != expected:
            raise ValueError("new qualified source changed: "+name)
    return qualification


def baseline(legacy, external_body):
    began = time.perf_counter()
    counts = np.full((256, 256), .1, dtype=np.float64)
    np.add.at(counts, (legacy.x.ravel(), legacy.y.ravel()), 1)
    log_prob = torch.from_numpy(np.log(counts/counts.sum(1, keepdims=True)))
    result = dict(fit_seconds=time.perf_counter()-began, smoothing=.1, target_slots=legacy.y.size)
    for split in ("validation", "test", "external"):
        if split == "external" and external_body is None:
            continue
        began = time.perf_counter()
        metrics = Metrics()
        batches = external_batches(external_body) if split == "external" else legacy.batches(split)
        for x, y in batches:
            metrics.add(log_prob[torch.from_numpy(x)], torch.from_numpy(y))
        result[split] = metrics.result()
        result[split+"_evaluation_seconds"] = time.perf_counter()-began
        if split != "external":
            old = legacy.results["same_pool_bigram"][split]
            for name in ("nll_nats_per_byte", "multiclass_brier", "accuracy"):
                if abs(result[split][name]-old[name]) > 2e-12:
                    raise ArithmeticError("same-pool bigram reproduction failed")
    result["legacy_identity_reproduced"] = True
    return result


def finish_selected(name, seed, field, candidate, details, caches, output, final=None):
    result = dict(arm=name, seed=seed, alpha=candidate["alpha"], ridge=candidate.get("ridge", 0.),
        selection=details, validation=candidate["validation"], completed=False,
        field_parameters=int(field.size), backbone_trainable_parameters=0)
    began = time.perf_counter()
    result["train_selected"] = evaluate(field, caches["train"], result["alpha"], ridge=result["ridge"])
    if final is not None:
        result["train_after_200_updates"] = evaluate(final, caches["train"], result["alpha"], ridge=result["ridge"])
        result["final_checkpoint"] = save_field(output, f"{name}_{seed}_final", final)
    result["train_evaluation_seconds"] = time.perf_counter()-began
    result["checkpoint"] = save_field(output, f"{name}_{seed}_selected", field)
    return result


def execute_seed(seed, legacy, body, output, protocol):
    began_seed = time.perf_counter()
    began = time.perf_counter()
    model, original_direct = legacy.model("direct_projected", seed)
    shared = dict(seed=seed, model_load_seconds=time.perf_counter()-began, features={})
    caches = {}
    for split in ("train", "validation"):
        caches[split], shared["features"][split] = features(model, legacy.batches(split))
    old_field = model.head.weight.detach().numpy().copy()
    fields, candidates, grid = direct_grid(seed, caches, old_field, output, protocol)
    selected, runs = [], []
    selection_failure = []
    for suffix, criterion in (("brier", "multiclass_brier"), ("nll", "nll_nats_per_byte")):
        index = select_validation(candidates, criterion)
        candidate = candidates[index]
        field = fields[candidate["field_index"]]
        details = dict(criterion=criterion, candidate_index=index, optimizer_target_exposures=0,
            candidate_grid_cost_reference="shared direct_grid; charged once in whole pipeline")
        name = "direct_"+suffix+"_selected"
        runs.append(finish_selected(name, seed, field, candidate, details, caches, output))
        selected.append((runs[-1], field))
        try:
            name = "bp_"+suffix+"_selected"
            chosen, final, details = run_bp(seed, criterion, candidate, caches, protocol)
            details.update(criterion=criterion, matched_direct_candidate_index=index,
                hyperparameter_cost_reference="reuses full direct grid; not an independent BP grid search")
            chosen_val = next(row["validation"] for row in details["validation_history"]
                              if row["step"] == details["selected_step"])
            bp_candidate = dict(candidate, validation=chosen_val)
            runs.append(finish_selected(name, seed, chosen, bp_candidate, details, caches, output, final))
            selected.append((runs[-1], chosen))
        except Exception:
            failure = dict(arm=name, seed=seed, completed=False, failure=traceback.format_exc())
            runs.append(failure)
            selection_failure.append(failure)
    for name, old_arm in (("legacy_direct_amplitude_edit", "direct_projected"),
                          ("legacy_mse_amplitude_edit", "bp_mse_head")):
        try:
            state, old_receipt = legacy.state(old_arm, seed)
            edited, candidate, details = edit_selected(state["head.weight"].numpy(), caches, protocol)
            details["legacy_checkpoint_sha256"] = old_receipt["checkpoint_sha256"]
            details["legacy_selected_step"] = old_receipt["selected_step"]
            runs.append(finish_selected(name, seed, edited, candidate, details, caches, output))
            selected.append((runs[-1], edited))
        except Exception:
            failure = dict(arm=name, seed=seed, completed=False, failure=traceback.format_exc())
            runs.append(failure)
            selection_failure.append(failure)
    # All selections are frozen before constructing or scoring the held-out caches.
    write_json(output/f"SELECTIONS_{seed}.json", dict(seed=seed, candidates=candidates, runs=runs,
        selections_frozen_before_heldout=True, failures=selection_failure))
    for split in ("test", "external"):
        if split == "external" and body is None:
            continue
        batches = external_batches(body) if split == "external" else legacy.batches(split)
        caches[split], shared["features"][split] = features(model, batches)
    for row, field in selected:
        try:
            for split in ("test", "external"):
                if split not in caches:
                    continue
                began = time.perf_counter()
                row[split] = evaluate(field, caches[split], row["alpha"], ridge=row["ridge"])
                row[split+"_evaluation_seconds"] = time.perf_counter()-began
            row["completed"] = True
        except Exception:
            row["failure"] = traceback.format_exc()
        write_json(output/f"{row['arm']}_{seed}.json", row)
    objective_comparison = []
    for suffix in ("brier", "nll"):
        direct = next(row for row in runs if row["arm"] == "direct_"+suffix+"_selected")
        bp = next(row for row in runs if row["arm"] == "bp_"+suffix+"_selected")
        if bp.get("completed"):
            optimum = direct["train_selected"]["regularized_raw_objective"]
            comparison = dict(endpoint=suffix, direct_objective=optimum,
                bp_selected_objective=bp["train_selected"]["regularized_raw_objective"],
                bp_final_objective=bp["train_after_200_updates"]["regularized_raw_objective"], bound=1e-9)
            comparison["passed"] = all(optimum <= comparison[name]+1e-9
                for name in ("bp_selected_objective", "bp_final_objective"))
            objective_comparison.append(comparison)
    legacy_comparators = []
    for old_arm in ("direct_projected", "bp_mse_head", "bp_ce_head", "bp_ce_all"):
        began = time.perf_counter()
        old_model, old_receipt = legacy.model(old_arm, seed)
        receipt = dict(arm=old_arm, seed=seed, checkpoint_sha256=old_receipt["checkpoint_sha256"],
            selected_step=old_receipt["selected_step"], model_load_seconds=time.perf_counter()-began,
            original_test=old_receipt["test"], completed=False, features={})
        old_field = old_model.head.weight.detach().numpy()
        old_caches = caches
        if old_arm == "bp_ce_all":
            old_caches = {}
            for split in ("test", "external"):
                if split == "external" and body is None:
                    continue
                batches = external_batches(body) if split == "external" else legacy.batches(split)
                old_caches[split], receipt["features"][split] = features(old_model, batches)
        else:
            for key in ("embedding.weight", "feature_mean", "feature_scale", "rates", "weights"):
                if not torch.equal(old_model.state_dict()[key], model.state_dict()[key]):
                    raise ValueError("legacy frozen backbone differs: "+old_arm+" "+key)
        for split in ("test", "external"):
            if split not in old_caches:
                continue
            began = time.perf_counter()
            receipt[split] = evaluate_logits(old_field, old_caches[split])
            receipt[split+"_evaluation_seconds"] = time.perf_counter()-began
        errors = {key: abs(receipt["test"][key]-old_receipt["test"][key]) for key in
                  ("nll_nats_per_byte", "multiclass_brier", "accuracy", "confidence_ece_15_bins")}
        receipt["legacy_test_reproduction"] = dict(errors=errors, bound=5e-12, passed=max(errors.values()) <= 5e-12)
        receipt["completed"] = receipt["legacy_test_reproduction"]["passed"]
        legacy_comparators.append(receipt)
    shared["cache_bytes"] = sum(row["cache_bytes"] for row in shared["features"].values())
    return dict(seed=seed, runs=runs, direct_grid=dict(grid, candidates=candidates), shared=shared,
        legacy_comparators=legacy_comparators, same_objective_comparison=objective_comparison,
        elapsed_seconds=time.perf_counter()-began_seed,
        completed=len(runs) == 6 and all(row["completed"] for row in runs+legacy_comparators)
                  and len(objective_comparison) == 2 and all(row["passed"] for row in objective_comparison))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("archive", "legacy-results", "alice", "qualification", "output"):
        parser.add_argument("--"+name, required=True)
    parser.add_argument("--external")
    parser.add_argument("--external-manifest")
    args = parser.parse_args()
    started = time.perf_counter()
    qualification = locked_qualification(args.qualification)
    protocol = json.loads((HERE/"PROTOCOL.json").read_text())
    output = Path(args.output).resolve()
    if output == ROOT or ROOT in output.parents or output.exists():
        raise ValueError("fresh private output outside repository required")
    output.mkdir(parents=True)
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    began = time.perf_counter()
    legacy = LegacyInputs(args.archive, args.legacy_results, args.alice, protocol)
    input_seconds = time.perf_counter()-began
    body, manifest = (external.load(args.external, args.external_manifest) if args.external else (None, None))
    result = dict(schema="hepta.hx-theta-probability-readout.results.v1", protocol=protocol,
        qualification_sha256=digest(args.qualification), qualification_passed=qualification["passed"],
        own_source_sha256={path.name: digest(path) for path in sorted(HERE.iterdir())
                           if path.suffix == ".py" or path.name == "PROTOCOL.json"},
        source=legacy.source, external_source=manifest, train_pool=legacy.results["train_pool"],
        legacy_archive_sha256=digest(args.archive), legacy_results_sha256=digest(args.legacy_results),
        input_verification_seconds=input_seconds, seeds=[], completed=False,
        environment=dict(python=platform.python_version(), numpy=np.__version__, torch=torch.__version__,
            torch_threads=torch.get_num_threads(), device="cpu", platform=platform.platform(),
            blas_environment={k:os.environ.get(k) for k in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS")}))
    for seed in protocol["legacy"]["seeds"]:
        try:
            seed_result = execute_seed(seed, legacy, body, output, protocol)
        except Exception:
            seed_result = dict(seed=seed, completed=False, failure=traceback.format_exc())
        result["seeds"].append(seed_result)
        write_json(output/"AGGREGATE.partial.json", result)
        print(json.dumps(dict(event="seed_completed", seed=seed, completed=seed_result["completed"])), flush=True)
    result["same_pool_bigram"] = baseline(legacy, body)
    result["completed"] = len(result["seeds"]) == 2 and all(row["completed"] for row in result["seeds"])
    result["whole_process_body_seconds"] = time.perf_counter()-started
    result["peak_rss_kib_linux"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    result["limitations"] = [
        "Motivated revision after observing stage1; Alice test is not a new blind holdout.",
        "The fixed external book is only a distribution diagnostic; it never selects parameters.",
        "Raw proper-loss optimality does not guarantee NLL or language-semantic optimality.",
        "All new heads share one fixed financial boundary, neural backbone and train-only normalization.",
        "Amplitude editing is an algebraic coordinate correction, not semantic knowledge injection.",
        "BP hyperparameters reuse the direct validation grid; fitting-only and full-pipeline costs differ.",
        "Whole body cost includes shared features, candidates and legacy external comparators; no endpoint-total speed claim."]
    write_json(output/"AGGREGATE.json", result)
    print(json.dumps(dict(event="completed", completed=result["completed"],
                         seconds=result["whole_process_body_seconds"])), flush=True)
    if not result["completed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
