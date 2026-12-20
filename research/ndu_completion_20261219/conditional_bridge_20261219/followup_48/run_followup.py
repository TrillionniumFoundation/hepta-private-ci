"""Prospective participant-disjoint evaluation of already frozen checkpoints."""
import argparse
from datetime import datetime
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import time
from zoneinfo import ZoneInfo

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import bridge


def need(condition, message):
    if not condition:
        raise ValueError(message)


def identity(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def read(path):
    return json.loads(path.read_text())


def save(path, value):
    with path.open("x") as f:
        json.dump(value, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write("\n")


def admit_source():
    freeze = read(HERE / "SOURCE_MANIFEST.json")
    for item in freeze["artifacts"]:
        need(identity(HERE / item["path"]) == {k: item[k] for k in ("bytes", "sha256")}, item["path"])
    return read(HERE / "PLAN.json")


def select(args, plan):
    source_path = HERE.parent.parent / "generative_controller/new_cohort/select_cohort.py"
    spec = importlib.util.spec_from_file_location("frozen_original_selector", source_path)
    selector = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(selector)
    args.out.mkdir(parents=True, exist_ok=False)
    started = datetime.now(ZoneInfo("America/New_York")).isoformat()
    wall = time.perf_counter()
    try:
        selection_plan = plan["selection"]
        exclusions = read(HERE / "EXCLUSIONS.json")
        identities = selector.fetch_sources(selection_plan, args.source_dir)
        rows = selector.load_rows(selection_plan, args.source_dir)
        selected, counts, participants = selector.select(rows, selection_plan, exclusions)
        chosen = selected["prospective"]
        need(len(chosen) == 48 and len(participants["prospective"]) == 6, "fixed selection quota")
        need(set(participants["prospective"]).isdisjoint(exclusions["participants"]), "participant leakage")
        inputs, targets = [], []
        for index, row in enumerate(chosen):
            inputs.append({"packet_index": index, "damaged_text": row["damaged"],
                           "input_bytes": len(row["damaged"].encode("ascii")),
                           "input_sha256": hashlib.sha256(row["damaged"].encode("ascii")).hexdigest()})
            targets.append({"packet_index": index, "target_text": row["narration"],
                            "participant_id": row["participant_id"], "narration_id": row["narration_id"],
                            "video_id": row["video_id"], "source_filename": row["source_filename"]})
        (args.out / "scoring_only").mkdir(mode=0o700)
        save(args.out / "INPUTS.json", {"schema": "hepta.ndu.prospective-inputs.v1", "packets": inputs,
                                       "experimental_split": "prospective", "target_content_included": False})
        target_path = args.out / "scoring_only/TARGETS_prospective.json"
        save(target_path, {"schema": "hepta.ndu.prospective-targets.v1", "packets": targets,
                           "experimental_split": "prospective", "source_license": "CC BY-NC 4.0"})
        target_path.chmod(0o600)
        manifest = {"schema": "hepta.ndu.prospective-selection.v1", "started_at": started,
                    "finished_at": datetime.now(ZoneInfo("America/New_York")).isoformat(),
                    "source_freeze_commit": args.source_freeze_commit, "sources": identities,
                    "source_manifest": identity(HERE / "SOURCE_MANIFEST.json"),
                    "plan": identity(HERE / "PLAN.json"), "exclusions": identity(HERE / "EXCLUSIONS.json"),
                    "selection_counts": counts, "participants": participants,
                    "rows": len(inputs), "model_calls": 0, "selection_wall_seconds": time.perf_counter() - wall,
                    "artifacts": [{"path": name, **identity(args.out / name)} for name in
                                  ("INPUTS.json", "scoring_only/TARGETS_prospective.json")]}
        save(args.out / "SELECTION_MANIFEST.json", manifest)
        print(json.dumps({"passed": True, "rows": len(inputs), "participants": participants,
                          "selection_counts": counts, "manifest": identity(args.out / "SELECTION_MANIFEST.json")}))
    except Exception as error:
        save(args.out / "SELECTION_FAILURE.json", {"type": type(error).__name__, "message": str(error),
                                                    "counts": getattr(error, "selection_counts", None)})
        raise


def generate(args, plan):
    args.out.mkdir(parents=True, exist_ok=False)
    total_wall, total_cpu = time.perf_counter(), time.process_time()
    manifest = read(args.selection / "SELECTION_MANIFEST.json")
    need(manifest["plan"] == identity(HERE / "PLAN.json"), "selection plan identity")
    need(manifest["source_manifest"] == identity(HERE / "SOURCE_MANIFEST.json"), "selection source identity")
    expected = next(x for x in manifest["artifacts"] if x["path"] == "INPUTS.json")
    need(identity(args.selection / "INPUTS.json") == {k: expected[k] for k in ("bytes", "sha256")}, "input identity")
    inputs = read(args.selection / "INPUTS.json")["packets"]
    need(len(inputs) == 48, "input quota")
    need(plan["arms"] == list(plan["models"]) == ["initial", "conditional_nll", "ndu"], "frozen model order")
    models = {}
    for name in plan["arms"]:
        frozen = plan["models"][name]
        path = args.models / (name + ".npz")
        need(identity(path) == frozen, "model identity: " + name)
        with np.load(path, allow_pickle=False) as checkpoint:
            logits = checkpoint["logits"]
            need(logits.shape == (9025, 94) and np.isfinite(logits).all(), "model shape or nonfinite values")
            models[name] = bridge.probabilities(logits)
    prepare_wall, prepare_cpu = time.perf_counter() - total_wall, time.process_time() - total_cpu
    started = datetime.now(ZoneInfo("America/New_York")).isoformat()
    wall, cpu, outputs = time.perf_counter(), time.process_time(), []
    for arm, probabilities in models.items():
        for packet in inputs:
            need(hashlib.sha256(packet["damaged_text"].encode("ascii")).hexdigest() == packet["input_sha256"], "packet binding")
            topology = bridge.Topology(packet["damaged_text"])
            for mode in plan["generation"]["modes"]:
                seeds = [0] if mode == "map" else plan["generation"]["sample_seeds"]
                for base_seed in seeds:
                    seed = base_seed + plan["generation"]["seed_offset"] + 100 * packet["packet_index"]
                    start_wall, start_cpu = time.perf_counter(), time.process_time()
                    text = bridge.generate(probabilities, topology, mode, seed)
                    outputs.append({"arm": arm, "split": "prospective", "packet_index": packet["packet_index"],
                                    "mode": mode, "base_seed": base_seed, "seed": seed, "text": text,
                                    "input_sha256": packet["input_sha256"],
                                    "wall_seconds": time.perf_counter() - start_wall,
                                    "cpu_seconds": time.process_time() - start_cpu})
    need(len(outputs) == 1008, "output quota")
    save(args.out / "OUTPUTS.json", {"schema": "hepta.ndu.prospective-outputs.v1", "rows": outputs})
    save(args.out / "RUN_RECEIPT.json", {"started_at": started,
                                        "finished_at": datetime.now(ZoneInfo("America/New_York")).isoformat(),
                                        "wall_seconds": time.perf_counter() - wall,
                                        "cpu_seconds": time.process_time() - cpu, "training_steps": 0,
                                        "preparation_wall_seconds": prepare_wall, "preparation_cpu_seconds": prepare_cpu,
                                        "total_wall_seconds": time.perf_counter() - total_wall,
                                        "total_cpu_seconds": time.process_time() - total_cpu,
                                        "cost_scope": "total includes input admission, checkpoint loading and generation; receipt/seal writes excluded",
                                        "targets_opened": False, "selection": identity(args.selection / "SELECTION_MANIFEST.json"),
                                        "models": plan["models"], "python": sys.version, "numpy": np.__version__})
    save(args.out / "FIXED_BEFORE_SCORING.json", {"schema": "hepta.ndu.prospective-fixed.v1", "rows": len(outputs),
                                                "targets_opened": False, "plan": identity(HERE / "PLAN.json"),
                                                "source_manifest": identity(HERE / "SOURCE_MANIFEST.json"),
                                                "artifacts": [{"path": name, **identity(args.out / name)} for name in
                                                              ("OUTPUTS.json", "RUN_RECEIPT.json")]})
    print(json.dumps({"passed": True, "outputs": len(outputs), "fixed": identity(args.out / "FIXED_BEFORE_SCORING.json")}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["select", "generate"])
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--source-dir", type=Path)
    parser.add_argument("--source-freeze-commit")
    parser.add_argument("--selection", type=Path)
    parser.add_argument("--models", type=Path)
    args = parser.parse_args()
    plan = admit_source()
    if args.action == "select":
        need(args.source_dir and args.source_freeze_commit and len(args.source_freeze_commit) == 40
             and all(c in "0123456789abcdef" for c in args.source_freeze_commit), "source directory and full freeze SHA required")
        select(args, plan)
    else:
        need(args.selection and args.models, "selection and frozen model paths required")
        generate(args, plan)
