#!/usr/bin/env python3
"""Prospective direct four-output repair; no template-based generation."""
import argparse
import hashlib
import importlib.util
import itertools
import json
import os
import random
import sys
import time
import traceback
from pathlib import Path

os.environ["CUBLAS_WORKSPACE_CONFIG"] = ":4096:8"
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

CONTRACT_SOURCE_SHA = "1b92ff71001d36c53fa2edfa79492b3bd44614b3d7f74b127ef2c2845b0b410a"
PROTOCOL_SHA = "af1529fafbaf87dccaece8147c29b8c64d83651dff2b74601a3d09bfb043fc86"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save(path, value):
    path = Path(path)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")
    tmp.replace(path)


def asarray(tensor):
    return tensor.detach().cpu().numpy()


def cpu_tree(value):
    if torch.is_tensor(value):
        return value.detach().cpu().clone()
    if isinstance(value, dict):
        return {key: cpu_tree(child) for key, child in value.items()}
    if isinstance(value, list):
        return [cpu_tree(child) for child in value]
    if isinstance(value, tuple):
        return tuple(cpu_tree(child) for child in value)
    return value


def state_hash(state, names=None):
    h = hashlib.sha256()
    for name, value in sorted(state.items()):
        if names is None or name in names:
            h.update(name.encode())
            h.update(np.ascontiguousarray(asarray(value)).tobytes())
    return h.hexdigest()


def ndarray_hash(value):
    return hashlib.sha256(np.ascontiguousarray(value).tobytes()).hexdigest()


def module(path, expected, name):
    if sha(path) != expected:
        raise ValueError(name + " source SHA mismatch")
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    sys.modules[name] = value
    spec.loader.exec_module(value)
    return value


def file_record(path):
    path = Path(path)
    return {"file": path.name, "bytes": path.stat().st_size, "sha256": sha(path)}


class ReachableMeter:
    """Forward hooks plus actual output-gradient reachability, not all-forward *3.

    The eager Linear algebra cost is charged only when an output receives a
    gradient, including connected zero gradients. Unused outputs charge no
    backward. Bias/point operations and implementation-specific fusion excluded.
    """
    def __init__(self, **models):
        self.forward = self.train_forward = self.backward = self.calls = 0
        self.layers = {}
        self.handles = []
        for prefix, model in models.items():
            for name, layer in model.named_modules():
                if isinstance(layer, nn.Linear):
                    key = prefix + "." + name
                    self.layers[key] = {"forward_calls": 0, "forward_macs": 0,
                                        "training_forward_calls": 0,
                                        "output_gradient_calls": 0,
                                        "input_gradient_macs": 0,
                                        "weight_gradient_macs": 0}
                    def hook(m, inputs, out, key=key):
                        k = out.numel() // m.out_features * m.in_features * m.out_features
                        row = self.layers[key]
                        self.forward += k
                        self.calls += 1
                        row["forward_calls"] += 1
                        row["forward_macs"] += k
                        if torch.is_grad_enabled():
                            self.train_forward += k
                            row["training_forward_calls"] += 1
                            input_grad = bool(inputs[0].requires_grad)
                            weight_grad = bool(m.weight.requires_grad)
                            if out.requires_grad:
                                def reached(grad):
                                    # This runs only for a loss-reachable Linear output.
                                    self.backward += k * (int(input_grad) + int(weight_grad))
                                    row["output_gradient_calls"] += 1
                                    row["input_gradient_macs"] += k * int(input_grad)
                                    row["weight_gradient_macs"] += k * int(weight_grad)
                                    return grad
                                out.register_hook(reached)
                    self.handles.append(layer.register_forward_hook(hook))

    def snap(self):
        return {"forward_dense_macs": self.forward,
                "training_dense_macs": self.train_forward + self.backward,
                "linear_calls": self.calls}

    def report(self):
        return {**self.snap(), "training_forward_dense_macs": self.train_forward,
                "actual_reached_backward_dense_macs": self.backward,
                "layers": self.layers}

    def remove(self):
        for handle in self.handles:
            handle.remove()
        self.handles.clear()


def bind_inputs(root, config):
    if sha(root / "result.json") != config.BASE_RESULT:
        raise ValueError("original result SHA mismatch")
    if sha(root / "artifact-manifest.json") != config.BASE_MANIFEST:
        raise ValueError("original manifest SHA mismatch")
    report = json.loads((root / "result.json").read_text())
    if not report["complete"]:
        raise ValueError("incomplete original result")
    members = {r["path"]: r for r in json.loads((root / "artifact-manifest.json").read_text())["files"]}
    if members["result.json"]["sha256"] != config.BASE_RESULT:
        raise ValueError("result/manifest binding mismatch")
    bindings = {}
    for seed in config.BASE_SEEDS:
        for mode in config.MODES:
            name = f"checkpoint_{seed}_{mode}.pt"
            p = root / name
            record = members[name]
            if p.stat().st_size != record["bytes"] or sha(p) != record["sha256"]:
                raise ValueError("checkpoint byte binding mismatch: " + name)
            bindings[name] = file_record(p)
    return bindings


