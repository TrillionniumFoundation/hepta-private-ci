"""Run the fixed real-task comparison once, retaining every failed attempt."""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path
from .data import ROOT, PROTOCOL, digest
from .shared import source_identities, write_json


def run(data, output, device):
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    data = Path(data).resolve()
    (output / "fits").mkdir()
    (output / "logs").mkdir()
    started = time.perf_counter()
    protocol = json.loads(PROTOCOL.read_text())
    report = {"schema": "hepta.hcsn.event-encoder.suite.v1", "status": "running",
              "driver_sha256": digest(__file__), "source": source_identities(),
              "data_manifest_sha256": digest(data / "DATA.json"), "device": device,
              "python_executable": sys.executable, "stages": [],
              "order": [], "fit_timeout_seconds": 1800,
              "scope": "one synthetic GPU qualification, all 21 fixed fits, freeze, then test"}
    for index, seed in enumerate(protocol["seeds"]):
        arms = protocol["arms"][index:] + protocol["arms"][:index]
        report["order"].extend({"arm": arm, "seed": seed} for arm in arms)

    def flush():
        report["elapsed_seconds"] = time.perf_counter() - started
        write_json(output / "SUITE.json", report)

    def child(name, module, arguments, timeout):
        if source_identities() != report["source"]:
            raise RuntimeError("task source changed between stages")
        command = [sys.executable, "-m", module, *arguments]
        row = {"stage": name, "command": command, "timeout_seconds": timeout,
               "status": "running"}
        report["stages"].append(row)
        flush()
        phase = time.perf_counter()
        with (output / "logs" / (name + ".stdout")).open("wb") as stdout:
            with (output / "logs" / (name + ".stderr")).open("wb") as stderr:
                try:
                    result = subprocess.run(command, cwd=ROOT, stdout=stdout,
                                            stderr=stderr, timeout=timeout, check=False)
                    row.update(status="complete" if result.returncode == 0 else "failed",
                               returncode=result.returncode)
                except subprocess.TimeoutExpired:
                    row.update(status="timeout", returncode=None)
        row["wall_seconds"] = time.perf_counter() - phase
        flush()
        return row["status"] == "complete"

    prefix = "tools.hcsn.event_encoder_task_20261228."
    flush()
    try:
        qualified = child("qualification", prefix + "qualify",
                          ["--output", str(output / "qualification"), "--device", device], 300)
        if not qualified:
            report["status"] = "blocked_qualification"
            return report
        for item in report["order"]:
            name = f"{item['arm']}_seed{item['seed']}"
            fit = output / "fits" / name
            complete = child(name, prefix + "train", ["--arm", item["arm"],
                             "--seed", str(item["seed"]), "--data", str(data),
                             "--output", str(fit), "--device", device], 1800)
            if not complete:
                # Preserve the last worker record before marking external failure.
                path = fit / "TRAIN.json"
                if path.exists():
                    original = path.read_bytes()
                    (fit / "TRAIN_INTERRUPTED.json").write_bytes(original)
                    record = json.loads(original)
                else:
                    fit.mkdir(parents=True, exist_ok=True)
                    record = dict(item, source=report["source"], profile={}, test_opened=False)
                record["status"] = "failed"
                record["external_stage_failure"] = report["stages"][-1]
                write_json(path, record)
        selections = output / "SELECTIONS.json"
        common = ["--runs", str(output / "fits"), "--selections", str(selections),
                  "--data", str(data)]
        if not child("freeze", prefix + "evaluate", ["freeze", *common], 300):
            report["status"] = "blocked_selection_freeze"
            return report
        complete = child("test", prefix + "evaluate", ["evaluate", *common,
                         "--output", str(output / "test"), "--device", device], 600)
        report["status"] = "complete" if complete else "failed_test"
        report["source_unchanged"] = source_identities() == report["source"]
    except Exception as error:
        report["status"] = "failed_driver"
        report["exception"] = repr(error)
        raise
    finally:
        flush()
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--device", default="cuda")
    args = parser.parse_args()
    result = run(args.data, args.output, args.device)
    print(json.dumps({"status": result["status"], "elapsed_seconds": result["elapsed_seconds"]}), flush=True)
    raise SystemExit(0 if result["status"] == "complete" else 1)
