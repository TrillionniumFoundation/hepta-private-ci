"""Exploratory paired natural-byte comparison; no pretrained weights or automatic adoption."""
import os
for _thread_name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_thread_name] = "2"
import argparse
import hashlib
import json
from pathlib import Path
import platform
import resource
import sys
import time
import traceback
import numpy as np
import torch
from torch.nn import functional as F
from ridge_readout import DELTA, LAMBDAS, Metrics, RidgeStatistics, RidgeReadout
from ridge_readout import fit_window_bigram, mixed_probabilities

SEEDS = (2941, 2942, 2943, 2944)
SOURCE_SHA = "01b38ea4c710a84bc18d0bd41271a5a1a92b94e97b2812f4dece97d4a694725e"
STEPS, BATCH, LENGTH, WIDTH, LAYERS = 100, 8, 64, 32, 2
METHODS = ("zero_bp_ridge", "full_bp_brier", "full_bp_ce")

def sha(data):
    return hashlib.sha256(data).hexdigest()

def write_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2, allow_nan=False) + chr(10))

def state_hash(model):
    h = hashlib.sha256()
    for name, tensor in sorted(model.state_dict().items()):
        array = tensor.detach().cpu().contiguous().numpy()
        h.update(json.dumps([name, str(array.dtype), list(array.shape)], separators=(",", ":")).encode())
        h.update(array.tobytes())
    return h.hexdigest()

def array_digest(*arrays):
    h = hashlib.sha256()
    for array in arrays:
        a = np.ascontiguousarray(array)
        h.update(json.dumps([str(a.dtype), list(a.shape)], separators=(",", ":")).encode())
        h.update(a.tobytes())
    return h.hexdigest()

class BudgetExceeded(RuntimeError):
    pass

class Budget:
    def __init__(self):
        self.start = time.perf_counter()
        self.phase = "setup"
    def check(self, phase):
        self.phase = phase
        if time.perf_counter() - self.start >= 520:
            raise BudgetExceeded("fixed 520-second soft deadline at " + phase)

class DrawRecorder:
    def __init__(self, seed):
        self.generator = np.random.default_rng(seed)
        self.draws = None
    def integers(self, *args, **kwargs):
        self.draws = self.generator.integers(*args, **kwargs)
        return self.draws

def make_stream(corpus, chapters, seed, output):
    rng = DrawRecorder(seed + 100000)
    available = np.array([len(chapters[i]) - LENGTH for i in corpus.SPLITS["train"]], dtype=np.int64)
    ends = available.cumsum()
    begins = np.concatenate(([0], ends[:-1]))
    xs, ys, ledger, unique_targets = [], [], [], set()
    for step in range(STEPS):
        x, y = corpus.sample_batch(chapters, corpus.SPLITS["train"], rng, BATCH, LENGTH)
        draws = np.asarray(rng.draws).copy()
        slots = np.searchsorted(ends, draws, side="right")
        starts = draws - begins[slots]
        for batch_index, (slot, start) in enumerate(zip(slots, starts)):
            chapter = corpus.SPLITS["train"][int(slot)]
            offset = int(start)
            raw = chapters[chapter][offset:offset + LENGTH + 1].astype(np.int64)
            if not np.array_equal(raw[:-1], x[batch_index]) or not np.array_equal(raw[1:], y[batch_index]):
                raise AssertionError("actual corpus sampler draw/byte identity mismatch")
            ledger.append(dict(step=step + 1, batch_index=batch_index, draw=int(draws[batch_index]),
                               chapter=chapter, input_offset=offset, length=LENGTH,
                               input_target_sha256=array_digest(x[batch_index], y[batch_index])))
            unique_targets.update((chapter, offset + t) for t in range(1, LENGTH + 1))
        xs.append(x); ys.append(y)
    x, y = np.stack(xs), np.stack(ys)
    np.savez_compressed(output / f"windows_{seed}.npz", x=x, y=y)
    receipt = dict(seed=seed, rng_seed=seed + 100000, steps=STEPS, batch=BATCH, length=LENGTH,
                   target_updates=int(y.size), unique_source_target_offsets=len(unique_targets),
                   exact_input_target_sha256=array_digest(x, y), rows=ledger,
                   source_sha256=SOURCE_SHA, repeated_phrases_not_deduplicated=True)
    write_json(output / f"window_ledger_{seed}.json", receipt)
    return x, y, {k: v for k, v in receipt.items() if k != "rows"}

