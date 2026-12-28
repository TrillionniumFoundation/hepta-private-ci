"""Run one immutable acoustic encoder configuration and retain all outcomes."""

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
from torch.nn import functional as functional

from speech_boundary_models import make_model


ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")


def flattened(parameters, gradient=False):
    parts = [(p.grad if gradient else p).detach().cpu().numpy().ravel().copy()
             for p in parameters]
    return np.concatenate(parts)


def load_split(path):
    with np.load(path, allow_pickle=False) as archive:
        result = {key: archive[key].copy() for key in archive.files}
    if result["x"].shape[1:] != (6, 16) or not np.isfinite(result["x"]).all():
        raise ValueError("finite fixed six-frame acoustic features required")
    return result


def require_finite(value, context):
    if not torch.isfinite(value).all().item():
        raise ValueError("nonfinite "+context)


def evaluate(model, split, mean, scale, batch_size, time_budget):
    model.eval()
    probabilities, predictions, raw_logits, event_counts, event_samples, per_cell_events = [], [], [], [], [], []
    loss_sum = 0.
    with torch.no_grad():
        for offset in range(0, len(split["y"]), batch_size):
            time_budget()
            features = torch.from_numpy((split["x"][offset:offset+batch_size].astype(np.float64)-mean)/scale)
            labels = torch.from_numpy(split["y"][offset:offset+batch_size].astype(np.int64))
            logits, diagnostics = model(features)
            require_finite(logits, "evaluation logits")
            model.validate_execution()
            probabilities.append(torch.softmax(logits, dim=-1).cpu().numpy())
            raw_logits.append(logits.cpu().numpy())
            predictions.append(logits.argmax(dim=-1).cpu().numpy())
            loss_sum += float(functional.cross_entropy(logits, labels, reduction="sum"))
            if diagnostics:
                event_counts.extend(diagnostics.get("downcrossings", diagnostics.get("spikes")).cpu().tolist())
                event_samples.extend(diagnostics["event_samples"].cpu().tolist())
                per_cell_events.append(diagnostics["per_cell_events"].cpu().numpy())
    probability = np.concatenate(probabilities)
    prediction = np.concatenate(predictions)
    accuracy = float(np.mean(prediction == split["y"]))
    confusion = np.zeros((10, 10), dtype=np.int64)
    np.add.at(confusion, (split["y"], prediction), 1)
    speaker_scores = {str(speaker): float(np.mean(prediction[split["speaker"] == speaker]
                          == split["y"][split["speaker"] == speaker]))
                      for speaker in np.unique(split["speaker"])}
    metrics = {"samples": len(prediction), "accuracy": accuracy,
               "cross_entropy": loss_sum/len(prediction),
               "confusion": confusion.tolist(), "speaker_accuracy": speaker_scores}
    if event_counts:
        metrics.update({"total_events": int(sum(event_counts)),
                        "samples_with_event": int(sum(event_samples)),
                        "event_sample_fraction": float(np.mean(event_samples)),
                        "mean_active_unit_fraction": float(np.mean(np.concatenate(per_cell_events) > 0))})
    arrays = {"labels": split["y"], "probabilities": probability,
              "logits": np.concatenate(raw_logits),
              "predictions": prediction, "speaker": split["speaker"], "record": split["record"]}
    if per_cell_events:
        arrays["event_counts"] = np.concatenate(per_cell_events)
    return metrics, arrays


