"""Two-stage, candidate-only native learning experiment with retained failure."""

import argparse
import json
from pathlib import Path
import platform
import subprocess
import sys
import time

import numpy as np

from native_update import HERE, REPO, NativeHead, require, sha
from experiment import confirm, numeric, train, write_json

INPUTS = {
    "TRAINING.npz": "94e15f0f6b271a373ebf9d15bbf4182aea3e05e6b196d41194b618884537032f",
    "mem_parent.npz": "b722ed64637106ebae900ca48c3988dff8a1db8e097024c5a0eca32b8541b23f",
    "MODELS.json": "20b309ae96f6605074e4c2fb395ac086bc1ac1b8f8027a6e5bcec76e76e095ce",
}
TASK_SHA = "aca58747e56616aec4a6642fa3b435c5868efadc4af0ceac5c8e446a311d142b"


def digest(value):
    return sha(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode())


def source_record(development):
    commit = subprocess.check_output(["git", "-C", str(REPO), "rev-parse", "HEAD"], text=True).strip()
    paths = [HERE / name for name in ("native_update.py", "experiment.py", "run.py", "PROTOCOL.json", "README.md")]
    paths.append(HERE.parent / "cell-complementarity/task.py")
    files = {}
    for path in paths:
        relative, raw = str(path.relative_to(REPO)), path.read_bytes()
        if not development:
            require(subprocess.check_output(["git", "-C", str(REPO), "show", commit + ":" + relative]) == raw,
                    "formal source differs from committed input: " + relative)
        files[relative] = sha(raw)
    return {"commit": commit, "committed_inputs_required": not development, "files": files}


def unchanged(source):
    for path, checksum in source["files"].items():
        require(sha((REPO / path).read_bytes()) == checksum, "frozen source changed: " + path)


def task_source():
    task = HERE.parent / "cell-complementarity/task.py"
    require(sha(task.read_bytes()) == TASK_SHA, "original task generator differs")
    sys.path.insert(0, str(task.parent))
    from task import array_digest, episodes
    return array_digest, episodes


def training(args, protocol):
    output = args.output
    output.mkdir(parents=True, exist_ok=False)
    source = source_record(args.development)
    started, cpu = time.perf_counter(), time.process_time()
    report = {"schema": "hepta.native-head-training.v1", "status": "STARTED", "source": source,
        "development_only": args.development, "host": {"python": platform.python_version(), "numpy": np.__version__},
        "protocol_sha256": sha((HERE / "PROTOCOL.json").read_bytes()), "input_files": INPUTS,
        "claims": {"native_parameter_updates": False, "native_sigmoid": False, "full_hia_training_loop": False,
                   "candidate_only": True, "population_policy_changed": False, "global_credit": False, "RSI": False}}
    write_json(output / "TRAINING_START.json", report)
    try:
        for name, expected in INPUTS.items():
            raw = (args.input_root / name).read_bytes()
            require(sha(raw) == expected, "original fixed input changed: " + name)
            (output / ("INPUT_" + name)).write_bytes(raw)
        with np.load(args.input_root / "mem_parent.npz", allow_pickle=False) as parent:
            require(parent["weights"].shape == (4, 2) and parent["bias"].shape == (2,) and
                    not np.any(parent["weights"]) and not np.any(parent["bias"]), "parent is not the fixed zero head")
        with np.load(args.input_root / "TRAINING.npz", allow_pickle=False) as saved:
            data = {key: saved[key].copy() for key in saved.files}
        array_digest, episodes = task_source()
        expected = episodes(protocol["seed"], protocol["family"], protocol["training_phase"],
                            protocol["training_rows"], protocol["length"])
        require(array_digest(data) == array_digest(expected), "training panel differs from original phase 1")
        kernel = NativeHead(args.score_root, output / "native-cache")
        report["native_identity"] = kernel.identity
        configuration = {key: protocol[key] for key in ("epochs", "order", "feature_coordinates",
            "feature_absolute_bound", "parameter_absolute_bound", "learning_rate", "probability", "objective",
            "update", "delta_coordinate_cap", "delta_l1_cap", "parameter_projection")}
        implementations = {name: sha((HERE / name).read_bytes()) for name in ("native_update.py", "experiment.py")}
        rule = {"schema": "hepta.native-head-update-rule.v1", "implementation_digest": digest(implementations),
                "configuration_digest": digest(configuration), "native_identity": kernel.identity}
        report["learner"] = {"update_rule": digest(rule), "record": rule, "configuration": configuration,
                             "implementation_sources": implementations}
        report["numeric"] = numeric(kernel, output)
        report["training"] = train(kernel, data, protocol, output)
        report["total_native_calls"] = kernel.counts()
        for name, expected_hash in INPUTS.items():
            require(sha((args.input_root / name).read_bytes()) == expected_hash, "parent artifact changed")
        unchanged(source)
        report.update(status="PASS_NATIVE_CANDIDATE_TRAINING", parent_files_unchanged=True,
                      training_array_digest=array_digest(data))
        report["claims"]["native_parameter_updates"] = True
    except BaseException as error:
        report.update(status="FAILED", error=repr(error))
        raise
    finally:
        report.update(wall_seconds=time.perf_counter() - started, cpu_seconds=time.process_time() - cpu)
        write_json(output / "TRAINING_REPORT.json", report)
    files = {path.name: sha(path.read_bytes()) for path in output.iterdir() if path.is_file()}
    write_json(output / "FREEZE.json", {"schema": "hepta.native-head-candidate-freeze.v1",
        "source": source, "protocol_sha256": report["protocol_sha256"], "development_only": args.development,
        "files": files, "learner_update_rule": report["learner"]["update_rule"],
        "confirmation_generated": False})
    print(json.dumps({"status": report["status"], "native_calls": report["total_native_calls"],
                      "wall_seconds": report["wall_seconds"], "candidate_freeze_sha256": sha((output / "FREEZE.json").read_bytes())}))