def save_checkpoint(model, path):
    start = time.perf_counter()
    torch.save(model.state_dict(), path)
    return dict(file=path.name, bytes=path.stat().st_size, sha256=sha(path.read_bytes()),
                state_sha256=state_hash(model), save_seconds=time.perf_counter() - start)

def cache_hidden(model, batches, budget, label):
    start = time.perf_counter()
    model.eval()
    cache = []
    forward_seconds = 0.0
    with torch.no_grad():
        for x, y in batches:
            budget.check(label)
            t = time.perf_counter()
            hidden = model(torch.from_numpy(x), return_logits=False)["hidden"]
            forward_seconds += time.perf_counter() - t
            cache.append((hidden.detach().cpu().numpy().reshape(-1, WIDTH).copy(),
                          y.reshape(-1).copy()))
    digest = hashlib.sha256()
    for hidden, labels in cache:
        digest.update(bytes.fromhex(array_digest(hidden, labels)))
    return cache, dict(wall_seconds=time.perf_counter() - start,
        model_forward_seconds=forward_seconds, forward_calls=len(cache),
        target_bytes=sum(y.size for _, y in cache), cache_bytes=sum(h.nbytes + y.nbytes for h, y in cache),
        cache_sha256=digest.hexdigest(), feature_dtype="float32",
        reuse="one actual hidden cache; no repeated encoder forward per lambda")

def ridge_metrics(readout, cache, expected, budget, phase, artifact=None):
    metrics = Metrics(retain=artifact is not None)
    for hidden, y in cache:
        budget.check(phase)
        metrics.add(readout.probabilities(hidden), y)
    result = metrics.result(expected)
    if artifact is not None:
        result["per_target_output"] = metrics.save(artifact)
    return result

def model_metrics(model, batches, expected, budget, phase, artifact=None):
    model.eval()
    metrics = Metrics(retain=artifact is not None)
    with torch.no_grad():
        for x, y in batches:
            budget.check(phase)
            logits = model(torch.from_numpy(x))["logits"]
            p = torch.softmax(logits.double(), dim=-1).reshape(-1, 256).cpu().numpy()
            metrics.add(mixed_probabilities(p), y.reshape(-1))
    result = metrics.result(expected)
    if artifact is not None:
        result["per_target_output"] = metrics.save(artifact)
    return result

def bigram_metrics(table, batches, expected, budget, phase, artifact=None):
    metrics = Metrics(retain=artifact is not None)
    for x, y in batches:
        budget.check(phase)
        metrics.add(mixed_probabilities(table[x.reshape(-1)]), y.reshape(-1))
    result = metrics.result(expected)
    if artifact is not None:
        result["per_target_output"] = metrics.save(artifact)
    return result

