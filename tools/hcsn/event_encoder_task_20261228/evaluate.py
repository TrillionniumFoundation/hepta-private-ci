"""Freeze every configured fit before opening the official test partition."""
import argparse
import json
import time
import traceback
from pathlib import Path
import numpy as np
import torch
from .data import PROTOCOL, digest
from .models import Classifier
from .selection import validate_complete
from .shared import (source_identities, profile, synchronize, write_json, load_split,
                     metrics, load_checkpoint, forward_batches)


def selection_records(runs, data):
    runs = Path(runs)
    protocol = json.loads(PROTOCOL.read_text())
    sources = source_identities()
    _, labels, subjects, manifest = load_split(data, "validation", "cpu")
    data_identity = digest(Path(data) / "DATA.json")
    records = []
    for seed in protocol["seeds"]:
        for arm in protocol["arms"]:
            relative = f"{arm}_seed{seed}"
            path = runs / relative / "TRAIN.json"
            record = json.loads(path.read_text())
            if record["status"] not in ("complete", "failed"):
                raise ValueError("a configured fit has not finished: " + relative)
            if record["arm"] != arm or record["seed"] != seed or record["source"] != sources or record["test_opened"]:
                raise ValueError("fit identity or test-isolation mismatch")
            item = {"directory": relative, "train_sha256": digest(path), "status": record["status"],
                    "arm": arm, "seed": seed, "profile": record["profile"]}
            if record["status"] == "complete":
                if record["data_manifest_sha256"] != data_identity:
                    raise ValueError("fit prepared data identity differs")
                selected = validate_complete(record, runs / relative, protocol,
                                             labels, subjects, manifest)
                item.update(checkpoint=selected, temperature=record["selected_temperature"],
                            data_manifest_sha256=record["data_manifest_sha256"])
            records.append(item)
    return {"schema": "hepta.hcsn.event-encoder.frozen-selections.v1", "source": sources,
            "protocol_sha256": digest(PROTOCOL), "records": records, "test_opened": False}


def freeze(runs, destination, data):
    started = time.perf_counter()
    destination = Path(destination)
    if destination.exists():
        raise FileExistsError(destination)
    cost_path = destination.with_name(destination.name + ".cost.json")
    if cost_path.exists():
        raise FileExistsError(cost_path)
    try:
        frozen = selection_records(runs, data)
        write_json(destination, frozen)
    except Exception:
        write_json(cost_path, {"status": "failed", "seconds": time.perf_counter() - started,
                               "exception": traceback.format_exc()})
        raise
    write_json(cost_path, {"status": "complete", "selection_sha256": digest(destination),
                          "seconds": time.perf_counter() - started})
    return frozen


def evaluate(runs, selections, data, output, device):
    started = time.perf_counter()
    runs, selections, output = Path(runs), Path(selections), Path(output)
    output.mkdir(parents=True, exist_ok=False)
    current = profile(device)
    report = {"schema": "hepta.hcsn.event-encoder.test.v1", "selection_sha256": digest(selections),
              "source": source_identities(), "profile": current, "records": [],
              "status": "running", "test_open_attempted": False}
    arrays = {}
    write_json(output / "TEST.json", report)
    try:
        frozen = json.loads(selections.read_text())
        if frozen != selection_records(runs, data):
            raise ValueError("selection does not match all frozen configured fits")
        if not any(item["status"] == "complete" for item in frozen["records"]):
            raise ValueError("no completed fitted model to evaluate")
        for item in frozen["records"]:
            if item["status"] == "complete":
                for key in ("torch", "numpy", "device_name", "cuda_version", "hip_version",
                            "tf32_matmul", "cudnn_allow_tf32", "matmul_precision"):
                    if item["profile"][key] != current[key]:
                        raise ValueError("evaluation execution profile differs: " + key)
        report["pretest_consistency_seconds"] = time.perf_counter() - started
        phase = time.perf_counter()
        report["test_open_attempted"] = True
        x, y, subjects, manifest = load_split(data, "test", device)
        synchronize(device)
        report["data_load_and_transfer_seconds"] = time.perf_counter() - phase
        report["test_split"] = manifest["splits"]["test"]
        data_identity = digest(Path(data) / "DATA.json")
        for item in frozen["records"]:
            row = {"arm": item["arm"], "seed": item["seed"], "fit_status": item["status"]}
            report["records"].append(row)
            if item["status"] == "failed":
                row["evaluation_status"] = "not_evaluated_failed_fit"
                continue
            directory = runs / item["directory"]
            if digest(directory / "TRAIN.json") != item["train_sha256"] or data_identity != item["data_manifest_sha256"]:
                raise ValueError("fit or data changed after selection freeze")
            phase = time.perf_counter()
            model = Classifier(item["arm"], item["seed"]).to(device)
            checkpoint = item["checkpoint"]
            load_checkpoint(model, directory / checkpoint["path"], checkpoint["sha256"])
            synchronize(device)
            row["initialization_and_checkpoint_load_seconds"] = time.perf_counter() - phase
            phase = time.perf_counter()
            logits = forward_batches(model, x)
            synchronize(device)
            row["test_forward_seconds"] = time.perf_counter() - phase
            arrays[item["directory"]] = logits.detach().cpu().numpy()
            row["raw"] = metrics(logits, y, subjects)
            row["temperature"] = item["temperature"]
            row["calibrated"] = metrics(logits, y, subjects, item["temperature"])
            row["evaluation_status"] = "complete"
            write_json(output / "TEST.json", report)
            del model, logits
        arrays["labels"], arrays["subjects"] = y.detach().cpu().numpy(), subjects
        report["source_unchanged"] = source_identities() == report["source"]
        report["status"] = "complete" if report["source_unchanged"] else "failed_source_change"
    except Exception:
        report["status"] = "failed"
        report["exception"] = traceback.format_exc()
    finally:
        np.savez_compressed(output / "test_logits.npz", **arrays)
        report["test_logits_sha256"] = digest(output / "test_logits.npz")
        report["total_wall_seconds"] = time.perf_counter() - started
        write_json(output / "TEST.json", report)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("freeze", "evaluate"))
    parser.add_argument("--runs", required=True)
    parser.add_argument("--selections", required=True)
    parser.add_argument("--data", required=True)
    parser.add_argument("--output")
    parser.add_argument("--device", default="cuda")
    args = parser.parse_args()
    torch.set_num_threads(2)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.benchmark = False
    result = freeze(args.runs, args.selections, args.data) if args.mode == "freeze" else evaluate(
        args.runs, args.selections, args.data, args.output, args.device)
    print(json.dumps({"mode": args.mode, "records": len(result["records"]), "status": result.get("status", "frozen")}), flush=True)
    raise SystemExit(0 if result.get("status", "complete") == "complete" else 1)
