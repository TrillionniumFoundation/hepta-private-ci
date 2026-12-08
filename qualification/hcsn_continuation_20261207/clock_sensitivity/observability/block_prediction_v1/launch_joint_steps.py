"""One fixed joint finite-step TRAIN grid after exact-source review; no retry."""
import hashlib
import importlib.metadata
import io
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import tarfile
import time

BASE = Path("/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2")
ROOT = BASE / "functional_K20_GN_joint_finite_steps_v1"
PACKET = Path("/home/qian-qi/.local/state/hepta-cell-research/git-recovery-ca1a-20261208-v2/gn-joint-finite-step-source-packet-20261208-v2.tar.gz")
SOURCE_COMMIT = "a447d16a797664da7d44794ac6a33d90b0a4e3a0"
MANIFEST_SHA = "edd666e8035660c388ab9a29a1aafb12869ad4a6db934aaa3236a072da720528"
PACKET_SHA = "141e2850ac506b25cff6f6e7677714b12dd5046cd8ddeeabb3a53e20c5c9cde7"
BOOTSTRAP = "import runpy,sys;from pathlib import Path;p=Path(sys.argv[1]);sys.path.insert(0,str(p));sys.argv=[str(p/'evaluate_joint_steps.py')]+sys.argv[2:];runpy.run_path(sys.argv[0],run_name='__main__')"


def write_new(path, raw):
    with path.open("xb") as out:
        if out.write(raw) != len(raw):
            raise IOError("short_create_only_launch_write")
        out.flush()
        os.fsync(out.fileno())


def main():
    began, cpu = time.perf_counter(), time.process_time()
    if os.path.lexists(BASE / "observability_train_v1"):
        raise RuntimeError("original_UNKNOWN_output_appeared_no_merge")
    if sys.version_info[:3] != (3, 14, 4) or importlib.metadata.version("numpy") != "2.3.5":
        raise RuntimeError("original_frozen_runtime")
    payload = PACKET.read_bytes()
    if len(payload) != 354417 or hashlib.sha256(payload).hexdigest() != PACKET_SHA:
        raise ValueError("exact_reviewed_source_packet")
    files = {}
    with tarfile.open(fileobj=io.BytesIO(payload), mode="r:gz") as archive:
        for member in archive.getmembers():
            if not member.isfile() or Path(member.name).name != member.name or member.name in files:
                raise ValueError("flat_unique_regular_source_packet")
            files[member.name] = archive.extractfile(member).read()
    manifest_raw = files["JOINT_STEP_SOURCE_PINS.json"]
    manifest = json.loads(manifest_raw)
    if manifest["numerical_source_commit"] != SOURCE_COMMIT or hashlib.sha256(manifest_raw).hexdigest() != MANIFEST_SHA or len(files) != 24 \
            or set(files) != set(manifest["files"]) | {"JOINT_STEP_SOURCE_PINS.json"}:
        raise ValueError("whole_frozen_source_roster")
    for name, pin in manifest["files"].items():
        if len(files[name]) != pin["bytes"] or hashlib.sha256(files[name]).hexdigest() != pin["sha256"]:
            raise ValueError("exact_source_member_" + name)
    ROOT.mkdir(exist_ok=False)
    source = ROOT / "source"
    source.mkdir()
    for name, raw in files.items():
        write_new(source / name, raw)
    receipt = {"commit": SOURCE_COMMIT, "source_manifest_sha256": MANIFEST_SHA, "source_packet_sha256": PACKET_SHA,
        "files": {name: {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()} for name, raw in files.items()},
        "python": sys.version, "numpy": importlib.metadata.version("numpy"), "approved_unique_run": True, "scope": "eight original K20 states and mapped directions; five fixed alphas each; at most40 new A fits, no new direction or future",
        "cloud_priority_context": "original Colab allocation_unknown/kernel0; Kaggle original kernels.get403; no cloud resubmission"}
    write_new(ROOT / "SOURCE.json", (json.dumps(receipt, indent=2) + "\n").encode())
    for directory in (source, ROOT, BASE):
        fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    preparation = time.perf_counter() - began
    command = [sys.executable, "-I", "-B", "-u", "-c", BOOTSTRAP, str(source), "--output", str(ROOT / "results"),
        "--source-commit", SOURCE_COMMIT, "--source-manifest-sha256", MANIFEST_SHA]
    numerical = time.perf_counter()
    with (ROOT / "stdout").open("xb") as out, (ROOT / "stderr").open("xb") as err:
        child = subprocess.Popen(command, stdout=out, stderr=err)
        code = child.wait()
        out.flush()
        err.flush()
        os.fsync(out.fileno())
        os.fsync(err.fileno())
    children = resource.getrusage(resource.RUSAGE_CHILDREN)
    record = {"command": command, "pid": child.pid, "exit_code": code,
        "seconds_child_and_log_fsync": time.perf_counter() - numerical, "source_preparation_seconds": preparation,
        "wrapper_seconds_before_receipt": time.perf_counter() - began, "wrapper_process_seconds_before_receipt": time.process_time() - cpu,
        "child_user_seconds": children.ru_utime, "child_system_seconds": children.ru_stime,
        "original_unknown_directory_absent_after": not os.path.lexists(BASE / "observability_train_v1"),
        "source_commit": SOURCE_COMMIT, "no_automatic_retry": True}
    write_new(ROOT / "EXECUTION.json", (json.dumps(record, indent=2) + "\n").encode())
    print(json.dumps(record))
    print((ROOT / "stdout").read_text())
    print((ROOT / "stderr").read_text(), file=sys.stderr)
    raise SystemExit(code)


if __name__ == "__main__":
    main()