def train_ridge(model, x, y, validation, expected, record, budget, output, seed):
    started = time.perf_counter()
    for parameter in model.parameters():
        parameter.requires_grad_(False)
    frozen_hash = state_hash(model)
    train_cache, record["training_hidden_cache"] = cache_hidden(model, zip(x, y), budget, "ridge train hidden")
    t = time.perf_counter()
    statistics = RidgeStatistics(WIDTH)
    for hidden, labels in train_cache:
        budget.check("ridge sufficient statistics")
        statistics.add(hidden, labels)
    record["statistics_seconds"] = time.perf_counter() - t
    t = time.perf_counter()
    statistics.save(output / f"ridge_statistics_{seed}.npz")
    record["statistics_write_seconds"] = time.perf_counter() - t
    validation_cache, record["validation_hidden_cache"] = cache_hidden(
        model, validation, budget, "ridge validation hidden")
    record["regularizer_candidates"] = []
    best, best_metric = None, None
    for regularizer in LAMBDAS:
        candidate = dict(regularizer=regularizer, completed=False)
        record["regularizer_candidates"].append(candidate)
        try:
            budget.check("ridge solve")
            t = time.perf_counter()
            readout = statistics.fit(regularizer)
            candidate["solve_and_diagnostics_seconds"] = time.perf_counter() - t
            candidate["diagnostics"] = readout.diagnostics
            t = time.perf_counter()
            value = ridge_metrics(readout, validation_cache, expected, budget, "ridge validation projection")
            candidate.update(validation=value, probability_and_score_seconds=time.perf_counter() - t,
                             completed=True)
            if best is None or value["brier_per_target"] < best_metric["brier_per_target"]:
                best, best_metric = readout, value
        except BudgetExceeded:
            raise
        except Exception as exc:
            candidate["error"] = dict(type=type(exc).__name__, message=str(exc))
    if best is None:
        raise RuntimeError("all predeclared ridge candidates failed")
    if state_hash(model) != frozen_hash or any(p.grad is not None for p in model.parameters()):
        raise AssertionError("zero-BP encoder changed or acquired gradients")
    t = time.perf_counter()
    best.save(output / f"ridge_readout_{seed}.npz")
    record["readout_write_seconds"] = time.perf_counter() - t
    checkpoint = save_checkpoint(model, output / f"zero_bp_ridge_{seed}.pt")
    record.update(selection_complete=True, selected_regularizer=best.regularizer,
                  validation=best_metric, backward_calls=0, encoder_frozen_hash=frozen_hash,
                  encoder_unchanged=True, encoder_parameters_require_grad=False,
                  checkpoint=checkpoint, train_and_selection_seconds=time.perf_counter() - started,
                  selection_metric="minimum validation mean Brier; lambda list order breaks exact ties",
                  trained_readout_parameters=int(best.weight.size + best.label_mean.size),
                  feature_standardization_parameters=int(best.mean.size + best.scale.size),
                  all_five_lambdas_share_same_statistics=True)
    return best

def train_bp(model, arm, x, y, validation, expected, record, budget, output, seed, text_models):
    started = time.perf_counter()
    initial = {name: p.detach().cpu().clone() for name, p in model.named_parameters()}
    optimizer = torch.optim.AdamW(model.parameters(), lr=.003, weight_decay=.001)
    record.update(backward_calls=0, last_completed_step=0, validation_history=[],
                  forward_objective_seconds=0.0, backward_seconds=0.0, clip_optimizer_seconds=0.0)
    best_state, best_value, best_step, best_checkpoint = None, None, None, None

    def validate(step):
        nonlocal best_state, best_value, best_step, best_checkpoint
        t = time.perf_counter()
        metric = model_metrics(model, validation, expected, budget, arm + " validation")
        elapsed = time.perf_counter() - t
        checkpoint = save_checkpoint(model, output / f"{arm}_{seed}_step{step}.pt")
        record["validation_history"].append(dict(step=step, metrics=metric,
            evaluation_seconds=elapsed, checkpoint=checkpoint))
        if best_state is None or metric["brier_per_target"] < best_value["brier_per_target"]:
            best_state = {name: value.detach().cpu().clone() for name, value in model.state_dict().items()}
            best_value, best_step, best_checkpoint = metric, step, checkpoint
            record["best_so_far_step"] = step
    validate(0)
    for step, (inputs, targets) in enumerate(zip(x, y), 1):
        budget.check(arm + " train")
        model.train()
        optimizer.zero_grad(set_to_none=True)
        t = time.perf_counter()
        logits = model(torch.from_numpy(inputs))["logits"]
        target = torch.from_numpy(targets)
        if arm == "full_bp_ce":
            objective = F.cross_entropy(logits.reshape(-1, 256), target.reshape(-1))
        else:
            p = (1 - DELTA) * torch.softmax(logits, dim=-1) + DELTA / 256
            truth = F.one_hot(target, num_classes=256).to(p.dtype)
            objective = (p - truth).square().sum(dim=-1).mean()
        if not torch.isfinite(objective):
            raise FloatingPointError("nonfinite actual BP objective")
        record["forward_objective_seconds"] += time.perf_counter() - t
        t = time.perf_counter()
        objective.backward()
        record["backward_seconds"] += time.perf_counter() - t
        record["backward_calls"] += 1
        if step == 1:
            record["first_gradient"] = text_models.gradient_receipt(model)
            if not record["first_gradient"]["all_three_groups_receive_gradient"]:
                raise AssertionError("actual BP must reach embedding, recurrent body and decoder")
        t = time.perf_counter()
        norm = torch.nn.utils.clip_grad_norm_(model.parameters(), 5.0, error_if_nonfinite=True)
        optimizer.step()
        record["clip_optimizer_seconds"] += time.perf_counter() - t
        record.update(last_completed_step=step, last_objective=float(objective.detach()),
                      last_pre_clip_gradient_norm=float(norm))
        if step in (50, 100):
            validate(step)
    model.load_state_dict(best_state)
    record.update(selection_complete=True, selected_step=best_step, validation=best_value,
                  checkpoint=best_checkpoint, selected_state_sha256=state_hash(model),
                  parameter_change=text_models.parameter_change(model, initial),
                  train_and_selection_seconds=time.perf_counter() - started,
                  selection_metric="minimum validation mean Brier; earlier step breaks exact ties",
                  training_objective="mean cross entropy" if arm == "full_bp_ce" else "mean sum-of-squared probability error",
                  training_probability_dtype="float32", evaluation_probability_dtype="float64")
    if record["backward_calls"] != STEPS:
        raise AssertionError("full BP update count mismatch")

