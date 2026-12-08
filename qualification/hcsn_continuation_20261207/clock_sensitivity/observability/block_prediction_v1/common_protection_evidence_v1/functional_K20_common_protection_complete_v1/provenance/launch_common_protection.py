"""One separately authorized fixed common-direction run; no automatic retry."""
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
import traceback

BASE = Path("/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2")
ROOT = BASE / "functional_K20_common_protection_v1"
PACKET = Path("/home/qian-qi/.local/state/hepta-cell-research/git-recovery-ca1a-20261208-v2/common-protection-source-packet-20261208-v1.tar.gz")
SOURCE_COMMIT = "bc019867839a0b7a8bba386a7160369a8f197312"
MANIFEST_SHA = "0ada5fd836fbcebda4899eefc5f220db6b3cdd6f2e24f8261ee9ac2565a2ff4d"
PACKET_SHA = "40939f720838fce130ebd130ae6a3a07c471ccf837042d3ca255088593fc00bd"
BOOTSTRAP = "import runpy,sys;from pathlib import Path;p=Path(sys.argv[1]);sys.path.insert(0,str(p));sys.argv=[str(p/'diagnose_common_protection.py')]+sys.argv[2:];runpy.run_path(sys.argv[0],run_name='__main__')"


def write_new(path, raw):
    with path.open("xb") as out:
        if out.write(raw) != len(raw):
            raise IOError("short_create_only_launch_write")
        out.flush()
        os.fsync(out.fileno())


def encode(value):
    return (json.dumps(value, indent=2, allow_nan=False) + "\n").encode()


def main():
    began, cpu = time.perf_counter(), time.process_time()
    owned, child = False, None
    record = {"source_commit": SOURCE_COMMIT, "source_manifest_sha256": MANIFEST_SHA,
        "source_packet_sha256": PACKET_SHA, "no_automatic_retry": True,
        "phase": "source_preparation", "child_started": False}
    try:
        if os.path.lexists(BASE / "observability_train_v1"):
            raise RuntimeError("original_UNKNOWN_output_appeared_no_merge")
        if sys.version_info[:3] != (3, 14, 4) or importlib.metadata.version("numpy") != "2.3.5":
            raise RuntimeError("original_frozen_runtime")
        if any(os.environ.get(name) != "1" for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")):
            raise RuntimeError("original_single_BLAS_runtime")
        payload = PACKET.read_bytes()
        record["source_packet_bytes_read"] = len(payload)
        if len(payload) != 408071 or hashlib.sha256(payload).hexdigest() != PACKET_SHA:
            raise ValueError("exact_reviewed_source_packet")
        files = {}
        with tarfile.open(fileobj=io.BytesIO(payload), mode="r:gz") as archive:
            for member in archive.getmembers():
                if not member.isfile() or Path(member.name).name != member.name or member.name in files:
                    raise ValueError("flat_unique_regular_source_packet")
                files[member.name] = archive.extractfile(member).read()
        manifest_raw = files["SOURCE_PINS.json"]
        manifest = json.loads(manifest_raw)
        if manifest["source_commit"] != SOURCE_COMMIT or hashlib.sha256(manifest_raw).hexdigest() != MANIFEST_SHA \
                or len(files) != 20 or set(files) != set(manifest["files"]) | {"SOURCE_PINS.json"}:
            raise ValueError("whole_frozen_source_roster")
        for name, pin in manifest["files"].items():
            if len(files[name]) != pin["bytes"] or hashlib.sha256(files[name]).hexdigest() != pin["sha256"]:
                raise ValueError("exact_source_member_" + name)
        ROOT.mkdir(exist_ok=False)
        owned = True
        source = ROOT / "source"
        source.mkdir()
        for name, raw in files.items():
            write_new(source / name, raw)
        receipt = {"commit": SOURCE_COMMIT, "source_manifest_sha256": MANIFEST_SHA,
            "source_packet_sha256": PACKET_SHA,
            "files": {name: {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()} for name, raw in files.items()},
            "python": sys.version, "numpy": importlib.metadata.version("numpy"),
            "scope": "eight original K20 endpoints; six gradients; all63 supports each; max504 small KKT solves and8 directions; zero predictive fits/finite trials/future",
            "cloud_priority_context": "same original Colab allocation_unknown/kernel0; Kaggle kernels.get403; no cloud resubmission",
            "historical_known_predictive_fits": 832, "original_UNKNOWN_cost": "UNKNOWN", "authority": "UNANCHORED", "adoption": "NO_ADOPTION"}
        write_new(ROOT / "SOURCE.json", encode(receipt))
        for directory in (source, ROOT, BASE):
            fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
        record["source_preparation_seconds"] = time.perf_counter() - began
        command = [sys.executable, "-I", "-B", "-u", "-c", BOOTSTRAP, str(source), "--output", str(ROOT / "results"),
            "--source-commit", SOURCE_COMMIT, "--source-manifest-sha256", MANIFEST_SHA]
        record.update({"phase": "child_execution", "command": command})
        numerical = time.perf_counter()
        with (ROOT / "stdout").open("xb") as out, (ROOT / "stderr").open("xb") as err:
            child = subprocess.Popen(command, stdout=out, stderr=err)
            record.update({"child_started": True, "pid": child.pid})
            code = child.wait()
            record["exit_code"] = code
            out.flush()
            err.flush()
            os.fsync(out.fileno())
            os.fsync(err.fileno())
        children = resource.getrusage(resource.RUSAGE_CHILDREN)
        record.update({"phase": "child_returned", "seconds_child_and_log_fsync": time.perf_counter() - numerical,
            "wrapper_seconds_before_receipt": time.perf_counter() - began,
            "wrapper_process_seconds_before_receipt": time.process_time() - cpu,
            "child_user_seconds": children.ru_utime, "child_system_seconds": children.ru_stime,
            "child_maxrss_kib": children.ru_maxrss,
            "original_unknown_directory_absent_after": not os.path.lexists(BASE / "observability_train_v1")})
        write_new(ROOT / "EXECUTION.json", encode(record))
        print(json.dumps(record), flush=True)
        print((ROOT / "stdout").read_text(), flush=True)
        print((ROOT / "stderr").read_text(), file=sys.stderr, flush=True)
        return code
    except BaseException as error:
        if child is not None:
            try:
                record["child_returncode_at_wrapper_failure"] = child.poll()
                if child.returncode is None:
                    child.kill()
                    record["child_killed_after_wrapper_failure"] = True
                    record["child_returncode_at_wrapper_failure"] = child.wait(timeout=5)
            except BaseException as cleanup_error:
                record["child_cleanup_error"] = str(cleanup_error)
                record["child_terminal_status"] = "UNKNOWN"
        failure = {"schema": "hepta.common-protection-launch-failure.v1", "record": record,
            "owned_output_created": owned, "error_type": type(error).__name__, "error": str(error),
            "traceback": traceback.format_exc(), "wall_seconds": time.perf_counter() - began,
            "CPU_seconds": time.process_time() - cpu, "original_UNKNOWN_cost": "UNKNOWN", "automatic_retry": False}
        print(json.dumps(failure), flush=True)
        if owned:
            try:
                write_new(ROOT / "LAUNCH-FAILURE.json", encode(failure))
            except BaseException as preservation_error:
                print(json.dumps({"original_failure": failure, "preservation_error": str(preservation_error)}), flush=True)
        raise


if __name__ == "__main__":
    raise SystemExit(main())