def dictionary(device):
    """Measurement only; training and generation never use these templates."""
    factors = np.asarray(list(itertools.product(range(4), repeat=3)), dtype="int64")
    a, b, c = factors.T
    amp, phase = .4 + .15 * c, b / 4
    tokens = np.stack([a, b, c, (a + b + c) % 8], 1)
    text = np.eye(8, dtype="float32")[tokens].reshape(64, 32)
    t = np.arange(32) / 32
    audio = amp[:, None] * np.sin(2 * np.pi * ((a[:, None] + 1) * t + phase[:, None]))
    y, x = np.mgrid[-1:1:6j, -1:1:6j]
    cx, cy = (a - 1.5) / 2, (b - 1.5) / 2
    image = amp[:, None, None] * np.exp(-((x - cx[:, None, None]) ** 2
                                        + (y - cy[:, None, None]) ** 2) / .25)
    video = np.stack([
        amp[:, None, None] * np.exp(-((x - cx[:, None, None] - .15 * k
                                      * (c[:, None, None] - 1.5)) ** 2
                                     + (y - cy[:, None, None]) ** 2) / .25)
        for k in range(3)], 1)
    values = [text, audio, image.reshape(64, -1), video.reshape(64, -1)]
    return (torch.tensor(tokens, device=device),
            [torch.tensor(v, dtype=torch.float32, device=device) for v in values],
            torch.tensor(factors, device=device))


def semantic_scores(predictions, tokens, templates):
    logp = predictions[0].reshape(-1, 4, 8).log_softmax(-1)
    text = -torch.stack([logp[:, k, tokens[:, k]] for k in range(4)], 1).mean(1)
    scores = [text]
    for m in range(1, 4):
        scores.append((predictions[m][:, None] - templates[m][None]).square().mean(-1))
    return torch.stack(scores, 1)


def summary(evidence):
    out = {
        "requests": len(evidence["utility"]),
        "utility": float(evidence["utility"].astype("float64").mean()),
        "losses": evidence["losses"].astype("float64").mean(0).tolist(),
        "modality_full_factor_correctness": evidence["modality_correct"].mean(0).tolist(),
        "modality_individual_factor_correctness": evidence["modality_factor_correct"].mean(0).tolist(),
        "all4correct": float(evidence["all4correct"].mean()),
        "all4agree": float(evidence["all4agree"].mean())}
    if "aux_logits" in evidence:
        out.update(auxiliary_factor_accuracy=evidence["aux_factor_correct"].mean(0).tolist(),
                   auxiliary_all3correct=float(evidence["aux_all3correct"].mean()),
                   auxiliary_ce=float(evidence["aux_ce"].astype("float64").mean()))
    return out


def evidence(base, model, auxiliary, dataset, dictionary_values, config, guard):
    xs, targets, factors = dataset
    tokens, templates, template_factors = dictionary_values
    rows = {}
    for begin in range(0, len(xs[0]), config.BATCH):
        guard()
        end = min(begin + config.BATCH, len(xs[0]))
        y = [value[begin:end] for value in targets]
        state = model.initial([value[begin:end] for value in xs])
        predictions = state[2]
        if any(not torch.equal(state[0][m], state[0][0]) for m in range(1, 4)):
            raise AssertionError("initial modality root latents differ")
        losses = base.losses(predictions, y)
        quality = (-losses).exp()
        utility = .55 * quality.mean(1) + .45 * quality.prod(1)
        scores = semantic_scores(predictions, tokens, templates)
        ids = scores.argmin(-1)
        truth = factors[begin:end]
        true_id = 16 * truth[:, 0] + 4 * truth[:, 1] + truth[:, 2]
        correct = ids == true_id[:, None]
        decoded_factors = template_factors[ids]
        values = {"root_z": state[0][0], "losses": losses, "utility": utility,
                  "semantic_scores": scores, "decoded_ids": ids,
                  "decoded_factors": decoded_factors,
                  "modality_correct": correct,
                  "modality_factor_correct": decoded_factors == truth[:, None],
                  "all4correct": correct.all(1),
                  "all4agree": (ids == ids[:, :1]).all(1),
                  "target_factors": truth, "target_id": true_id}
        values.update({f"prediction_{m}": value for m, value in enumerate(predictions)})
        if auxiliary is not None:
            logits = auxiliary(state[0][0]).reshape(-1, 3, 4)
            decisions = logits.argmax(-1)
            ce = F.cross_entropy(logits.reshape(-1, 4), truth.reshape(-1),
                                 reduction="none").reshape(-1, 3).mean(1)
            values.update(aux_logits=logits, aux_decisions=decisions,
                          aux_ce=ce, aux_factor_correct=decisions == truth,
                          aux_all3correct=(decisions == truth).all(1))
        for name, value in values.items():
            value = asarray(value)
            if not np.isfinite(value).all():
                raise ArithmeticError("nonfinite evaluation value: " + name)
            rows.setdefault(name, []).append(value)
    return {name: np.concatenate(parts, axis=0) for name, parts in rows.items()}

