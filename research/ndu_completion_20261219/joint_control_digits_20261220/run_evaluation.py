"""Run target-blind exports and validation, then a separately authorized test phase."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time

SEEDS = (1103, 2207, 3301)
ARMS = ("controller_only", "supervised_controller", "joint", "joint_frozen_encoder")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, value):
    with path.open("x", encoding="utf-8") as handle:
        json.dump(value, handle, sort_keys=True, indent=2, allow_nan=False)
        handle.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", choices=("export-validation", "test"), required=True)
    for name in ("source-dir", "data-dir", "training-dir", "run-root"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--selection-sha")
    args = parser.parse_args()
    source, data, training, root = (
        p.resolve() for p in (args.source_dir, args.data_dir, args.training_dir, args.run_root))
    if not (training / "summary.json").exists():
        raise ValueError("a completed training run is required")
    training_summary = json.loads((training / "summary.json").read_text())
    if training_summary["status"] != "completed" or training_summary["evaluation_data_read"] is not False:
        raise ValueError("training did not complete under the fixed data boundary")
    training_manifest = json.loads((training / "manifest.json").read_text())
    for name, digest in training_manifest["source_sha256"].items():
        if sha(source / name) != digest:
            raise ValueError("training source changed: " + name)
    if sha(data / "train.npz") != training_manifest["train_npz_sha256"]:
        raise ValueError("training data changed")
    selection = root / "static_selection.json"
    if args.phase == "test":
        if not args.selection_sha or sha(selection) != args.selection_sha:
            raise ValueError("test phase requires the separately fixed selection SHA-256")
        if json.loads(selection.read_text())["test_scores_read"] is not False:
            raise ValueError("selection was not validation-only")
    root.mkdir(parents=True, exist_ok=True)
    logs = root / ("logs-" + args.phase)
    logs.mkdir(exist_ok=False)
    started = time.perf_counter()
    tracked = ("model.py", "data.py", "train.py", "test_joint.py",
               "evaluate.py", "summarize.py", "run_evaluation.py")
    sources = {name: sha(source / name) for name in tracked}
    record = {"schema": "hepta.ndu.joint-digits.evaluation-phase.v1",
              "phase": args.phase, "started_at": datetime.now(timezone.utc).isoformat(),
              "source_sha256": sources, "training_summary_sha256": sha(training / "summary.json"),
              "selection_sha256_before": args.selection_sha, "commands": [], "status": "started"}
    write_json(root / (args.phase + "-started.json"), record)

    def run(script, arguments):
        index = len(record["commands"])
        command = [sys.executable, str(source / script)] + [str(item) for item in arguments]
        before = time.perf_counter()
        with (logs / f"{index:03d}.stdout").open("xb") as out, (logs / f"{index:03d}.stderr").open("xb") as err:
            result = subprocess.run(command, stdout=out, stderr=err, check=False, cwd=source)
        entry = {"index": index, "script": script, "arguments": command[2:],
                 "exit_code": result.returncode, "wall_seconds": time.perf_counter() - before}
        record["commands"].append(entry)
        print(json.dumps(entry, sort_keys=True), flush=True)
        if result.returncode:
            raise RuntimeError(f"{script} exited {result.returncode}; inspect {logs}/{index:03d}.stderr")

    try:
        if args.phase == "export-validation":
            for split in ("validation", "test"):
                for seed in SEEDS:
                    for arm in ARMS:
                        run("evaluate.py", ["export", "--checkpoint", training / f"seed_{seed}" / f"{arm}.npz",
                            "--inputs", data / f"{split}_inputs.npz", "--train", data / "train.npz",
                            "--evaluator", root / "external_evaluator.npz", "--seed", seed,
                            "--output-dir", root / "exports" / split / str(seed) / arm])
            split = "validation"
        else:
            split = "test"
        for seed in SEEDS:
            for arm in ARMS:
                run("evaluate.py", ["score", "--export-dir", root / "exports" / split / str(seed) / arm,
                    "--targets", data / f"{split}_targets.npz",
                    "--output-dir", root / "scores" / split / str(seed) / arm])
        if args.phase == "export-validation":
            run("summarize.py", ["select", "--scores-root", root / "scores", "--output-file", selection])
        else:
            run("summarize.py", ["summarize", "--scores-root", root / "scores",
                "--selection", selection, "--selection-sha", args.selection_sha,
                "--output-dir", root / "summary"])
        if sources != {name: sha(source / name) for name in tracked}:
            raise RuntimeError("source changed during evaluation")
        record["selection_sha256_after"] = sha(selection)
        record["status"] = "completed"
    except Exception as exc:
        record["status"] = "failed"
        record["error"] = f"{type(exc).__name__}: {exc}"
        raise
    finally:
        record["wall_seconds"] = time.perf_counter() - started
        record["finished_at"] = datetime.now(timezone.utc).isoformat()
        write_json(root / (args.phase + "-finished.json"), record)


if __name__ == "__main__":
    main()