def cold_model(factory, seed, record, output, frozen=False):
    torch.manual_seed(seed)
    model = factory()
    checkpoint = record["checkpoint"]
    path = output / checkpoint["file"]
    if sha(path.read_bytes()) != checkpoint["sha256"]:
        raise AssertionError("own checkpoint byte mismatch")
    model.load_state_dict(torch.load(path, map_location="cpu", weights_only=True))
    if state_hash(model) != checkpoint["state_sha256"]:
        raise AssertionError("own checkpoint tensor mismatch")
    if frozen:
        for p in model.parameters():
            p.requires_grad_(False)
    return model

def paired_summary(runs, bigram):
    rows = []
    for record in runs:
        rows.append(dict(seed=record["seed"], method=record["method"], **record["test"]))
    for seed in SEEDS:
        rows.append(dict(seed=seed, method="bigram_full_train", **bigram["test"]))
    contrasts = []
    for control in ("full_bp_brier", "full_bp_ce", "bigram_matched_windows", "bigram_full_train"):
        for metric in ("brier_per_target", "nll_nats_per_byte", "bits_per_byte", "accuracy"):
            differences = []
            for seed in SEEDS:
                left = next(r for r in rows if r["seed"] == seed and r["method"] == "zero_bp_ridge")[metric]
                right = next(r for r in rows if r["seed"] == seed and r["method"] == control)[metric]
                differences.append(left - right)
            contrasts.append(dict(control=control, metric=metric, convention="zero_bp minus control",
                seeds=list(SEEDS), paired_differences=differences, mean=float(np.mean(differences)),
                median=float(np.median(differences)), minimum=min(differences), maximum=max(differences)))
    return dict(rows=rows, paired_contrasts=contrasts,
        inference_scope="four exploratory initialization/window seeds on one already-seen book test; no p-value or new alpha")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True)
    parser.add_argument("--source", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    output, repo = Path(args.output).resolve(), Path(args.repo).resolve()
    if output == repo or repo in output.parents:
        raise ValueError("private run output must be outside frozen source tree")
    output.mkdir(parents=True, exist_ok=False, mode=0o700)
    budget = Budget()
    result = dict(schema="hepta.natural-text-zero-bp-comparison.v1", completed=False,
        exploratory_existing_test=True, new_alpha=0, production_adoption=False,
        seeds=list(SEEDS), runs=[], exposure=[], selection_before_any_test_features=False,
        config=dict(width=WIDTH, layers=LAYERS, steps=STEPS, batch=BATCH, length=LENGTH,
            threads=2, learning_rate=.003, weight_decay=.001, gradient_clip=5,
            ridge_lambdas=list(LAMBDAS), uniform_mix=DELTA, soft_deadline_seconds=520,
            common_validation_metric="mean sum-of-class Brier", state_reset="each window/chunk"),
        environment=dict(python=platform.python_version(), torch=torch.__version__,
            numpy=np.__version__, device="cpu", platform=platform.platform()),
        limitations=["One already-seen within-book test, not a new blind test.",
            "Four paired seeds are not four independent corpora or users.",
            "Random frozen feature ridge differs in function family and numerical precision from full BP.",
            "Matched training windows do not imply matched wall time or hyperparameter selection budget.",
            "No universal replacement of deep representation learning or BP is established.",
            "No production adoption or proof-of-useful-work reward is authorized."])
    try:
        torch.set_num_threads(2)
        torch.set_num_interop_threads(1)
        torch.use_deterministic_algorithms(True)
        sys.path.insert(0, str(repo / "research/ndu_portfolio_continuation_20261229/natural_inputs"))
        import corpus
        import text_models
        t = time.perf_counter()
        source = Path(args.source).read_bytes()
        if len(source) != 174311 or sha(source) != SOURCE_SHA:
            raise ValueError("frozen public source bytes mismatch")
        chapters, manifest = corpus.load_book(args.source, SOURCE_SHA)
        write_json(output / "SOURCE_MANIFEST.json", manifest)
        result["source"] = manifest
        result["source_parse_seconds"] = time.perf_counter() - t
        config, model_type = text_models.hcsn_types(repo)
        factory = lambda: model_type(config(width=WIDTH, layers=LAYERS, vocab_size=256, scan_mode="parallel"))
        result["frozen_hcsn_source_sha256"] = text_models.UPSTREAM_SHA256
        validation = list(corpus.evaluation_batches(chapters, corpus.SPLITS["validation"], BATCH, LENGTH))
        val_count = sum(len(chapters[i]) - 1 for i in corpus.SPLITS["validation"])
        if val_count != 26149:
            raise AssertionError("frozen validation size changed")
        t = time.perf_counter()
        full_bigram = corpus.fit_bigram(chapters, smoothing=.1)
        result["full_training_bigram"] = dict(fit_seconds=time.perf_counter() - t,
            training_target_transitions=sum(len(chapters[i]) - 1 for i in corpus.SPLITS["train"]),
            smoothing=.1, fit_count=1, independent_of_model_seed=True)
        t = time.perf_counter()
        result["full_training_bigram"]["validation"] = bigram_metrics(
            full_bigram, validation, val_count, budget, "full bigram validation")
        result["full_training_bigram"]["validation_seconds"] = time.perf_counter() - t
        cases = []
        for seed in SEEDS:
            budget.check("seed setup")
            t = time.perf_counter()
            x, y, exposure = make_stream(corpus, chapters, seed, output)
            exposure["stream_generation_and_identity_seconds"] = time.perf_counter() - t
            result["exposure"].append(exposure)
            models, records = {}, {}
            for method in METHODS:
                t = time.perf_counter()
                torch.manual_seed(seed)
                models[method] = factory()
                record = dict(seed=seed, method=method, selection_complete=False,
                    initialization_seconds=time.perf_counter() - t, initial_state_sha256=state_hash(models[method]),
                    exact_window_stream_sha256=exposure["exact_input_target_sha256"],
                    train_target_updates=int(y.size), parameters=sum(p.numel() for p in models[method].parameters()))
                if record["parameters"] != 25088:
                    raise AssertionError("actual model parameter count mismatch")
                records[method] = record
                result["runs"].append(record)
            if len({r["initial_state_sha256"] for r in records.values()}) != 1:
                raise AssertionError("paired model initializations are not bit exact")
            records["zero_bp_ridge"]["paired_initializations_verified"] = True
            readout = train_ridge(models["zero_bp_ridge"], x, y, validation, val_count,
                                  records["zero_bp_ridge"], budget, output, seed)
            for arm in ("full_bp_brier", "full_bp_ce"):
                train_bp(models[arm], arm, x, y, validation, val_count, records[arm],
                         budget, output, seed, text_models)
            for record in records.values():
                record["training_selection_including_initialization_seconds"] = (
                    record["initialization_seconds"] + record["train_and_selection_seconds"])
            t = time.perf_counter()
            matched = fit_window_bigram(x, y, smoothing=.1)
            matched_record = dict(seed=seed, method="bigram_matched_windows", selection_complete=True,
                fit_seconds=time.perf_counter() - t, train_target_updates=int(y.size),
                exact_window_stream_sha256=exposure["exact_input_target_sha256"], smoothing=.1)
            t = time.perf_counter()
            matched_record["validation"] = bigram_metrics(matched, validation, val_count, budget, "matched bigram validation")
            matched_record["validation_seconds"] = time.perf_counter() - t
            result["runs"].append(matched_record)
            np.savez_compressed(output / f"matched_bigram_{seed}.npz", probabilities=matched)
            if array_digest(x, y) != exposure["exact_input_target_sha256"]:
                raise AssertionError("shared window arrays were mutated")
            cases.append((seed, records, matched, matched_record))
            write_json(output / "RESULTS.partial.json", result)
            del models, readout, x, y
        if not all(r["selection_complete"] for r in result["runs"]):
            raise AssertionError("test evaluation attempted before all frozen selections")
        result["selection_before_any_test_features"] = True
        test = list(corpus.evaluation_batches(chapters, corpus.SPLITS["test"], BATCH, LENGTH))
        test_count = sum(len(chapters[i]) - 1 for i in corpus.SPLITS["test"])
        if test_count != 23638:
            raise AssertionError("frozen test size changed")
        t = time.perf_counter()
        result["full_training_bigram"]["test"] = bigram_metrics(full_bigram, test, test_count, budget, "full bigram test", output / "test_bigram_full_train.npz")
        result["full_training_bigram"]["test_inference_seconds"] = time.perf_counter() - t
        for seed, records, matched, matched_record in cases:
            for method in METHODS:
                record = records[method]
                budget.check("cold reload " + method)
                t = time.perf_counter()
                model = cold_model(factory, seed, record, output, frozen=method == "zero_bp_ridge")
                record["cold_reload_seconds"] = time.perf_counter() - t
                if method == "zero_bp_ridge":
                    if state_hash(model) != record["initial_state_sha256"]:
                        raise AssertionError("zero-BP reload does not contain initial encoder")
                    with np.load(output / f"ridge_readout_{seed}.npz", allow_pickle=False) as z:
                        readout = RidgeReadout(z["mean"], z["scale"], z["label_mean"],
                            z["weight"], float(z["regularizer"]), {})
                    t = time.perf_counter()
                    cache, record["test_hidden_cache"] = cache_hidden(model, test, budget, "ridge test hidden")
                    record["test"] = ridge_metrics(readout, cache, test_count, budget, "ridge test probability", output / f"test_zero_bp_ridge_{seed}.npz")
                    record["test_inference_seconds"] = time.perf_counter() - t
                    if state_hash(model) != record["initial_state_sha256"] or any(p.grad is not None for p in model.parameters()):
                        raise AssertionError("zero-BP inference changed frozen parameters")
                    del cache, readout
                else:
                    t = time.perf_counter()
                    record["test"] = model_metrics(model, test, test_count, budget, method + " test", output / f"test_{method}_{seed}.npz")
                    record["test_inference_seconds"] = time.perf_counter() - t
                record["cold_reload_verified"] = True
                del model
            t = time.perf_counter()
            matched_record["test"] = bigram_metrics(matched, test, test_count, budget, "matched bigram test", output / f"test_bigram_matched_windows_{seed}.npz")
            matched_record["test_inference_seconds"] = time.perf_counter() - t
            write_json(output / "RESULTS.partial.json", result)
        for record in [*result["runs"], result["full_training_bigram"]]:
            record["test_scoring_and_retention_seconds"] = record["test_inference_seconds"]
            write_seconds = record["test"]["per_target_output"]["write_seconds"]
            record["test_output_write_seconds"] = write_seconds
            record["test_inference_seconds"] -= write_seconds
            record["test_time_scope"] = "forward/probability/metric observation; NPZ serialization and file hash separately timed"
        result["summary"] = paired_summary(result["runs"], result["full_training_bigram"])
        result["completed"] = True
    except BaseException as exc:
        result["failure"] = dict(type=type(exc).__name__, message=str(exc), phase=budget.phase,
                                 traceback=traceback.format_exc())
    finally:
        result["main_elapsed_seconds"] = time.perf_counter() - budget.start
        result["maximum_rss_kib_linux"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        result["test_not_used_for_selection"] = True
        write_json(output / "RESULTS.json", result)
    print(json.dumps(dict(completed=result["completed"], elapsed_seconds=result["main_elapsed_seconds"],
                          failure=result.get("failure", {}).get("type"))), flush=True)
    return 0 if result["completed"] else 1

if __name__ == "__main__":
    raise SystemExit(main())

