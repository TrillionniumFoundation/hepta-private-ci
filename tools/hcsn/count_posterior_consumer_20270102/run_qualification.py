"""Run one frozen qualification attempt and retain its original outcome."""

import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time


ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent


def record(path):
    raw = path.read_bytes()
    return {"path": str(path.relative_to(ROOT)), "bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}


def save(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True)
        stream.write("\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()
    destination = args.output_dir.resolve()
    destination.mkdir(parents=True, exist_ok=False)
    protocol = json.loads((HERE / "PROTOCOL.json").read_bytes())
    tracked = [ROOT / entry["path"] for entry in protocol["frozen_sources"]]
    before = [record(path) for path in tracked]
    save(destination / "SOURCE_BEFORE.json", before)
    protocol_record = record(HERE / "PROTOCOL.json")
    runner_before = record(Path(__file__).resolve())
    if before != protocol["frozen_sources"]:
        save(destination / "REFUSAL.json", {"reason": "source identity differs before launch"})
        return 2

    def limits():
        for key, name in (("cpu_seconds", resource.RLIMIT_CPU),
                          ("address_space_bytes", resource.RLIMIT_AS),
                          ("output_file_bytes", resource.RLIMIT_FSIZE)):
            maximum = protocol["limits"][key]
            resource.setrlimit(name, (maximum, maximum))

    command = [sys.executable, "-m", "tools.hcsn.count_posterior_consumer_20270102.qualify",
               "--output", str(destination / "RESULT.json")]
    start = time.monotonic()
    started = datetime.datetime.now(datetime.timezone.utc).isoformat()
    timed_out = False
    environment = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONHASHSEED="0")
    with (destination / "STDOUT.log").open("xb") as stdout:
        with (destination / "STDERR.log").open("xb") as stderr:
            try:
                process = subprocess.run(command, cwd=ROOT, env=environment, stdout=stdout,
                                         stderr=stderr, preexec_fn=limits,
                                         timeout=protocol["limits"]["wall_seconds"], check=False)
                returncode = process.returncode
            except subprocess.TimeoutExpired:
                timed_out = True
                returncode = None
    after = [record(path) for path in tracked]
    save(destination / "SOURCE_AFTER.json", after)
    unchanged = before == after and runner_before == record(Path(__file__).resolve())
    unchanged = unchanged and protocol_record == record(HERE / "PROTOCOL.json")
    result_path = destination / "RESULT.json"
    completed_result = result_path.exists() and json.loads(result_path.read_bytes()).get("status") == "passed"
    passed = returncode == 0 and not timed_out and unchanged and completed_result
    outputs = [record(path) for path in sorted(destination.iterdir()) if path.is_file()]
    receipt = {"schema": "hepta.count-posterior-consumer.run-receipt.v1",
               "status": "passed" if passed else "failed", "command": command,
               "started_utc": started, "elapsed_seconds": time.monotonic() - start,
               "python": sys.version, "original_returncode": returncode,
               "timed_out": timed_out, "source_unchanged": unchanged,
               "attempts": 1, "automatic_retries": 0, "protocol": protocol_record,
               "runner": runner_before, "outputs": outputs, "limits": protocol["limits"]}
    save(destination / "RUN_RECEIPT.json", receipt)
    print(json.dumps({"status": receipt["status"], "original_returncode": returncode,
                      "elapsed_seconds": receipt["elapsed_seconds"], "source_unchanged": unchanged}))
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
