"""Execute the frozen natural-byte comparison after source-bound qualification."""
import argparse
import copy
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import resource
import time
import traceback

for thread_variable in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ.setdefault(thread_variable, "1")

import numpy as np
import torch
from torch.nn import functional as F

from metrics import Metrics, centered_label_contrast, centered_mse, evaluate_cached
from model import IntegratedHX, PINS, ROOT, load_source

HERE = Path(__file__).resolve().parent


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False)+"\n", encoding="utf-8")


def snapshot(model):
    return {name: value.detach().clone() for name, value in model.state_dict().items()}


def normalize(model, raw):
    values = (raw-model.feature_mean)/model.feature_scale
    return torch.cat((values, torch.ones_like(values[:, :1])), dim=-1)


@torch.no_grad()
def collect_raw(model, batches):
    hidden, labels = [], []
    for x, y in batches:
        result = model.features_from_preact(model.embedding(torch.from_numpy(x)))
        hidden.append(result["raw_features"].reshape(-1, 4*model.width))
        labels.append(torch.from_numpy(y).reshape(-1))
    return torch.cat(hidden), torch.cat(labels)


@torch.no_grad()
def evaluate_model(model, batches):
    metrics = Metrics()
    for x, y in batches:
        metrics.add(model(torch.from_numpy(x))["logits"], torch.from_numpy(y))
    return metrics.result()


def gradient_receipt(model):
    return {name: dict(finite=bool(torch.isfinite(p.grad).all()),
        squared_l2=float(p.grad.square().sum())) for name, p in model.named_parameters() if p.grad is not None}


def parameter_change(model, initial):
    return {name: float((p.detach()-initial[name]).square().sum()) for name, p in model.named_parameters()}


