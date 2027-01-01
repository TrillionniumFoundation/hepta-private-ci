"""Owned one-shot local launcher; no installation and no retry."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time
import traceback


def digest(data):
    return hashlib.sha256(data).hexdigest()


def publish(path, value):
    encoded = (json.dumps(value, indent=2, sort_keys=True, ensure_ascii=True) + "\n").encode("ascii")
    with path.open("xb") as stream:
        stream.write(encoded)
        stream.flush()
        os.fsync(stream.fileno())


def inspect_sources(source, expected_manifest):
    raw = (source / "MANIFEST.json").read_bytes()
    if digest(raw) != expected_manifest:
        raise ValueError("source manifest mismatch")
    manifest = json.loads(raw)
    records = []
    for item in manifest["files"]:
        relative = Path(item["path"])
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("unsafe source manifest path")
        path = source / relative
        if path.is_symlink() or not path.is_file():
            raise ValueError("regular source required")
        data = path.read_bytes()
        if len(data) != item["bytes"] or digest(data) != item["sha256"]:
            raise ValueError("source byte identity changed")
        records.append(item)
    return records


def total_regular_bytes(*roots):
    total = 0
    for root in roots:
        if root.exists():
            for path in root.iterdir():
                if path.is_symlink():
                    raise ValueError("unexpected output symlink")
                if path.is_file():
                    total += path.stat().st_size
                elif path.is_dir():
                    raise ValueError("unexpected nested output directory")
    return total


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--inputs-root", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--control", required=True)
    parser.add_argument("--manifest-sha256", required=True)
    args = parser.parse_args()
    source = Path(__file__).resolve().parent
    control, output = Path(args.control), Path(args.output)
    if (not control.is_absolute() or not output.is_absolute() or control == output
            or output.exists() or not output.parent.is_dir()):
        raise ValueError("new independent output and control directories required")
    control.mkdir(parents=False, exist_ok=False)
    started = time.monotonic_ns()
    child = None
    record = {"schema": "hepta.feature-message-fast.owned-launch.v1",
              "scientific_attempts": 0, "worker_started": False,
              "worker_reaped": False, "scientific_accepted": False,
              "automatic_retry": False, "aggregate_memory_limit_claimed": False,
              "source_manifest_sha256": args.manifest_sha256}
    try:
        before = inspect_sources(source, args.manifest_sha256)
        protocol = json.loads((source / "PROTOCOL.json").read_bytes())
        limits = protocol["resource_limits"]
        if limits != {"cpu_soft_seconds": 120, "cpu_hard_seconds": 130,
                      "wall_seconds": 150, "per_file_bytes": 4194304,
                      "aggregate_output_bytes": 33554432}:
            raise ValueError("frozen resource contract changed")
        publish(control / "SOURCE_BEFORE.json", before)
        def resource_limits():
            resource.setrlimit(resource.RLIMIT_CPU, (120, 130))
            resource.setrlimit(resource.RLIMIT_FSIZE, (4194304, 4194304))
            resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        argv = [sys.executable, "-B", str(source / "run_fast_feature_codec.py"),
                "--inputs-root", args.inputs_root, "--output", str(output),
                "--manifest-sha256", args.manifest_sha256]
        record["argv"] = argv
        record["limits"] = limits
        record["memory_limit"] = "No RLIMIT_AS: previously observed Mac API refusal; finite input/output bounds and measured RSS only."
        publish(control / "PRE_LAUNCH.json", record)
        with (control / "worker.stdout").open("xb") as stdout, (control / "worker.stderr").open("xb") as stderr:
            child = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                                     preexec_fn=resource_limits, start_new_session=True)
            record["worker_started"] = True
            record["scientific_attempts"] = 1
            record["pid"] = child.pid
            publish(control / "STARTED.json", {"pid": child.pid, "argv": argv,
                                             "source_manifest_sha256": args.manifest_sha256})
            deadline = time.monotonic() + limits["wall_seconds"]
            stop = None
            while child.poll() is None:
                elapsed_output = total_regular_bytes(output, control)
                if elapsed_output > limits["aggregate_output_bytes"] - 65536:
                    stop = "aggregate_output_limit"
                elif time.monotonic() >= deadline:
                    stop = "wall_limit"
                if stop:
                    publish(control / "STOP_REASON.json", {"reason": stop,
                                                           "observed_bytes": elapsed_output})
                    os.killpg(child.pid, signal.SIGTERM)
                    try:
                        child.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        os.killpg(child.pid, signal.SIGKILL)
                    break
                time.sleep(0.2)
            code = child.wait(timeout=10)
        record["worker_exit_code"] = code
        record["worker_reaped"] = True
        record["stop_reason"] = stop
        after = inspect_sources(source, args.manifest_sha256)
        publish(control / "SOURCE_AFTER.json", after)
        record["source_unchanged"] = before == after
        result_path = output / "RESULT.json"
        result = json.loads(result_path.read_bytes()) if result_path.is_file() else None
        record["result_sha256"] = digest(result_path.read_bytes()) if result_path.is_file() else None
        record["scientific_accepted"] = bool(
            code == 0 and stop is None and record["source_unchanged"]
            and result is not None and result.get("schema") == "hepta.exposed-feature-message-fast.result.v1"
            and result.get("source_manifest_sha256") == args.manifest_sha256
            and result.get("status") == "completed" and result.get("accepted") is True
            and result.get("runtime_adopted") is False
            and result.get("source_and_inputs_unchanged") is True)
    except Exception as error:
        record["error"] = repr(error)
        record["traceback"] = traceback.format_exc()
        if child is not None and child.poll() is None:
            os.killpg(child.pid, signal.SIGTERM)
            try:
                child.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(child.pid, signal.SIGKILL)
                child.wait(timeout=10)
            record["worker_reaped"] = True
    if child is not None and child.poll() is not None:
        record["worker_reaped"] = True
    record["wall_ns"] = time.monotonic_ns() - started
    record["aggregate_bytes_before_receipt"] = total_regular_bytes(output, control)
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    record["worker_user_seconds"] = usage.ru_utime
    record["worker_system_seconds"] = usage.ru_stime
    record["worker_maxrss_native"] = usage.ru_maxrss
    record["worker_maxrss_unit"] = "bytes" if sys.platform == "darwin" else "KiB"
    publish(control / "WRAPPER_STATUS.json", record)
    print(json.dumps(record, sort_keys=True), flush=True)
    return 0 if record["scientific_accepted"] else 1


if __name__ == "__main__":
    sys.exit(main())
