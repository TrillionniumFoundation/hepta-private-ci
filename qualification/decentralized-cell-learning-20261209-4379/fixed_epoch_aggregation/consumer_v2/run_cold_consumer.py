"""Run the ten frozen requests once each with a verified, copied native binary."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import platform
import resource
import shutil
import stat
import subprocess
import tarfile
import time
import traceback


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write(path, value):
    raw = value if isinstance(value, bytes) else json.dumps(value, sort_keys=True, indent=2, allow_nan=False).encode() + b"\n"
    with path.open("xb") as out:
        out.write(raw)
        out.flush()
        os.fsync(out.fileno())


def run(root, archive, binary, expected_binary_sha):
    root.mkdir(exist_ok=False)
    started = time.perf_counter()
    archive_raw = archive.read_bytes()
    if len(archive_raw) != 10056 or sha(archive_raw) != "b6b89782dad54144c88db11d40864ef017757cfe74e4f3bc0dae38c6c4950159":
        raise ValueError("frozen request archive mismatch")
    write(root / "COLD_REQUESTS.tar.xz", archive_raw)
    inputs = root / "inputs"
    inputs.mkdir()
    with tarfile.open(fileobj=io.BytesIO(archive_raw), mode="r:xz") as tf:
        members = tf.getmembers()
        if len(members) != 12 or len({m.name for m in members}) != 12:
            raise ValueError("unexpected request archive members")
        for member in members:
            name = PurePosixPath(member.name)
            if not member.isfile() or name.is_absolute() or len(name.parts) != 1 or member.size > 512000:
                raise ValueError("invalid request member")
            write(inputs / member.name, tf.extractfile(member).read())
    protocol = json.loads((inputs / "PROTOCOL.json").read_bytes())
    if len(protocol["requests"]) != 10 or protocol["planned_cold_forward_evaluations"] != 32:
        raise ValueError("unrecognized frozen protocol")
    binary_info = binary.lstat()
    if not stat.S_ISREG(binary_info.st_mode):
        raise ValueError("native binary must be a regular file")
    binary_raw = binary.read_bytes()
    if sha(binary_raw) != expected_binary_sha or len(binary_raw) != 14066360:
        raise ValueError("unexpected native binary")
    copied = root / "hcsn_rankone_shadow"
    write(copied, binary_raw)
    copied.chmod(0o555)
    write(root / "BINARY.json", {"source_path": str(binary), "frozen_copy_path": str(copied),
          "bytes": len(binary_raw), "sha256": expected_binary_sha,
          "source_archive_sha256": "fd9fa6c92f010403319b0c88b12ec45dc6afe768bd7d3edf66186f2a0786789b",
          "runtime": {"python": platform.python_version(), "system": platform.system(), "machine": platform.machine()}})
    write(root / "run_cold_consumer.py", Path(__file__).read_bytes())
    outputs = root / "outputs"
    outputs.mkdir()
    completed = []
    failure = None
    try:
        for case in protocol["requests"]:
            name = case["path"]
            if Path(name).name != name:
                raise ValueError("invalid frozen case name")
            request_raw = (inputs / name).read_bytes()
            if len(request_raw) != case["bytes"] or sha(request_raw) != case["sha256"]:
                raise ValueError("frozen case bytes differ")
            if sha(copied.read_bytes()) != expected_binary_sha:
                raise ValueError("native copy changed")
            output = outputs / name
            t0 = time.perf_counter()
            before = resource.getrusage(resource.RUSAGE_CHILDREN)
            with (outputs / (name + ".stdout")).open("xb") as stdout, (outputs / (name + ".stderr")).open("xb") as stderr:
                result = subprocess.run([str(copied), str(inputs / name), str(output)],
                                        stdout=stdout, stderr=stderr, check=False, timeout=30)
            after = resource.getrusage(resource.RUSAGE_CHILDREN)
            receipt = {"case": name, "request_sha256": case["sha256"], "exit_code": result.returncode,
                       "elapsed_seconds": time.perf_counter() - t0, "cold_process": True,
                       "child_user_seconds": after.ru_utime - before.ru_utime,
                       "child_system_seconds": after.ru_stime - before.ru_stime}
            if result.returncode == 0 and output.exists():
                body = json.loads(output.read_bytes())
                receipt.update(output_sha256=sha(output.read_bytes()), accepted=body["accepted"],
                               actual_forward_evaluations=body["forward_evaluations"])
                receipt["gate_passed"] = (body["accepted"] == case["expected_accept"]
                    and body["forward_evaluations"] == case["expected_forward_evaluations"]
                    and body["input_sha256"] == case["sha256"]
                    and (body.get("deny_all") is True if body["accepted"] else body["error"] == case["expected_error"]))
                if body["accepted"]:
                    request = json.loads(request_raw)
                    contract = json.loads(request["contract_utf8"])
                    rows = json.loads(contract["feature_source_utf8"])["rows"]
                    receipt["gate_passed"] &= [r["row_id"] for r in body["rows"]] == [r["row_id"] for r in rows]
            else:
                receipt.update(gate_passed=False, actual_forward_evaluations=None)
            write(outputs / (name + ".process.json"), receipt)
            completed.append(receipt)
            print(json.dumps(receipt, sort_keys=True), flush=True)
            if not receipt["gate_passed"]:
                raise RuntimeError("frozen cold case failed; no automatic retry")
    except BaseException as error:
        failure = {"type": type(error).__name__, "message": str(error), "traceback": traceback.format_exc()}
    result = {"schema": "hepta.hcsn-recorded-shadow-cold-suite.v2", "passed": failure is None and len(completed) == 10,
              "failure": failure, "cases": completed, "elapsed_seconds": time.perf_counter() - started,
              "actual_cold_processes": len(completed),
              "actual_forward_evaluations": sum(c["actual_forward_evaluations"] or 0 for c in completed),
              "forward_count_complete": all(c["actual_forward_evaluations"] is not None for c in completed),
              "maximum_child_rss_kib": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
              "new_flow_forward_examples": 0, "new_features": 0, "new_proposals": 0, "new_task_episodes": 0,
              "source_authentication_claimed": False, "production_adoption_claimed": False,
              "producer_equivalence_gate": "FAILED; unchanged by this consumer suite"}
    write(root / "RESULT.json", result)
    paths = [p for p in sorted(root.rglob("*")) if p.is_file() and p != copied]
    manifest = {"schema": "hepta.hcsn-cold-consumer-evidence-files.v2", "files": [
        {"path": p.relative_to(root).as_posix(), "bytes": p.stat().st_size, "sha256": sha(p.read_bytes())} for p in paths]}
    write(root / "FILES.json", manifest)
    artifact = root.parent / (root.name + ".tar.xz")
    with artifact.open("xb") as stream:
        with tarfile.open(fileobj=stream, mode="w:xz", preset=9) as tf:
            for p in paths + [root / "FILES.json"]:
                raw = p.read_bytes()
                info = tarfile.TarInfo(p.relative_to(root).as_posix())
                info.size = len(raw); info.mode = 0o444; info.mtime = 0
                tf.addfile(info, io.BytesIO(raw))
    print(json.dumps({"passed": result["passed"], "artifact": str(artifact), "artifact_bytes": artifact.stat().st_size,
                      "artifact_sha256": sha(artifact.read_bytes()), "actual_forward_evaluations": result["actual_forward_evaluations"]}, sort_keys=True), flush=True)
    if not result["passed"]:
        raise RuntimeError("cold suite failed; complete evidence retained")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--binary-sha256", required=True)
    args = parser.parse_args()
    run(args.root, args.archive, args.binary, args.binary_sha256)
