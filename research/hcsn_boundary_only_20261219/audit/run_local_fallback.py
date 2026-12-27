"""Run one unchanged published capsule after a documented non-dispatch."""

import argparse
import ast
import base64
import datetime
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import zlib


ROOT = Path(__file__).resolve().parents[3]
INTENT = "research/hcsn_boundary_only_20261219/audit/LOCAL_FALLBACK_8201_LEVEL1_INTENT.json"
LAUNCHER = "research/hcsn_boundary_only_20261219/audit/run_local_fallback.py"
GENERATOR = "research/hcsn_boundary_only_20261219/qvi_unknown_state_v1/cloud/prepare_capsules.py"
GENERATOR_SHA256 = "20bfeb8a5c767d0cbb67dc5e10c3329f69edda790df282e46b56891c03fbc9f6"


def digest(payload):
    return hashlib.sha256(payload).hexdigest()


def committed(commit, path):
    return subprocess.check_output(["git", "show", commit + ":" + path], cwd=ROOT)


def save(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")


def group_exists(process):
    try:
        os.killpg(process.pid, 0)
    except ProcessLookupError:
        return False
    return True


def stop_group(process):
    signals = []
    for action in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(process.pid, action)
            signals.append(action.name)
        except ProcessLookupError:
            break
        if process.poll() is None:
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                pass
    return {"signals": signals, "parent_process_stopped": process.poll() is not None,
            "process_group_present_after_cleanup": group_exists(process)}


def prepare(intent_commit):
    if committed(intent_commit, LAUNCHER) != Path(__file__).read_bytes():
        raise ValueError("Launcher differs from the published intent commit")
    intent_bytes = committed(intent_commit, INTENT)
    if intent_bytes != (ROOT / INTENT).read_bytes():
        raise ValueError("Published intent differs from local bytes")
    intent = json.loads(intent_bytes)
    rejection_bytes = committed(intent_commit, intent["original_rejection_path"])
    rejection = json.loads(rejection_bytes)
    if (len(rejection_bytes) != intent["original_rejection_bytes"] or
            digest(rejection_bytes) != intent["original_rejection_sha256"] or
            rejection["request_id"] != intent["original_request_id"] or
            rejection["state"] != "REJECTED" or
            rejection["outcome"]["provider_terminal_state"] != "not_dispatched" or
            rejection["outcome"]["error_code"] != "COLAB_RUNTIME_NOT_TASK_OWNED" or
            rejection["receipts"]["allocate"]["kernel_submit_attempts"] != 0 or
            rejection["receipts"]["allocate"]["runtime_submit_attempts"] != 0):
        raise ValueError("Original execution is not a verified non-dispatch")
    manifest = json.loads(committed(intent["capsule_manifest_commit"], intent["capsule_manifest_path"]))
    entries = [entry for entry in manifest["cases"] if (entry["seed"], entry["level"]) == (intent["seed"], intent["level"])]
    capsule = (ROOT / intent["capsule_path"]).read_bytes()
    if (len(entries) != 1 or entries[0]["sha256"] != intent["capsule_sha256"] or
            entries[0]["bytes"] != intent["capsule_bytes"] or
            len(capsule) != intent["capsule_bytes"] or digest(capsule) != intent["capsule_sha256"]):
        raise ValueError("Original published case or capsule differs")
    constants = {}
    for node in ast.parse(capsule).body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            if node.targets[0].id in ("PAYLOAD_BASE64", "WORKER_SOURCE"):
                constants[node.targets[0].id] = ast.literal_eval(node.value)
    raw = zlib.decompress(base64.b64decode(constants["PAYLOAD_BASE64"], validate=True))
    if digest(raw) != intent["payload_sha256"] or digest(constants["WORKER_SOURCE"].encode()) != manifest["worker_source_sha256"]:
        raise ValueError("Frozen payload or worker differs")
    generator_path = ROOT / GENERATOR
    if digest(generator_path.read_bytes()) != GENERATOR_SHA256:
        raise ValueError("Frozen source verifier differs")
    specification = importlib.util.spec_from_file_location("_local_fallback_source_verifier", generator_path)
    generator = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(generator)
    payload = json.loads(raw)
    generator.verify_payload(payload)
    if payload["source_commit"] != intent["science_commit"] or payload["case"] != {
            "seed": intent["seed"], "level": intent["level"], "noise_std": intent["noise_std"]}:
        raise ValueError("Scientific case changed")
    subprocess.run(["git", "merge-base", "--is-ancestor", intent_commit, "HEAD"], cwd=ROOT, check=True)
    return intent, capsule, rejection


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--intent-commit", required=True)
    parser.add_argument("--output-directory", type=Path, required=True)
    arguments = parser.parse_args()
    intent, capsule, rejection = prepare(arguments.intent_commit)
    output = arguments.output_directory.resolve()
    if output != (ROOT / intent["output_directory"]).resolve():
        raise ValueError("Fallback output must match the single declared operation directory")
    output.mkdir(parents=True, exist_ok=False)
    capsule_path = output / "frozen_capsule.py"
    with capsule_path.open("xb") as stream:
        stream.write(capsule)
    receipt = {"schema": "hcsn.local-fallback-execution.v1", "intent_commit": arguments.intent_commit,
        "intent": intent, "original_rejection": rejection, "provider": "local_cpu",
        "actual_route": intent["actual_fallback_route"], "automatic_retries": 0,
        "python": sys.executable, "python_version": sys.version,
        "launcher_sha256": digest(Path(__file__).read_bytes()), "capsule_sha256": digest(capsule),
        "started_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "scientific_gate_used_to_select_fallback": False}
    save(output / "LAUNCH_INTENT.json", receipt)
    environment = os.environ.copy()
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
        environment[name] = "1"
    started, process = time.perf_counter(), None
    try:
        with (output / "launcher_stdout.log").open("xb") as stdout, (output / "launcher_stderr.log").open("xb") as stderr:
            process = subprocess.Popen([sys.executable, "-I", "-B", str(capsule_path)], cwd=output,
                env=environment, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr, start_new_session=True)
            receipt["pid"] = process.pid
            receipt["exit_code"] = process.wait(timeout=intent["outer_timeout_seconds"])
    except BaseException as error:
        receipt["error"] = type(error).__name__ + ": " + str(error)
    finally:
        cleanup = ({"signals": [], "parent_process_stopped": True,
                    "process_group_present_after_cleanup": False} if process is None else stop_group(process))
        receipt["process_cleanup"] = cleanup
        receipt["process_stopped"] = cleanup["parent_process_stopped"] and not cleanup["process_group_present_after_cleanup"]
        receipt["exit_code"] = None if process is None else process.returncode
        receipt["external_wall_seconds_before_final_receipt"] = time.perf_counter() - started
        receipt["finished_at_utc"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
        receipt["files"] = [{"path": path.name, "bytes": path.stat().st_size, "sha256": digest(path.read_bytes())}
            for path in sorted(output.iterdir()) if path.is_file()]
        receipt["cost_scope"] = "Local capsule process through termination and log close; final receipt write excluded. No Colab execution is claimed."
        save(output / "EXECUTION_RECEIPT.json", receipt)
    print(json.dumps({"output_directory": str(output), "exit_code": receipt["exit_code"],
        "process_stopped": receipt["process_stopped"], "provider": "local_cpu"}), flush=True)
    return 0 if receipt["exit_code"] == 0 and receipt["process_stopped"] and "error" not in receipt else 2


if __name__ == "__main__":
    raise SystemExit(main())