def run(args):
    started = time.perf_counter()
    protocol = json.loads(args.protocol.read_text())
    for name, expected in protocol["source_sha256"].items():
        if sha(ROOT/name) != expected:
            raise ValueError("frozen source mismatch: "+name)
    for name, expected in protocol["data_sha256"].items():
        if sha(args.data_dir/name) != expected:
            raise ValueError("frozen data mismatch: "+name)
    if args.seed not in protocol["seeds"] or args.model not in protocol["models"]:
        raise ValueError("configuration not in frozen protocol")
    args.output_dir.mkdir(parents=True, exist_ok=False)
    progress = args.output_dir/"progress.jsonl"

    def record(value):
        row = {"elapsed_seconds": time.perf_counter()-started, **value}
        with progress.open("a") as stream:
            stream.write(json.dumps(row, allow_nan=False)+"\n")
            stream.flush()

    def time_budget():
        if time.perf_counter()-started > protocol["cooperative_seconds"]:
            raise TimeoutError("predeclared cooperative execution budget")

    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    torch.set_default_dtype(torch.float64)
    torch.manual_seed(args.seed)
    configuration = {"model": args.model, "seed": args.seed,
                     "protocol_sha256": sha(args.protocol), "device": "cpu",
                     "dtype": "float64", "threads": torch.get_num_threads(),
                     "torch": torch.__version__, "numpy": np.__version__,
                     "python": sys.version, "platform": platform.platform()}
    write_json(args.output_dir/"configuration.json", configuration)
    train = load_split(args.data_dir/"new_cal.npz")
    mean = train["x"].astype(np.float64).mean(axis=(0, 1))
    scale = np.maximum(train["x"].astype(np.float64).std(axis=(0, 1)), 1e-6)
    train_x = torch.from_numpy((train["x"].astype(np.float64)-mean)/scale)
    train_y = torch.from_numpy(train["y"].astype(np.int64))
    write_json(args.output_dir/"normalization.json", {"mean": mean.tolist(), "scale": scale.tolist(),
               "fit_samples": len(train_y), "fit_split": "new_cal", "fit_axes": [0, 1]})
    model = make_model(args.model, ROOT/"reference/liquidity_field_table_v1.json",
                       protocol["substeps_per_frame"]).to(dtype=torch.float64, device="cpu")
    parameters = list(model.parameters())
    layout, offset = [], 0
    for name, parameter in model.named_parameters():
        count = parameter.numel()
        layout.append({"name": name, "shape": list(parameter.shape), "offset": offset, "count": count})
        offset += count
    if offset != protocol["parameter_counts"][args.model]:
        raise ValueError("trainable parameter count differs from protocol")
    write_json(args.output_dir/"parameter_layout.json", layout)
    initial = flattened(parameters)
    optimizer = torch.optim.Adam(parameters, lr=protocol["learning_rate"],
        betas=tuple(protocol["adam_betas"]), eps=protocol["adam_epsilon"],
        weight_decay=0., foreach=False, fused=False)
    schedule = np.load(ROOT/"learning/speech_batch_schedule_v1.npy", allow_pickle=False)
    batch_indices = schedule[protocol["seeds"].index(args.seed)]
    gradients, raw_gradients, parameter_trace = [], [], [initial.copy()]
    gradient_nonzero = np.zeros(len(parameters), dtype=np.int64)
    summary = {"configuration": configuration, "status": "incomplete", "updates": 0,
               "parameter_count": offset, "data_reads": ["new_cal"]}
    record({"phase": "training_start", "parameter_count": offset})
    training_started = time.perf_counter()
    try:
        for iteration, indices in enumerate(batch_indices, start=1):
            time_budget()
            model.train()
            optimizer.zero_grad(set_to_none=True)
            logits, _ = model(train_x[indices.astype(np.int64)])
            require_finite(logits, "training logits")
            loss = functional.cross_entropy(logits, train_y[indices.astype(np.int64)])
            require_finite(loss, "training loss")
            loss.backward()
            for i, parameter in enumerate(parameters):
                if parameter.grad is None:
                    raise ValueError("a trainable parameter is disconnected from loss")
                require_finite(parameter.grad, "training gradient")
                gradient_nonzero[i] += int(torch.count_nonzero(parameter.grad).item() > 0)
            model.validate_execution()
            raw_gradient = flattened(parameters, gradient=True)
            raw_norm = float(torch.nn.utils.clip_grad_norm_(parameters, protocol["gradient_norm_max"],
                                                           error_if_nonfinite=True, foreach=False))
            gradient = flattened(parameters, gradient=True)
            optimizer.step()
            current = flattened(parameters)
            if not np.isfinite(current).all():
                raise ValueError("nonfinite updated parameter")
            gradients.append(gradient)
            raw_gradients.append(raw_gradient)
            parameter_trace.append(current)
            summary["updates"] = iteration
            record({"phase": "update", "iteration": iteration, "batch_loss": float(loss.detach()),
                    "raw_gradient_l2": raw_norm, "effective_gradient_l2": float(np.linalg.norm(gradient)),
                    "parameter_sha256": hashlib.sha256(current.tobytes()).hexdigest(),
                    "gradient_sha256": hashlib.sha256(gradient.tobytes()).hexdigest()})
        summary["training_seconds"] = time.perf_counter()-training_started
        summary["parameter_blocks_with_nonzero_gradient"] = {
            item["name"]: int(count) for item, count in zip(layout, gradient_nonzero)}
        summary["parameter_update_l2"] = float(np.linalg.norm(parameter_trace[-1]-initial))
        record({"phase": "training_complete", "updates": summary["updates"]})
        metrics = {}
        for split_name in ("new_cal", "new_dev", "new_test"):
            time_budget()
            if split_name == "new_cal":
                split = train
            else:
                split = load_split(args.data_dir/(split_name+".npz"))
                summary["data_reads"].append(split_name)
            record({"phase": "final_evaluation_start", "split": split_name})
            metrics[split_name], arrays = evaluate(model, split, mean, scale,
                                                   protocol["evaluation_batch_size"], time_budget)
            np.savez_compressed(args.output_dir/(split_name+"_predictions.npz"), **arrays)
            record({"phase": "final_evaluation_complete", "split": split_name, **metrics[split_name]})
        summary["metrics"] = metrics
        summary["execution_diagnostics"] = model.validate_execution()
        summary["complete"] = summary["updates"] == protocol["updates"]
        summary["classification_gate_pass"] = metrics["new_test"]["accuracy"] >= protocol["test_accuracy_gate"]
        summary["status"] = "complete" if summary["complete"] else "incomplete"
    except BaseException as error:
        summary["error"] = {"type": type(error).__name__, "message": str(error),
                            "traceback": traceback.format_exc()}
        record({"phase": "failed", "error": summary["error"]})
    finally:
        np.savez_compressed(args.output_dir/"updates.npz", parameters=np.stack(parameter_trace),
                            raw_gradients=np.stack(raw_gradients) if raw_gradients else np.empty((0, offset)),
                            effective_gradients=np.stack(gradients) if gradients else np.empty((0, offset)),
                            batch_indices=batch_indices[:len(gradients)])
        final_parameters = {name: parameter.detach().cpu().numpy().copy()
                            for name, parameter in model.named_parameters()}
        np.savez_compressed(args.output_dir/"final_parameters.npz", **final_parameters)
        summary["method_seconds"] = time.perf_counter()-started
        summary["peak_rss_bytes"] = int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)*1024
        summary["source_sha256"] = protocol["source_sha256"]
        summary["data_sha256"] = protocol["data_sha256"]
        write_json(args.output_dir/"summary.json", summary)
    print(json.dumps({key: summary.get(key) for key in
                      ("status", "updates", "classification_gate_pass", "method_seconds", "error")}, indent=2))
    if summary["status"] != "complete":
        raise SystemExit(1)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--seed", required=True, type=int)
    run(parser.parse_args())


if __name__ == "__main__":
    main()
