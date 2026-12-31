"""One frozen four-seed diagnostic; all identity gates precede every fit."""
import os
for _name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_name] = "2"

import argparse
import contextlib
import hashlib
import io
import json
from pathlib import Path
import platform
import sys
import time
import traceback

import numpy as np

from execution_budget import MAX_FINAL, MIB, WorkBudget, write_json
from input_gate import inspect_inputs
from quadratic_readout import QuadraticStatistics
from replay_identity import IdentityFailure, frozen_state, load_original_modules
from replay_identity import preflight_seed, require, same_array, score_head

SEEDS = (2941, 2942, 2943, 2944)


def file_receipt(path):
    raw = path.read_bytes()
    require(len(raw) <= 4 * MIB, "provider artifact per-file size", len(raw), 4 * MIB)
    return dict(file=path.name, bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def preflights_ready(contexts):
    require(tuple(context["seed"] for context in contexts) == SEEDS, "all four original seeds before fit")
    require(all(context["receipt"]["status"] == "passed" for context in contexts),
            "all original identity preflights before fit")


def save_paired(path, affine_rows, quadratic_rows):
    old, old_raw = affine_rows
    new, new_raw = quadratic_rows
    require(len(old) == len(new) == 53, "paired validation block count")
    require(all(np.array_equal(a[0], b[0]) for a, b in zip(old, new)), "paired validation target order")
    values = {"target": np.concatenate([row[0] for row in old]),
              "chunk_lengths": np.array([len(row[0]) for row in old], dtype=np.int64)}
    for name, rows, raw in (("affine", old, old_raw), ("quadratic", new, new_raw)):
        values[name + "_predicted"] = np.concatenate([row[1] for row in rows])
        values[name + "_brier"] = np.concatenate([row[2] for row in rows])
        values[name + "_nll"] = np.concatenate([row[3] for row in rows])
        values[name + "_raw_loss"] = np.concatenate(raw)
        values[name + "_correct"] = (values[name + "_predicted"] == values["target"]).astype(np.uint8)
    require(values["target"].shape == (26149,), "paired validation exact target coverage")
    np.savez_compressed(path, **values)
    return file_receipt(path)


def fit_one(context, modules, budget, output, result, persist):
    seed, pin = context["seed"], context["pin"]
    prefix = f"seed_{seed}/quadratic"
    def state(phase):
        result["states"].append(frozen_state(context["model"], pin, modules["runner"], prefix + " " + phase))
    state("before")
    persist("moments")
    started = time.perf_counter()
    statistics = QuadraticStatistics(context["original_statistics"])
    require(same_array(statistics.mean_h, context["affine"].mean)
            and same_array(statistics.scale_h, context["affine"].scale), "identical affine feature scaling")
    for hidden, labels in context["train"]:
        budget.check(prefix + "/moments")
        statistics.add(hidden, labels)
    result["phases"]["quadratic_moment_seconds"] = time.perf_counter() - started
    state("moments")
    budget.check(prefix + "/single-fit")
    result["fit_attempts"] = 1
    persist("single-fit-entered")
    started = time.perf_counter()
    model = statistics.fit(context["affine"].weight)
    result["phases"]["normalization_spectrum_and_single_solve_seconds"] = time.perf_counter() - started
    result["fit"] = model.diagnostics
    state("fit")
    persist("single-fit-returned")
    require(same_array(model.label_mean, context["affine"].label_mean), "identical unpenalized label mean")
    del statistics
    train, _ = score_head(model, context["train"], 51200, modules["ridge"], budget,
                         prefix + "/train-score", retain=False)
    result["quadratic_train"] = train
    state("train scoring")
    persist("train-scored")
    validation, rows = score_head(model, context["validation"], 26149, modules["ridge"], budget,
                                  prefix + "/validation-score", retain=True)
    result["quadratic_validation"] = validation
    state("validation scoring")
    persist("validation-scored")
    require(abs(train["raw_squared_loss"] - model.diagnostics["raw_training_loss_from_moments"]) <= 1e-8,
            "direct versus moment training loss", train["raw_squared_loss"],
            model.diagnostics["raw_training_loss_from_moments"])
    result["quadratic_train"], result["quadratic_validation"] = train, validation
    result["affine_train"] = context["receipt"]["affine_train"]
    result["affine_validation"] = context["receipt"]["affine_validation"]
    delta = validation["brier_per_target"] - result["affine_validation"]["brier_per_target"]
    result["primary_quadratic_minus_affine_validation_brier"] = delta
    result["primary_numeric_band"] = ("within_fixed_1e-8_band" if abs(delta) <= 1e-8 else
                                     "quadratic_lower" if delta < 0 else "quadratic_higher")
    reference = pin["existing_affine_numeric_reference"]["raw_affine_retained_subspace_residual"]
    result["raw_train_minus_retained_affine_numeric_residual"] = train["raw_squared_loss"] - reference
    result["retained_affine_reference_is_formal_bound"] = False
    budget.check(prefix + "/save")
    started = time.perf_counter()
    moments_path = output / f"quadratic_{seed}_moments.npz"
    readout_path = output / f"quadratic_{seed}_readout.npz"
    np.savez_compressed(moments_path, gram=model.gram, cross=model.cross)
    np.savez_compressed(readout_path, mean_h=model.mean_h, scale_h=model.scale_h,
                        mean_q=model.mean_q, scale_q=model.scale_q, label_mean=model.label_mean,
                        weight=model.weight, regularizer=np.array(1e-6))
    result["artifacts"] = [file_receipt(moments_path), file_receipt(readout_path),
        save_paired(output / f"quadratic_{seed}_validation.npz", context["affine_validation_rows"], rows)]
    result["phases"]["artifact_write_and_hash_seconds"] = time.perf_counter() - started
    state("artifacts")
    result["status"] = "complete"
    budget.check(prefix + "/complete")
    persist("complete")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True, type=Path)
    parser.add_argument("--inputs", required=True, type=Path)
    parser.add_argument("--work", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--started-monotonic", required=True, type=float)
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    result = dict(schema="hepta.quadratic-four-seed-diagnostic.v1", status="in_progress", seeds=list(SEEDS),
                  encoder_training=False, new_test_evaluation=False, new_hyperparameter_selection=False,
                  selection=False, runs=[], quadratic_fit_attempts=0, complete_four_seed_comparison=False)
    budget = WorkBudget(args.work, args.output, args.started_monotonic)
    try:
        require(sys.platform == "linux", "Linux supervisor/RSS accounting required")
        require(0 <= time.monotonic() - args.started_monotonic < 570, "same-clock bounded stage start")
        budget.check("input-file-identity")
        started = time.perf_counter()
        gate = inspect_inputs(args.repo, args.inputs, here / "INPUT_REQUIREMENTS.json", here / "PROTOCOL.json")
        result["file_gate"] = gate
        result["file_gate_seconds"] = time.perf_counter() - started
        require(gate["matched_files"] == gate["required_files"] == 28, "all 28 original file pins", gate["matched_files"], 28)
        import torch
        from threadpoolctl import threadpool_info
        torch.set_num_threads(2)
        torch.set_num_interop_threads(1)
        torch.use_deterministic_algorithms(True)
        torch.set_grad_enabled(False)
        require(torch.get_default_dtype() == torch.float32, "original default tensor dtype")
        modules = load_original_modules(args.repo)
        pools = threadpool_info()
        blas = [pool for pool in pools if pool.get("user_api") == "blas"]
        require(blas and all(pool.get("num_threads") == 2 for pool in blas), "actual BLAS threads equal two", blas)
        require(torch.get_num_threads() == 2 and torch.get_num_interop_threads() == 1,
                "actual Torch thread configuration")
        config = io.StringIO()
        with contextlib.redirect_stdout(config):
            np.show_config()
        result["environment"] = dict(python=platform.python_version(), python_executable=sys.executable,
            torch=torch.__version__, numpy=np.__version__, platform=platform.platform(), device="cpu",
            affinity=sorted(os.sched_getaffinity(0)), nice=os.nice(0), threadpools=pools,
            torch_threads=torch.get_num_threads(), torch_interop_threads=torch.get_num_interop_threads(),
            torch_deterministic_algorithms=torch.are_deterministic_algorithms_enabled(),
            grad_enabled=torch.is_grad_enabled(), numpy_configuration=config.getvalue())
        requirements = json.loads((here / "INPUT_REQUIREMENTS.json").read_bytes())
        require(tuple(pin["seed"] for pin in requirements["seeds"]) == SEEDS, "fixed seed order")
        started = time.perf_counter()
        chapters, manifest = modules["corpus"].load_book(args.inputs / "private_data/pg11.txt",
                                                        modules["runner"].SOURCE_SHA)
        chapters = {i: chapters[i] for i in range(1, 11)}
        validation = list(modules["corpus"].evaluation_batches(chapters, (9, 10), 8, 64))
        require(len(validation) == 53 and sum(y.size for _, y in validation) == 26149,
                "original validation chunking and coverage")
        result["source_parse_seconds"] = time.perf_counter() - started
        result["source"] = {k: manifest[k] for k in ("original_bytes", "original_sha256", "normalization", "tokenizer")}
        result["source"]["passed_chapters_to_diagnostic"] = list(chapters)
        contexts = [preflight_seed(args.inputs, pin, chapters, validation, modules, budget)
                    for pin in requirements["seeds"]]
        preflights_ready(contexts)
        preflight = dict(schema="hepta.quadratic-all-seed-preflight.v1", status="passed",
                         all_four_passed_before_any_quadratic_fit=True, quadratic_fit_attempts=0,
                         environment=result["environment"], file_gate=gate,
                         seeds=budget.seed_receipts, resources=budget.summary())
        result["preflight_receipt"] = write_json(args.output / "quadratic_PREFLIGHT.json", preflight, exclusive=True)
        for context in contexts:
            preflights_ready(contexts)
            run = dict(seed=context["seed"], status="in_progress", phases={}, states=[], fit_attempts=0)
            result["runs"].append(run)
            def persist(phase):
                run["phase"] = phase
                result["quadratic_fit_attempts"] = sum(r["fit_attempts"] for r in result["runs"])
                write_json(args.output / f"quadratic_{run['seed']}_STATUS.json", run)
                write_json(args.output / "quadratic_RESULTS.json", result)
            fit_one(context, modules, budget, args.output, run, persist)
        result["final_states"] = [frozen_state(c["model"], c["pin"], modules["runner"], "all fits complete")
                                  for c in contexts]
        differences = np.array([r["primary_quadratic_minus_affine_validation_brier"] for r in result["runs"]])
        result["primary_summary"] = dict(values=differences.tolist(), mean=float(differences.mean()),
            median=float(np.median(differences)), minimum=float(differences.min()), maximum=float(differences.max()),
            confirmatory_p_value=None, independent_corpus_claimed=False)
        budget.check("final-complete")
        total = sum(p.stat().st_size for p in args.output.glob("quadratic_*.*") if p.is_file())
        require(total <= MAX_FINAL, "final artifact total byte bound", total, MAX_FINAL)
        result.update(status="complete", complete_four_seed_comparison=True, final_artifact_bytes_before_final_receipt=total)
    except Exception as error:
        result.update(status="failed_not_complete", error_type=type(error).__name__, error=str(error),
                      error_gate=getattr(error, "receipt", None), traceback=traceback.format_exc())
        if result["runs"] and result["runs"][-1]["status"] != "complete":
            run = result["runs"][-1]
            run.update(status="failed_not_complete", error_type=type(error).__name__, error=str(error),
                       error_gate=getattr(error, "receipt", None))
            persist("failed")
        if not (args.output / "quadratic_PREFLIGHT.json").exists():
            write_json(args.output / "quadratic_PREFLIGHT.json", dict(status="failed_or_incomplete",
                all_four_passed_before_any_quadratic_fit=False, seeds=budget.seed_receipts,
                error_gate=getattr(error, "receipt", None), quadratic_fit_attempts=result["quadratic_fit_attempts"]), exclusive=True)
    result["resources"] = budget.summary()
    write_json(args.output / "quadratic_RESULTS.json", result)
    print(json.dumps({k: result[k] for k in ("status", "quadratic_fit_attempts", "complete_four_seed_comparison")}))
    return 0 if result["status"] == "complete" else 2


if __name__ == "__main__":
    raise SystemExit(main())