def execute_arm(arm, seed, initial, train_x, train_y, caches, evaluate_batches, output, common_cost):
    name = arm["name"]
    model = copy.deepcopy(initial)
    if name != "bp_ce_all":
        model.embedding.weight.requires_grad_(False)
    initial_parameters = {key: value.detach().clone() for key, value in model.named_parameters()}
    cost = dict(solve_seconds=0., optimizer_setup_seconds=0., optimizer_updates_seconds=0.,
        validation_seconds=0., test_seconds=0., train_evaluation_seconds=0., serialization_seconds=0.)
    train_hidden, flat_y = caches["train"]
    train_hidden_3d = train_hidden.reshape(*train_y.shape, -1)
    history, gradient, solver = [], None, None
    started = time.perf_counter()

    def timed_validation(step):
        began = time.perf_counter()
        value = (evaluate_model(model, evaluate_batches("validation")) if name == "bp_ce_all"
                 else evaluate_cached(model.head, *caches["validation"]))
        cost["validation_seconds"] += time.perf_counter()-began
        history.append(dict(step=step, validation=value))
        return value["nll_nats_per_byte"]

    if name == "direct_projected":
        began = time.perf_counter()
        smoothing = .1
        observations = np.full((len(flat_y), 256), math.log(smoothing/256), dtype=np.float64)
        observations[np.arange(len(flat_y)), flat_y.numpy()] = math.log(1-smoothing+smoothing/256)
        solved = load_source("readout").solve_observable_readout(train_hidden.numpy(), observations,
            prior=model.head.weight.detach().numpy(), require_consistent=False, rcond=1e-6)
        with torch.no_grad():
            model.head.weight.copy_(torch.from_numpy(solved.field))
        solver = solved.diagnostics
        cost["solve_seconds"] = time.perf_counter()-began
        best_step = "direct"
        timed_validation(best_step)
        last_state = snapshot(model)
    else:
        began = time.perf_counter()
        optimizer = torch.optim.Adam((p for p in model.parameters() if p.requires_grad), lr=arm["lr"])
        cost["optimizer_setup_seconds"] = time.perf_counter()-began
        best_score = timed_validation(0)
        best_step, best_state = 0, snapshot(model)
        rng = np.random.default_rng(seed+100000)
        contrast = centered_label_contrast()
        for step in range(1, 201):
            began = time.perf_counter()
            indices = rng.integers(len(train_x), size=8)
            labels = train_y[indices]
            logits = (model(train_x[indices])["logits"] if name == "bp_ce_all"
                      else model.head(train_hidden_3d[indices]))
            loss = (centered_mse(logits, labels, contrast) if name == "bp_mse_head"
                    else F.cross_entropy(logits.reshape(-1, 256), labels.reshape(-1)))
            if not torch.isfinite(loss):
                raise FloatingPointError("nonfinite train objective")
            optimizer.zero_grad(set_to_none=True)
            loss.backward()
            if gradient is None:
                gradient = gradient_receipt(model)
            torch.nn.utils.clip_grad_norm_(model.parameters(), 5., error_if_nonfinite=True)
            optimizer.step()
            cost["optimizer_updates_seconds"] += time.perf_counter()-began
            if step % 50 == 0:
                score = timed_validation(step)
                if score < best_score:
                    best_step, best_score, best_state = step, score, snapshot(model)
                print(json.dumps(dict(event="validation", seed=seed, arm=name, step=step, nll=score)), flush=True)
        last_state = snapshot(model)
        model.load_state_dict(best_state)

    began = time.perf_counter()
    test = (evaluate_model(model, evaluate_batches("test")) if name == "bp_ce_all"
            else evaluate_cached(model.head, *caches["test"]))
    cost["test_seconds"] = time.perf_counter()-began
    began = time.perf_counter()
    if name == "bp_ce_all":
        batches = ((train_x[i:i+8].numpy(), train_y[i:i+8].numpy()) for i in range(0, len(train_x), 8))
        train = evaluate_model(model, batches)
    else:
        train = evaluate_cached(model.head, train_hidden, flat_y)
    selected_state = snapshot(model)
    model.load_state_dict(last_state)
    if name == "bp_ce_all":
        batches = ((train_x[i:i+8].numpy(), train_y[i:i+8].numpy()) for i in range(0, len(train_x), 8))
        last_train = evaluate_model(model, batches)
    else:
        last_train = evaluate_cached(model.head, train_hidden, flat_y)
    model.load_state_dict(selected_state)
    cost["train_evaluation_seconds"] = time.perf_counter()-began
    began = time.perf_counter()
    checkpoint = output/f"{name}_{seed}.pt"
    torch.save(selected_state, checkpoint)
    checkpoint_hash = digest(checkpoint)
    cost["serialization_seconds"] = time.perf_counter()-began
    own_total = time.perf_counter()-started
    common_charge = (common_cost["train_raw_seconds"]+common_cost["normalization_seconds"]
                     if name == "bp_ce_all" else sum(common_cost.values()))
    receipt = dict(arm=name, seed=seed, selected_step=best_step, test=test, train_selected=train,
        train_after_200_updates=last_train if name != "direct_projected" else None,
        validation_history=history, first_update_gradients=gradient,
        selected_parameter_change_squared_l2=parameter_change(model, initial_parameters),
        field_frobenius_norm=float(torch.linalg.vector_norm(model.head.weight.detach())),
        checkpoint_sha256=checkpoint_hash, checkpoint_bytes=checkpoint.stat().st_size,
        solver_diagnostics=solver, cost=dict(parts=cost, arm_execution_seconds=own_total,
            common_feature_charge_seconds=common_charge, stand_alone_seconds=own_total+common_charge),
        train_pool_target_slots=train_y.numel(), optimizer_target_exposures=0 if name == "direct_projected" else 200*8*32,
        direct_observation_rows=len(flat_y) if name == "direct_projected" else 0,
        trainable_parameters=sum(p.numel() for p in model.parameters() if p.requires_grad), completed=True)
    write_json(output/f"{name}_{seed}.json", receipt)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True)
    parser.add_argument("--qualification", required=True)
    parser.add_argument("--output", required=True, help="private directory outside repository")
    args = parser.parse_args()
    output = Path(args.output).resolve()
    if output == ROOT or ROOT in output.parents:
        raise ValueError("raw data/checkpoints must stay outside repository")
    if output.exists():
        raise FileExistsError("run evidence must not be overwritten")
    qualification = json.loads(Path(args.qualification).read_text())
    if qualification.get("passed") is not True:
        raise ValueError("passing qualification required")
    for name in ("PROTOCOL.json", "model.py", "qualify.py"):
        if qualification["own_sources"][name] != digest(HERE/name):
            raise ValueError("qualification source changed: "+name)
    output.mkdir(parents=True)
    started = time.perf_counter()
    protocol = json.loads((HERE/"PROTOCOL.json").read_text())
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    corpus = load_source("corpus")
    chapters, manifest = corpus.load_book(args.source, protocol["source"]["source_sha256"])
    pool_x, pool_y = corpus.sample_batch(chapters, corpus.SPLITS["train"], np.random.default_rng(30001), 512, 32)
    np.savez_compressed(output/"PRIVATE_TRAIN_POOL.npz", inputs=pool_x, targets=pool_y)
    x, y = torch.from_numpy(pool_x), torch.from_numpy(pool_y)

    def evaluation_batches(split):
        return corpus.evaluation_batches(chapters, corpus.SPLITS[split], 8, 32)

    result = dict(schema="hepta.integrated-hx-theta.results.v1", protocol=protocol, source=manifest,
        own_source_sha256={name: digest(HERE/name) for name in ("PROTOCOL.json", "model.py", "qualify.py", "metrics.py", "run.py")},
        qualification_sha256=digest(args.qualification), source_pins=PINS,
        train_pool=dict(shape=list(pool_x.shape), input_array_sha256=hashlib.sha256(pool_x.astype("<i8").tobytes()).hexdigest(),
            target_array_sha256=hashlib.sha256(pool_y.astype("<i8").tobytes()).hexdigest(),
            target_slots=pool_y.size, overlapping_sampled_windows_possible=True),
        environment=dict(python=platform.python_version(), torch=torch.__version__, numpy=np.__version__,
            platform=platform.platform(), device="cpu", torch_threads=torch.get_num_threads(),
            blas_environment={key: os.environ.get(key) for key in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS")}),
        runs=[], shared_features=[], completed=False)
    began = time.perf_counter()
    counts = np.full((256, 256), .1, dtype=np.float64)
    np.add.at(counts, (pool_x.ravel(), pool_y.ravel()), 1)
    log_bigram = torch.from_numpy(np.log(counts/counts.sum(-1, keepdims=True)))
    baseline = dict(fit_seconds=time.perf_counter()-began, smoothing=.1, target_slots=pool_y.size)
    for split in ("validation", "test"):
        began = time.perf_counter()
        metrics = Metrics()
        for bx, by in evaluation_batches(split):
            metrics.add(log_bigram[torch.from_numpy(bx)], torch.from_numpy(by))
        baseline[split] = metrics.result()
        baseline[split+"_evaluation_seconds"] = time.perf_counter()-began
    result["same_pool_bigram"] = baseline
    for seed in protocol["comparison"]["seeds"]:
        torch.manual_seed(seed)
        began = time.perf_counter()
        initial = IntegratedHX(width=8)
        initialization_seconds = time.perf_counter()-began
        began = time.perf_counter()
        raw, labels = collect_raw(initial, ((pool_x[i:i+8], pool_y[i:i+8]) for i in range(0, 512, 8)))
        common = dict(train_raw_seconds=time.perf_counter()-began)
        began = time.perf_counter()
        initial.feature_mean.copy_(raw.mean(0))
        initial.feature_scale.copy_(raw.std(0, unbiased=False).clamp_min(.001))
        caches = dict(train=(normalize(initial, raw), labels))
        common["normalization_seconds"] = time.perf_counter()-began
        for split in ("validation", "test"):
            began = time.perf_counter()
            raw, labels = collect_raw(initial, evaluation_batches(split))
            caches[split] = normalize(initial, raw), labels
            common[split+"_features_seconds"] = time.perf_counter()-began
        result["shared_features"].append(dict(seed=seed, costs=common,
            initialization_seconds=initialization_seconds, modes=len(initial.rates),
            memory_uniform_real_bound=initial.memory_bound,
            cache_bytes=sum(h.numel()*h.element_size()+v.numel()*v.element_size() for h, v in caches.values())))
        for arm in protocol["comparison"]["arms"]:
            try:
                receipt = execute_arm(arm, seed, initial, x, y, caches, evaluation_batches, output, common)
            except Exception:
                receipt = dict(arm=arm["name"], seed=seed, completed=False, failure=traceback.format_exc())
                write_json(output/f"{arm['name']}_{seed}_FAILURE.json", receipt)
            result["runs"].append(receipt)
            write_json(output/"AGGREGATE.partial.json", result)
    result["completed"] = all(item["completed"] for item in result["runs"]) and len(result["runs"]) == 8
    result["whole_process_body_seconds"] = time.perf_counter()-started
    result["peak_rss_native"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    result["peak_rss_units"] = "KiB on Linux; bytes on macOS"
    result["limitations"] = ["Frozen small within-book protocol; no semantic or cross-domain claim.",
        "Complete label probabilities are supplied observations, not knowledge extracted from assistant weights.",
        "Direct and BP MSE share an objective; CE arms optimize a different objective.",
        "Test chapters were used by earlier independent model experiments; they are not a fresh corpus.",
        "Provider identity requires an independent dispatch receipt; software versions do not identify Colab."]
    write_json(output/"AGGREGATE.json", result)
    print(json.dumps(dict(event="completed", passed=result["completed"], runs=len(result["runs"]),
                         elapsed_seconds=result["whole_process_body_seconds"])), flush=True)
    if not result["completed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