def main(args):
    output = Path(args.output).resolve()
    original = Path(args.base_results).resolve()
    if output == original or output.is_relative_to(original) or original.is_relative_to(output):
        raise ValueError("output overlaps original inputs")
    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        raise ValueError("output must be empty or absent")
    output.mkdir(parents=True, exist_ok=True)
    started, started_cpu = time.perf_counter(), time.process_time()
    result = {"protocol": "direct-generator-repair-v1", "complete": False,
              "runs": [], "original_baselines": {}, "data_artifacts": {},
              "test_evaluated": False, "test_data_generated": False,
              "old_sealed_data_opened": False, "critic_reused": False,
              "dictionary_used_for_generation": False,
              "source_sha256": sha(__file__), "config": vars(args),
              "events": []}
    total_meters, current = [], None
    config, base, device = None, None, None

    def guard():
        if time.perf_counter() - started > args.max_seconds:
            raise TimeoutError("cooperative scientific source bound reached")

    def event(name, **extra):
        result["events"].append({"name": name,
                                 "seconds_from_start": time.perf_counter() - started,
                                 **extra})

    def phase(fn, meter):
        guard()
        before = meter.snap()
        base.sync(device)
        tick, cpu_tick = time.perf_counter(), time.process_time()
        value = fn()
        base.sync(device)
        log = {"seconds": time.perf_counter() - tick,
               "cpu_process_seconds": time.process_time() - cpu_tick,
               **base.difference(before, meter.snap())}
        guard()
        return value, log

    try:
        if not 0 < args.max_seconds <= 480:
            raise ValueError("source bound must be positive and <=480 seconds")
        if sha(args.protocol) != PROTOCOL_SHA:
            raise ValueError("protocol SHA mismatch")
        config = module(args.contract_source, CONTRACT_SOURCE_SHA, "generator_repair_contract")
        base = module(args.base_source, config.BASE_SHA, "generator_repair_frozen_base")
        result["contract"] = config.contract()
        result["contract_sha256"] = config.canonical_hash(config.contract())
        result["protocol_sha256"] = sha(args.protocol)
        result["contract_source_sha256"] = sha(args.contract_source)
        result["bindings"] = {"base_source": config.BASE_SHA,
                              "base_result": config.BASE_RESULT,
                              "base_manifest": config.BASE_MANIFEST,
                              "checkpoints": bind_inputs(original, config)}
        if not torch.cuda.is_available():
            raise RuntimeError("CUDA required; no CPU fallback")
        device = torch.device("cuda")
        torch.set_num_threads(1)
        torch.set_grad_enabled(True)
        torch.use_deterministic_algorithms(True)
        torch.backends.cuda.matmul.allow_tf32 = False
        torch.backends.cudnn.allow_tf32 = False
        torch.backends.cudnn.benchmark = False
        torch.backends.cudnn.deterministic = True
        torch.cuda.reset_peak_memory_stats(device)
        result["runtime"] = {
            "torch": torch.__version__, "numpy": np.__version__,
            "python": sys.version, "device": str(device),
            "device_name": torch.cuda.get_device_name(device),
            "cuda_version": torch.version.cuda,
            "cuda_available": True, "threads": torch.get_num_threads(),
            "deterministic_algorithms": torch.are_deterministic_algorithms_enabled(),
            "matmul_tf32": torch.backends.cuda.matmul.allow_tf32,
            "cudnn_tf32": torch.backends.cudnn.allow_tf32,
            "cudnn_deterministic": torch.backends.cudnn.deterministic,
            "cudnn_benchmark": torch.backends.cudnn.benchmark,
            "CUBLAS_WORKSPACE_CONFIG": os.environ.get("CUBLAS_WORKSPACE_CONFIG"),
            "dtype": "float32", "AMP": False, "torch_compile": False}
        if "T4" not in result["runtime"]["device_name"]:
            raise RuntimeError("this frozen device contract requires an actual T4")
        result["cost_scope"] = (
            "Actual Linear forward hooks plus output-gradient reached input/weight "
            "contractions. Training dense includes forward. Bias, activations, "
            "normalization, special functions, CE, optimizer, clipping, memory and "
            "semantic decoding are excluded from Linear MAC, not declared free.")
        result["replication_scope"] = (
            "Three pretrained base seeds; modes/arms and requests are paired. "
            "18 trajectories are not 18 independent base trainings.")
        result["selection_scope"] = (
            "Mean IID select native U; all18 training before select, "
            "all18 selections frozen before test/OOD data generation.")

        def dataset(name):
            guard()
            xs, ys = base.dataset(*config.SPLITS[name], device)
            factors = ys[0].reshape(-1, 4, 8).argmax(-1)[:, :3]
            expected_ood = config.SPLITS[name][2]
            if not bool((((factors[:, 0] == 3) & (factors[:, 1] == 3)) == expected_ood).all()):
                raise AssertionError("split support mismatch")
            values = {"factors": asarray(factors),
                      "factor_id": asarray(16 * factors[:, 0] + 4 * factors[:, 1] + factors[:, 2])}
            values.update({f"input_{m}": asarray(x) for m, x in enumerate(xs)})
            values.update({f"target_{m}": asarray(y) for m, y in enumerate(ys)})
            p = output / f"data_{name}.npz"
            np.savez_compressed(p, **values)
            result["data_artifacts"][name] = {**file_record(p),
                                             "requests": len(xs[0]),
                                             "seed": config.SPLITS[name][1]}
            event("data_generated", split=name, requests=len(xs[0]))
            return xs, ys, factors

        train = dataset("train")
        selection = dataset("select")
        permutations = {}
        for seed in config.BASE_SEEDS:
            permutations[seed] = [
                np.random.default_rng(config.shuffle_seed(seed, epoch)).permutation(config.SPLITS["train"][0])
                for epoch in range(1, config.EPOCHS + 1)]
        shuffle_path = output / "shuffle_permutations.npz"
        np.savez_compressed(shuffle_path, **{f"seed_{seed}": np.stack(values)
                                            for seed, values in permutations.items()})
        result["shuffle_artifact"] = file_record(shuffle_path)
        result["shuffle_epoch_hashes"] = {
            str(seed): [ndarray_hash(v) for v in values] for seed, values in permutations.items()}

        def load_model(seed, mode):
            payload = torch.load(original / f"checkpoint_{seed}_{mode}.pt",
                                 map_location="cpu", weights_only=True)
            if payload["width"] != 12 or payload["mode"] != mode:
                raise ValueError("original checkpoint model identity mismatch")
            model = base.Generator(12, mode).to(device)
            model.load_state_dict(payload["generator"], strict=True)
            if sum(p.numel() for p in model.parameters()) != 11512:
                raise AssertionError("original generator parameter count")
            if not all(bool(torch.isfinite(p).all()) for p in model.parameters()):
                raise ArithmeticError("nonfinite original parameter")
            return model

        def new_auxiliary(seed):
            random.seed(config.aux_seed(seed))
            np.random.seed(config.aux_seed(seed))
            torch.manual_seed(config.aux_seed(seed))
            torch.cuda.manual_seed_all(config.aux_seed(seed))
            return nn.Linear(12, 12).to(device)

        checkpoint_paths = {}
        for seed in config.BASE_SEEDS:
            for mode in config.MODES:
                for arm in config.ARMS:
                    guard()
                    key = f"{seed}_{mode}_{arm}"
                    current = {"key": key, "seed": seed, "mode": mode, "arm": arm,
                               "training_complete": False, "selection_complete": False}
                    model, auxiliary = load_model(seed, mode), new_auxiliary(seed)
                    model.train()
                    auxiliary.train()
                    for name, parameter in model.named_parameters():
                        parameter.requires_grad_(config.generator_trainable(name, arm))
                    names = [name for name, p in model.named_parameters() if p.requires_grad]
                    frozen_names = [name for name, p in model.named_parameters() if not p.requires_grad]
                    trainable = [p for p in model.parameters() if p.requires_grad] + list(auxiliary.parameters())
                    count = sum(p.numel() for p in trainable)
                    if count != config.TRAINABLE_PARAMETERS[arm]:
                        raise AssertionError("trainable parameter count mismatch")
                    before_frozen = state_hash(model.state_dict(), set(frozen_names))
                    current.update(trainable_parameter_count=count,
                                   generator_trainable_names=names,
                                   generator_frozen_names=frozen_names,
                                   auxiliary_trainable_names=["weight", "bias"],
                                   initial_generator_sha256=state_hash(model.state_dict()),
                                   initial_auxiliary_sha256=state_hash(auxiliary.state_dict()),
                                   frozen_parameter_sha256=before_frozen,
                                   auxiliary_seed=config.aux_seed(seed),
                                   auxiliary_coefficient=config.LAMBDA[arm])
                    optimizer = torch.optim.AdamW(trainable, **config.OPTIMIZER)
                    meter = ReachableMeter(generator=model, auxiliary=auxiliary)
                    total_meters.append(meter)
                    candidate_states, trace = {}, []
                    def retain_candidate(epoch):
                        candidate_states[str(epoch)] = {
                            "generator": cpu_tree(model.state_dict()),
                            "auxiliary": cpu_tree(auxiliary.state_dict()),
                            "generator_sha256": state_hash(model.state_dict()),
                            "auxiliary_sha256": state_hash(auxiliary.state_dict())}
                    retain_candidate(0)
                    event("training_started", key=key)

                    def fit():
                        step = 0
                        for epoch in range(1, config.EPOCHS + 1):
                            for begin in range(0, config.SPLITS["train"][0], config.BATCH):
                                guard()
                                idx = torch.tensor(permutations[seed][epoch - 1][begin:begin + config.BATCH],
                                                   dtype=torch.long, device=device)
                                xs = [x[idx] for x in train[0]]
                                ys = [y[idx] for y in train[1]]
                                truth = train[2][idx]
                                optimizer.zero_grad(set_to_none=True)
                                first_step_before = meter.snap() if step == 0 else None
                                state = model.initial(xs)
                                primitive = base.losses(state[2], ys)
                                quality = (-primitive).exp()
                                utility = .55 * quality.mean(1) + .45 * quality.prod(1)
                                main_loss = (1 - utility).mean()
                                logits = auxiliary(state[0][0]).reshape(-1, 3, 4)
                                aux_loss = F.cross_entropy(logits.reshape(-1, 4), truth.reshape(-1))
                                loss = main_loss + config.LAMBDA[arm] * aux_loss
                                if not bool(torch.isfinite(loss)):
                                    raise ArithmeticError("nonfinite training loss")
                                loss.backward()
                                if step == 0:
                                    witness = {
                                        **{"generator." + name: p.grad is not None
                                           for name, p in model.named_parameters()},
                                        **{"auxiliary." + name: p.grad is not None
                                           for name, p in auxiliary.named_parameters()}}
                                    current["first_backward_parameter_reachability"] = witness
                                    first_counts = base.difference(first_step_before, meter.snap())
                                    expected_first = {"forward_dense_macs": config.BATCH * 10512,
                                                      "training_dense_macs": config.BATCH * config.TRAIN_REQUEST_MAC[arm],
                                                      "linear_calls": 19}
                                    current["first_backward_hook_counts"] = first_counts
                                    if first_counts != expected_first:
                                        raise AssertionError("first actual backward reach/cost mismatch")
                                    if any(p.grad is None for p in trainable):
                                        raise AssertionError("declared trainable parameter has no gradient")
                                    if any(p.grad is not None for p in model.parameters() if not p.requires_grad):
                                        raise AssertionError("frozen parameter unexpectedly has a gradient")
                                norm = nn.utils.clip_grad_norm_(trainable, config.CLIP_NORM,
                                                                error_if_nonfinite=True, foreach=False)
                                optimizer.step()
                                if not bool(torch.isfinite(torch.cat([p.detach().reshape(-1)
                                                                     for p in trainable])).all()):
                                    raise ArithmeticError("nonfinite parameter after AdamW update")
                                row = torch.stack([loss.detach(), main_loss.detach(), aux_loss.detach(),
                                                   utility.detach().mean(), norm.detach(),
                                                   *primitive.detach().mean(0)])
                                trace.append([epoch, step + 1, begin // config.BATCH, *asarray(row).tolist()])
                                step += 1
                            if epoch in config.CANDIDATES:
                                retain_candidate(epoch)
                        return step

                    steps, training_log = phase(fit, meter)
                    expected = {
                        "forward_dense_macs": config.SPLITS["train"][0] * config.EPOCHS * 10512,
                        "training_dense_macs": config.SPLITS["train"][0] * config.EPOCHS
                                               * config.TRAIN_REQUEST_MAC[arm],
                        "linear_calls": 19 * 320}
                    if any(training_log[name] != value for name, value in expected.items()):
                        raise AssertionError("reached training cost disagrees with frozen ledger")
                    if steps != 320 or len(trace) != 320:
                        raise AssertionError("training update count mismatch")
                    if state_hash(model.state_dict(), set(frozen_names)) != before_frozen:
                        raise AssertionError("frozen generator parameters changed")
                    if set(candidate_states) != {str(e) for e in config.CANDIDATES}:
                        raise AssertionError("missing epoch candidate")
                    trace_values = np.asarray(trace, dtype="float64")
                    trace_path = output / f"training_{key}.npz"
                    np.savez_compressed(trace_path, values=trace_values,
                                        columns=np.asarray(["epoch", "step", "batch", "total_loss",
                                                            "main_loss", "aux_loss", "utility",
                                                            "preclip_norm", "loss_text", "loss_audio",
                                                            "loss_image", "loss_video"]))
                    weight_path = output / f"weights_{key}.pt"
                    torch.save({"seed": seed, "mode": mode, "arm": arm, "width": 12,
                                "candidates": candidate_states,
                                "optimizer_state_final": cpu_tree(optimizer.state_dict()),
                                "trainable_generator_names": names,
                                "frozen_generator_names": frozen_names,
                                "auxiliary_seed": config.aux_seed(seed),
                                "contract_sha256": result["contract_sha256"],
                                "source_sha256": result["source_sha256"],
                                "steps": steps}, weight_path)
                    current.update(training_complete=True, training=training_log,
                                   training_steps=steps, weights=file_record(weight_path),
                                   training_trace=file_record(trace_path),
                                   clipped_steps=int((trace_values[:, 7] > config.CLIP_NORM).sum()),
                                   gradient_norm_max=float(trace_values[:, 7].max()),
                                   final_generator_sha256=state_hash(model.state_dict()),
                                   final_auxiliary_sha256=state_hash(auxiliary.state_dict()),
                                   candidate_hashes={e: {"generator": c["generator_sha256"],
                                                        "auxiliary": c["auxiliary_sha256"]}
                                                     for e, c in candidate_states.items()},
                                   training_hook_ledger=meter.report())
                    result["runs"].append(current)
                    checkpoint_paths[key] = weight_path
                    event("training_finished", key=key, steps=steps)
                    save(output / "result.json", result)
                    meter.remove()
                    del model, auxiliary, optimizer, candidate_states, trainable
                    current = None
        if len(result["runs"]) != 18 or not all(r["training_complete"] for r in result["runs"]):
            raise AssertionError("whole-cohort training incomplete")
        event("all_training_finished", runs=len(result["runs"]))

        # The dictionary is first constructed after all scientific training.
        dictionary_values = dictionary(device)
        tokens, templates, template_factors = dictionary_values
        template_path = output / "semantic_templates.npz"
        np.savez_compressed(template_path, tokens=asarray(tokens),
                            factors=asarray(template_factors),
                            **{f"template_{m}": asarray(t) for m, t in enumerate(templates)})
        result["semantic_templates"] = file_record(template_path)
        for existing in (train, selection):
            ids = 16 * existing[2][:, 0] + 4 * existing[2][:, 1] + existing[2][:, 2]
            if not all(torch.equal(t, templates[m][ids]) for m, t in enumerate(existing[1])):
                raise AssertionError("independent measurement dictionary differs from target law")

        initial_select_reference, frozen_choices = {}, []
        for record in result["runs"]:
            guard()
            key = record["key"]
            payload = torch.load(checkpoint_paths[key], map_location="cpu", weights_only=True)
            if sha(checkpoint_paths[key]) != record["weights"]["sha256"]:
                raise ValueError("trained checkpoint changed before selection")
            model = base.Generator(12, record["mode"]).to(device).eval()
            auxiliary = nn.Linear(12, 12).to(device).eval()
            meter = ReachableMeter(generator=model, auxiliary=auxiliary)
            total_meters.append(meter)
            raw, candidates = {}, []
            event("selection_started", key=key)
            with torch.no_grad():
                for epoch in config.CANDIDATES:
                    candidate = payload["candidates"][str(epoch)]
                    model.load_state_dict(candidate["generator"], strict=True)
                    auxiliary.load_state_dict(candidate["auxiliary"], strict=True)
                    if state_hash(model.state_dict()) != candidate["generator_sha256"]:
                        raise AssertionError("candidate generator hash mismatch")
                    if state_hash(auxiliary.state_dict()) != candidate["auxiliary_sha256"]:
                        raise AssertionError("candidate auxiliary hash mismatch")
                    values, log = phase(lambda: evidence(base, model, auxiliary, selection,
                                                         dictionary_values, config, guard), meter)
                    if log["forward_dense_macs"] != 1024 * 10512 or log["linear_calls"] != 4 * 19:
                        raise AssertionError("candidate evaluation cost mismatch")
                    if log["training_dense_macs"] != 0:
                        raise AssertionError("selection entered gradient mode")
                    if epoch == 0:
                        identity = (record["seed"], record["mode"])
                        if identity not in initial_select_reference:
                            initial_select_reference[identity] = values
                        elif any(not np.array_equal(values[name], initial_select_reference[identity][name])
                                 for name in values):
                            raise AssertionError("paired arms disagree before training on select")
                    raw.update({f"epoch_{epoch}__{name}": v for name, v in values.items()})
                    candidates.append({"epoch": epoch, **summary(values), "execution": log,
                                       "generator_sha256": candidate["generator_sha256"],
                                       "auxiliary_sha256": candidate["auxiliary_sha256"]})
            score = np.asarray([value["utility"] for value in candidates], dtype="float64")
            best_index = int(score.argmax())  # Ascending epochs => earliest exact tie.
            best = candidates[best_index]
            raw.update(candidate_epochs=np.asarray(config.CANDIDATES),
                       selection_scores=score, selected_epoch=np.asarray(best["epoch"]))
            p = output / f"selection_{key}.npz"
            np.savez_compressed(p, **raw)
            record.update(selection_complete=True, selected_epoch=best["epoch"],
                          candidate_selection=candidates, selection_evidence=file_record(p),
                          selection_hook_ledger=meter.report())
            frozen_choices.append({
                "key": key, "seed": record["seed"], "mode": record["mode"], "arm": record["arm"],
                "selected_epoch": best["epoch"], "candidate_scores": score.tolist(),
                "weights_sha256": record["weights"]["sha256"],
                "selected_generator_sha256": best["generator_sha256"],
                "selected_auxiliary_sha256": best["auxiliary_sha256"],
                "selection_evidence_sha256": record["selection_evidence"]["sha256"]})
            event("selection_finished", key=key, epoch=best["epoch"])
            save(output / "result.json", result)
            meter.remove()
            del model, auxiliary, payload, raw
        if len(frozen_choices) != 18 or not all(r["selection_complete"] for r in result["runs"]):
            raise AssertionError("whole-cohort selection incomplete")
        freeze = {"schema": "generator-repair-selection-freeze-v1",
                  "source_sha256": result["source_sha256"],
                  "protocol_sha256": result["protocol_sha256"],
                  "contract_sha256": result["contract_sha256"],
                  "choices": frozen_choices,
                  "test_or_ood_generated": False,
                  "all_training_complete": True,
                  "criterion": "maximum mean select U; earliest epoch exact tie"}
        freeze_path = output / "selection_freeze.json"
        save(freeze_path, freeze)
        result["selection_freeze"] = file_record(freeze_path)
        event("all_selection_frozen", count=18, sha256=sha(freeze_path))
        del initial_select_reference

        # First construction of either new heldout array occurs after the freeze.
        heldouts = {name: dataset(name) for name in ("test", "ood")}
        result["test_data_generated"] = True
        for name, existing in heldouts.items():
            ids = 16 * existing[2][:, 0] + 4 * existing[2][:, 1] + existing[2][:, 2]
            if not all(torch.equal(t, templates[m][ids]) for m, t in enumerate(existing[1])):
                raise AssertionError("heldout target/template disagreement")
        baseline_vectors, trained_vectors = {}, {}
        for seed in config.BASE_SEEDS:
            for mode in config.MODES:
                model = load_model(seed, mode).eval()
                meter = ReachableMeter(generator=model)
                total_meters.append(meter)
                base_key = f"{seed}_{mode}"
                result["original_baselines"][base_key] = {
                    "seed": seed, "mode": mode,
                    "generator_sha256": state_hash(model.state_dict()), "evaluation": {}}
                with torch.no_grad():
                    for split, data in heldouts.items():
                        values, log = phase(lambda: evidence(base, model, None, data,
                                                             dictionary_values, config, guard), meter)
                        if log["forward_dense_macs"] != 1024 * 10368 or log["linear_calls"] != 4 * 18:
                            raise AssertionError("original baseline cost mismatch")
                        if log["training_dense_macs"] != 0:
                            raise AssertionError("original baseline used gradient mode")
                        p = output / f"baseline_{base_key}_{split}.npz"
                        np.savez_compressed(p, **values)
                        result["original_baselines"][base_key]["evaluation"][split] = {
                            **summary(values), "execution": log, "evidence": file_record(p)}
                        baseline_vectors[(seed, mode, split)] = {
                            name: values[name] for name in ("utility", "all4correct", "all4agree",
                                                            "modality_correct")}
                result["original_baselines"][base_key]["hook_ledger"] = meter.report()
                meter.remove()
                del model
                save(output / "result.json", result)

        for record in result["runs"]:
            guard()
            key = record["key"]
            payload = torch.load(checkpoint_paths[key], map_location="cpu", weights_only=True)
            candidate = payload["candidates"][str(record["selected_epoch"])]
            model = base.Generator(12, record["mode"]).to(device).eval()
            auxiliary = nn.Linear(12, 12).to(device).eval()
            model.load_state_dict(candidate["generator"], strict=True)
            auxiliary.load_state_dict(candidate["auxiliary"], strict=True)
            if state_hash(model.state_dict()) != candidate["generator_sha256"]:
                raise AssertionError("selected heldout generator hash mismatch")
            if state_hash(auxiliary.state_dict()) != candidate["auxiliary_sha256"]:
                raise AssertionError("selected heldout auxiliary hash mismatch")
            meter = ReachableMeter(generator=model, auxiliary=auxiliary)
            total_meters.append(meter)
            record["evaluation"] = {}
            with torch.no_grad():
                for split, data in heldouts.items():
                    values, log = phase(lambda: evidence(base, model, auxiliary, data,
                                                         dictionary_values, config, guard), meter)
                    if log["forward_dense_macs"] != 1024 * 10512 or log["linear_calls"] != 4 * 19:
                        raise AssertionError("selected heldout evaluation cost mismatch")
                    if log["training_dense_macs"] != 0:
                        raise AssertionError("selected heldout used gradient mode")
                    p = output / f"heldout_{key}_{split}.npz"
                    np.savez_compressed(p, **values)
                    record["evaluation"][split] = {
                        **summary(values), "execution": log, "evidence": file_record(p)}
                    trained_vectors[(record["seed"], record["mode"], record["arm"], split)] = {
                        name: values[name] for name in ("utility", "all4correct", "all4agree",
                                                        "modality_correct")}
            record["heldout_hook_ledger"] = meter.report()
            event("heldout_finished", key=key)
            meter.remove()
            del model, auxiliary, payload
            save(output / "result.json", result)
        if sha(freeze_path) != result["selection_freeze"]["sha256"]:
            raise AssertionError("selection freeze mutated after heldout")
        if any(set(record.get("evaluation", {})) != {"test", "ood"} for record in result["runs"]):
            raise AssertionError("incomplete selected heldout evaluation")
        result["test_evaluated"] = True
        event("all_heldout_finished", selected_evaluations=36, original_evaluations=12)

        paired, comparisons = {}, []
        for seed in config.BASE_SEEDS:
            for mode in config.MODES:
                for split in ("test", "ood"):
                    original_values = baseline_vectors[(seed, mode, split)]
                    for name, left_arm, right_arm in (
                        ("decoder_minus_original", "decoder_only", None),
                        ("full_minus_decoder", "initial_full", "decoder_only"),
                        ("factor_minus_full", "initial_full_factor", "initial_full")):
                        left = trained_vectors[(seed, mode, left_arm, split)]
                        right = original_values if right_arm is None else trained_vectors[(seed, mode, right_arm, split)]
                        label = f"{seed}_{mode}_{split}_{name}"
                        row = {"seed": seed, "mode": mode, "split": split, "contrast": name}
                        for metric in ("utility", "all4correct", "all4agree", "modality_correct"):
                            delta = left[metric].astype("float64") - right[metric].astype("float64")
                            paired[label + "__" + metric] = delta
                            mean = delta.mean(0)
                            row[metric + "_delta"] = float(mean) if np.ndim(mean) == 0 else mean.tolist()
                        comparisons.append(row)
        paired_path = output / "paired_deltas.npz"
        np.savez_compressed(paired_path, **paired)
        comparison_path = output / "paired_comparisons.json"
        save(comparison_path, {
            "replication_unit": "three base seeds, separately within mode; requests and arms are paired",
            "rows": comparisons,
            "warning": "Descriptive contrasts; no significance gate, no independence claim for18 arms."})
        result["paired_deltas"] = file_record(paired_path)
        result["paired_comparisons"] = file_record(comparison_path)
        plan = config.planned_cost()
        actual = {
            "all_forward_dense_macs": sum(m.forward for m in total_meters),
            "training_forward_dense_macs": sum(m.train_forward for m in total_meters),
            "training_backward_dense_macs": sum(m.backward for m in total_meters),
            "all_forward_backward_dense_macs": sum(m.forward + m.backward for m in total_meters),
            "all_linear_calls": sum(m.calls for m in total_meters),
            "optimizer_steps": sum(r["training_steps"] for r in result["runs"]),
            "parameter_update_entries": sum(r["training_steps"] * r["trainable_parameter_count"]
                                             for r in result["runs"])}
        if any(actual[name] != plan[name] for name in actual):
            raise AssertionError("whole-cohort actual cost/steps disagree with prospective ledger")
        guard()
        result["actual_cost"] = actual
        result["planned_cost"] = plan
        result["complete"] = True
    except Exception as exc:
        result["failure"] = {"type": type(exc).__name__, "message": str(exc),
                             "traceback": traceback.format_exc()}
        if current is not None:
            result["partial_run"] = current
            # Preserve the current trace/checkpoints, without treating it as a completed run.
            try:
                if "trace" in locals():
                    p = output / "partial_training_trace.npz"
                    np.savez_compressed(p, values=np.asarray(trace, dtype="float64"))
                    result["partial_training_trace"] = file_record(p)
                if "candidate_states" in locals() and "model" in locals():
                    p = output / "partial_weights.pt"
                    torch.save({"candidates": candidate_states,
                                "current_generator": cpu_tree(model.state_dict()),
                                "current_auxiliary": cpu_tree(auxiliary.state_dict()),
                                "optimizer": cpu_tree(optimizer.state_dict())}, p)
                    result["partial_weights"] = file_record(p)
            except Exception as partial_error:
                result["partial_save_error"] = str(partial_error)
    finally:
        for meter in total_meters:
            meter.remove()
        if device is not None:
            base.sync(device)
            result["peak_cuda_allocated_bytes"] = torch.cuda.max_memory_allocated(device)
            result["peak_cuda_reserved_bytes"] = torch.cuda.max_memory_reserved(device)
        result["elapsed_seconds"] = time.perf_counter() - started
        result["cpu_process_seconds"] = time.process_time() - started_cpu
        result["all_executed_hook_cost"] = {
            "forward_dense_macs": sum(m.forward for m in total_meters),
            "training_forward_dense_macs": sum(m.train_forward for m in total_meters),
            "reached_backward_dense_macs": sum(m.backward for m in total_meters),
            "linear_calls": sum(m.calls for m in total_meters)}
        save(output / "result.json", result)
        files = [{"path": p.name, "bytes": p.stat().st_size, "sha256": sha(p)}
                 for p in sorted(output.iterdir())
                 if p.is_file() and p.name != "artifact-manifest.json" and p.suffix != ".tmp"]
        save(output / "artifact-manifest.json", {
            "schema": "hepta-artifact-manifest-v1", "request_id": args.request_id,
            "complete": result["complete"], "files": files})
    print(json.dumps({"complete": result["complete"], "runs": len(result["runs"]),
                      "test_evaluated": result["test_evaluated"],
                      "elapsed_seconds": result["elapsed_seconds"],
                      "output": str(output)}))
    return 0 if result["complete"] else 4


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-source", required=True)
    parser.add_argument("--base-results", required=True)
    parser.add_argument("--contract-source", required=True)
    parser.add_argument("--protocol", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--request-id", default="ndu-generator-repair-20261214-v1")
    parser.add_argument("--max-seconds", type=float, default=480)
    raise SystemExit(main(parser.parse_args()))