def confirmation(args, protocol):
    output = args.output
    frozen = json.loads((output / "FREEZE.json").read_text())
    require(frozen["development_only"] == args.development and
            frozen["protocol_sha256"] == sha((HERE / "PROTOCOL.json").read_bytes()), "frozen mode or protocol differs")
    unchanged(frozen["source"])
    for name, checksum in frozen["files"].items():
        require(sha((output / name).read_bytes()) == checksum, "frozen training artifact changed: " + name)
    mode = "development" if args.development else "confirmation"
    phase, count = protocol[mode + "_phase"], protocol[mode + "_rows"]
    started, cpu = time.perf_counter(), time.process_time()
    report = {"schema": "hepta.native-head-confirmation.v1", "status": "STARTED", "development_only": args.development,
        "candidate_freeze_sha256": sha((output / "FREEZE.json").read_bytes()), "protocol_sha256": frozen["protocol_sha256"],
        "seed": protocol["seed"], "family": protocol["family"], "phase": phase, "rows": count,
        "source": frozen["source"], "learner_update_rule": frozen["learner_update_rule"]}
    write_json(output / "CONFIRMATION_START.json", report)
    try:
        array_digest, episodes = task_source()
        data = episodes(protocol["seed"], protocol["family"], phase, count, protocol["length"])
        candidates = json.loads((output / "CANDIDATES.json").read_text())
        report.update(confirm(candidates, data, protocol, output), confirmation_array_digest=array_digest(data),
                      raw_sha256=sha((output / "CONFIRMATION_RAW.npz").read_bytes()))
        unchanged(frozen["source"])
        require(all(sha((output / name).read_bytes()) == checksum for name, checksum in frozen["files"].items()),
                "confirmation mutated frozen candidate artifacts")
        report["candidate_files_unchanged"] = True
    except BaseException as error:
        report.update(status="FAILED", error=repr(error))
        raise
    finally:
        report.update(wall_seconds=time.perf_counter() - started, cpu_seconds=time.process_time() - cpu)
        write_json(output / "CONFIRMATION.json", report)
    print(json.dumps({key: report[key] for key in ("status", "phase", "rows", "arms", "criteria")}))
    require(report["status"] == "PASS_NATIVE_HEAD_LEARNING", "frozen confirmation criteria failed; no substitute condition allowed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("train", "confirm"))
    parser.add_argument("--input-root", required=True, type=Path)
    parser.add_argument("--score-root", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--development", action="store_true")
    args = parser.parse_args()
    for name in ("input_root", "score_root", "output"):
        setattr(args, name, getattr(args, name).resolve())
    protocol = json.loads((HERE / "PROTOCOL.json").read_text())
    (training if args.stage == "train" else confirmation)(args, protocol)


if __name__ == "__main__":
    main()
