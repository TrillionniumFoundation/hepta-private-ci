"""Fixed-protocol fitting; this entry point never opens the test split."""
import argparse
import json
import time
import traceback
from pathlib import Path
import numpy as np
import torch
from .data import PROTOCOL, digest
from .models import Classifier
from .fit import optimize
from .shared import (source_identities, profile, synchronize, write_json, load_split,
                     metrics, state_arrays, save_checkpoint, load_checkpoint,
                     body_changes, forward_batches)


def train(arm, seed, data_directory, destination, device):
    destination = Path(destination).resolve()
    destination.mkdir(parents=True, exist_ok=False)
    protocol = json.loads(PROTOCOL.read_text())
    if arm not in protocol["arms"] or seed not in protocol["seeds"]:
        raise ValueError("arm/seed outside the frozen protocol")
    report = {"schema": "hepta.hcsn.event-encoder.fit.v1", "arm": arm, "seed": seed,
              "source": source_identities(), "protocol": protocol, "profile": profile(device),
              "status": "running", "test_opened": False, "candidates": [], "timings": {},
              "optimizer_steps": 0, "body_backward_steps": 0, "readout_backward_steps": 0,
              "optimizer_attempts": 0, "linear_solves": 0, "linear_solve_attempts": 0}
    arrays = {}
    started = time.perf_counter()

    def flush():
        write_json(destination / "TRAIN.json", report)

    flush()
    model = None
    try:
        phase = time.perf_counter()
        x, y, subjects, manifest = load_split(data_directory, "train", device)
        xv, yv, subjects_v, _ = load_split(data_directory, "validation", device)
        if set(subjects) & set(subjects_v):
            raise ValueError("training and validation subjects overlap")
        synchronize(device)
        report["timings"]["data_load_and_transfer"] = time.perf_counter() - phase
        report["data_manifest_sha256"] = digest(Path(data_directory) / "DATA.json")
        report["used_splits"] = {k: manifest["splits"][k] for k in ("train", "validation")}
        phase = time.perf_counter()
        model = Classifier(arm, seed).to(device)
        initial = state_arrays(model)
        synchronize(device)
        report["timings"]["initialization"] = time.perf_counter() - phase
        report["parameters"] = model.parameter_counts()
        phase = time.perf_counter()
        report["initial_checkpoint"] = save_checkpoint(model, destination / "initial.npz")
        report["timings"]["initial_checkpoint_io"] = time.perf_counter() - phase
        if str(device).startswith("cuda"):
            torch.cuda.reset_peak_memory_stats(device)
            report["cuda_resident_bytes_before_learning"] = torch.cuda.memory_allocated(device)
        best = None

        def candidate(number, logits, details):
            nonlocal best
            row = dict(index=number, validation=metrics(logits, yv, subjects_v), **details)
            arrays[f"validation_logits_{number}"] = logits.detach().cpu().numpy()
            report["candidates"].append(row)
            phase_io = time.perf_counter()
            artifact = save_checkpoint(model, destination / f"candidate_{number:02d}.npz")
            row["checkpoint"] = artifact
            row["checkpoint_io_seconds"] = time.perf_counter() - phase_io
            score = (row["validation"]["accuracy"], -row["validation"]["cross_entropy"])
            if best is None or score > best[0]:
                best = score, number, artifact
                report["selected"] = {"candidate": number, "checkpoint": artifact}
            flush()

        optimize(model, x, y, xv, protocol, report, arrays, candidate, device)
        finalize_selection(model, best, initial, xv, yv, subjects_v, protocol,
                           report, arrays, destination, device)
        report["source_unchanged"] = source_identities() == report["source"]
        if not report["source_unchanged"]:
            raise RuntimeError("source changed during fit")
        report["status"] = "complete"
    except Exception:
        report["status"] = "failed"
        report["exception"] = traceback.format_exc()
        if model is not None:
            try:
                report["partial_checkpoint"] = save_checkpoint(model, destination / "failed_partial.npz")
            except Exception:
                report["partial_checkpoint_error"] = traceback.format_exc()
    finally:
        np.savez_compressed(destination / "validation_outputs.npz", **arrays)
        report["validation_outputs_sha256"] = digest(destination / "validation_outputs.npz")
        if str(device).startswith("cuda"):
            report["cuda_peak_allocated_bytes"] = torch.cuda.max_memory_allocated(device)
        report["total_wall_seconds"] = time.perf_counter() - started
        flush()
    return report


def finalize_selection(model, best, initial, xv, yv, subjects, protocol,
                       report, arrays, destination, device):
    phase = time.perf_counter()
    load_checkpoint(model, destination / best[2]["path"], best[2]["sha256"])
    report["timings"]["selected_checkpoint_reload"] = time.perf_counter() - phase
    report["selected_body_changes"] = body_changes(initial, model)
    frozen = report["arm"] in ("hcsn_frozen_head", "hcsn_ridge", "raw_ridge")
    if frozen and any(v["changed_elements"] for v in report["selected_body_changes"].values()):
        raise ArithmeticError("frozen body changed")
    phase = time.perf_counter()
    selected_logits = forward_batches(model, xv)
    synchronize(device)
    report["timings"]["selected_full_consumer_validation"] = time.perf_counter() - phase
    saved = arrays[f"validation_logits_{best[1]}"]
    if not np.allclose(selected_logits.detach().cpu().numpy(), saved, atol=2e-5, rtol=2e-4):
        raise ArithmeticError("cold full-consumer validation differs from selected candidate")
    phase = time.perf_counter()
    report["calibration"] = [{"temperature": t, "validation": metrics(selected_logits, yv, subjects, t)}
                              for t in protocol["temperature_grid"]]
    report["selected_temperature"] = min(report["calibration"], key=lambda r: r["validation"]["cross_entropy"])["temperature"]
    report["timings"]["temperature_selection"] = time.perf_counter() - phase
    arrays["selected_validation_logits"] = selected_logits.detach().cpu().numpy()
    arrays["validation_labels"] = yv.detach().cpu().numpy()
    arrays["validation_subjects"] = subjects


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--arm", required=True)
    parser.add_argument("--seed", required=True, type=int)
    parser.add_argument("--data", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--device", default="cuda")
    args = parser.parse_args()
    torch.set_num_threads(2)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.benchmark = False
    result = train(args.arm, args.seed, args.data, args.output, args.device)
    print(json.dumps({"status": result["status"], "arm": args.arm, "seed": args.seed,
                      "wall_seconds": result["total_wall_seconds"], "error": result.get("exception")}), flush=True)
    raise SystemExit(0 if result["status"] == "complete" else 1)
