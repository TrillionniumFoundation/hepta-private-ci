"""One admitted local Linux owner for indexed12 controls OR model composition.

No download, package installation, H call, HIA build, authority/adoption or retry.
The unchanged owned_children helper accounts this owner and its actual subtree.
"""
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import signal
import stat
import subprocess
import sys
import time

import owned_children

TOTAL_OUTPUT_CAP = 160 << 20
LOG_CAP = 4 << 20
METADATA_CAP = 1 << 20
RETAINED_PAYLOAD_CAP = TOTAL_OUTPUT_CAP - 2 * METADATA_CAP


def need(ok, code):
    if not ok:
        raise RuntimeError(code)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode() + b"\n"


def identity(path, expected=None):
    path = Path(path)
    need(path.is_absolute() and path.resolve(strict=True) == path and not path.is_symlink(),
         "CANONICAL_REGULAR_FILE")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    h, count = hashlib.sha256(), 0
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode), "REGULAR_FILE")
        if expected is not None:
            need(before.st_size == expected["bytes"], "FILE_SIZE")
        need(before.st_size <= TOTAL_OUTPUT_CAP, "HASH_INPUT_CAP")
        while True:
            chunk = stream.read(min(1 << 20, before.st_size + 1 - count))
            if not chunk:
                break
            h.update(chunk); count += len(chunk)
            need(count <= before.st_size, "FILE_GREW_DURING_HASH")
        after = os.fstat(stream.fileno())
        need((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) ==
             (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
             "FILE_CHANGED_DURING_HASH")
    result = {"bytes": count, "sha256": h.hexdigest()}
    if expected is not None:
        need(result == expected, "FILE_IDENTITY")
    return result


def read_json(path, pin=None, cap=METADATA_CAP):
    if pin is not None:
        identity(path, pin)
    path = Path(path)
    need(path.stat().st_size <= cap and not path.is_symlink(), "JSON_CAP")
    raw = path.read_bytes()
    need(len(raw) <= cap, "JSON_GREW")
    return json.loads(raw)


def write_bytes(path, raw):
    need(len(raw) <= METADATA_CAP, "OWNER_METADATA_CAP")
    with Path(path).open("xb") as stream:
        need(stream.write(raw) == len(raw), "OWNER_SHORT_WRITE")
        stream.flush(); os.fsync(stream.fileno())


def source_check(root, freeze):
    result = {}
    need(type(freeze["files"]) is dict and 1 <= len(freeze["files"]) <= 450, "SOURCE_COUNT")
    for name, pin in sorted(freeze["files"].items()):
        relative = Path(name)
        need(not relative.is_absolute() and ".." not in relative.parts and
             pin["bytes"] <= 1 << 20, "SOURCE_PATH_OR_CAP")
        result[name] = identity(root / relative, {k: pin[k] for k in ("bytes", "sha256")})
    return result


def output_inventory(root, hash_bytes):
    records, total = [], 0
    def walk_error(error):
        raise error
    for current, directories, files in os.walk(root, followlinks=False, onerror=walk_error):
        for name in directories:
            need(not (Path(current) / name).is_symlink(), "OUTPUT_DIRECTORY_SYMLINK")
        for name in sorted(files):
            path = Path(current) / name
            try:
                info = path.lstat()
            except FileNotFoundError:
                if not hash_bytes:
                    continue  # A live artifact temporary was atomically retired.
                raise
            need(stat.S_ISREG(info.st_mode) and not path.is_symlink(), "OUTPUT_NONREGULAR")
            total += info.st_size
            need(len(records) < 8192, "OUTPUT_COUNT_CAP")
            row = {"path": path.relative_to(root).as_posix(), "bytes": info.st_size}
            if hash_bytes:
                row.update(identity(path))
            records.append(row)
    return {"files": records, "bytes": total, "sha256_observed": hash_bytes}


def main(admission_path):
    start, cpu_start = time.monotonic(), time.process_time()
    admission = read_json(Path(admission_path).resolve())
    need(admission["schema"] == "pft.indexed12-owner-admission.v1" and
         admission["authorized"] is True and admission["mode"] in ("interfaces8", "model152"),
         "EXPLICIT_ROOT_ADMISSION_REQUIRED")
    mode = admission["mode"]
    root, output = Path(admission["source_root"]), Path(admission["output_root"])
    need(root.is_absolute() and root.resolve(strict=True) == root and
         output.is_absolute() and output.parent.resolve(strict=True) == output.parent and
         not output.exists() and not output.is_symlink(), "CREATE_ONLY_OUTPUT")
    need(output != root and root not in output.parents and output not in root.parents,
         "SEPARATE_OUTPUT_TREE")
    os.umask(0o077)
    output.mkdir(mode=0o700)
    signal.alarm(550)  # Hard owner deadline; child has parent-death SIGKILL.
    report = {"schema": "pft.indexed12-owner-result.v1", "status": "entered", "mode": mode,
              "errors": [], "start_attempted": False, "handle_returned": False,
              "primary_terminal_received": False, "terminal_unknown": False,
              "scientific_success": False, "inventory_complete": False,
              "old_scientific_or_H_unknown_replayed": False, "automatic_retry": False,
              "provider_is_production_adopted": False, "native_separate_wait4_cpu": None,
              "native_original_stdout_stderr": None}
    child, streams = None, []
    try:
        need(sys.platform == "linux" and platform.machine() == "x86_64", "LINUX_X86_64")
        need(not os.environ.get("LD_PRELOAD") and not os.environ.get("LD_LIBRARY_PATH") and
             not [k for k in os.environ if k.startswith("HEPTA_HIA_")], "UNADMITTED_LOADER_SELECTOR")
        before_affinity = sorted(os.sched_getaffinity(0))
        need(bool(before_affinity), "CPU_AFFINITY")
        os.sched_setaffinity(0, {before_affinity[0]})
        if os.getpriority(os.PRIO_PROCESS, 0) < 15:
            os.setpriority(os.PRIO_PROCESS, 0, 15)
        resource.setrlimit(resource.RLIMIT_CPU, (60, 360 if mode == "model152" else 65))
        resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 8 << 30 if mode == "model152" else 512 << 20))
        resource.setrlimit(resource.RLIMIT_FSIZE, (TOTAL_OUTPUT_CAP, TOTAL_OUTPUT_CAP))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        report["owner_limits"] = {"cpu_soft": 60, "cpu_hard": 360 if mode == "model152" else 65,
                                  "AS_soft": 512 << 20, "AS_hard": 8 << 30 if mode == "model152" else 512 << 20,
                                  "CPU_affinity": sorted(os.sched_getaffinity(0)),
                                  "nice": os.getpriority(os.PRIO_PROCESS, 0)}
        report["ownership"] = owned_children.enable()
        freeze = read_json(root / "SOURCE_FREEZE_V1.json", admission["source_freeze"])
        report["source_before"] = source_check(root, freeze)
        python = Path(admission["python"]["path"])
        report["python_before"] = identity(python, {k: admission["python"][k] for k in ("bytes", "sha256")})
        profile = read_json(root / "prepared/workers/weight/weight_runtime/PYTHIA_INDEXED12_PROFILE_V1.json")
        if mode == "model152":
            need(platform.python_version() == "3.13.18" and str(Path(sys.executable).resolve()) == str(python),
                 "USE_EXACT_ADMITTED_PYTHON_FOR_OWNER")
            need(set(admission["assets"]) == set(profile["assets"]), "ASSET_ROSTER")
            report["assets_before"] = {name: identity(Path(path), profile["assets"][name])
                                       for name, path in sorted(admission["assets"].items())}
            report["fixture"] = identity(root / "FIXTURES_V1.json", admission["fixture_pin"])
        else:
            need(str(Path(sys.executable).resolve()) == str(python), "OWNER_CHILD_PYTHON_IDENTITY")
        report["admission"] = {k: admission[k] for k in ("schema", "mode", "run_id", "source_freeze")}
        source = "qualify_indexed12.py" if mode == "model152" else "check_interfaces.py"
        cpu_soft, cpu_hard, address, wall = (350, 360, 8 << 30, 480) if mode == "model152" else (10, 15, 256 << 20, 20)
        boot = ("import ctypes,os,resource,runpy,signal,sys; "
                f"libc=ctypes.CDLL(None,use_errno=True); expected_parent={os.getpid()}; "
                "ok=libc.prctl(1,signal.SIGKILL,0,0,0)==0 and os.getppid()==expected_parent; "
                "ok or os._exit(125); "
                f"resource.setrlimit(resource.RLIMIT_CPU,({cpu_soft},{cpu_hard})); "
                f"resource.setrlimit(resource.RLIMIT_AS,({address},{address})); "
                "resource.setrlimit(resource.RLIMIT_CORE,(0,0)); "
                "resource.setrlimit(resource.RLIMIT_FSIZE,(16777216,16777216)); "
                "sys.argv=[sys.argv[1],sys.argv[2]]; "
                "runpy.run_path(sys.argv[0],run_name='__main__')")
        child_admission = {**admission, "output_root": str(output)}
        write_bytes(output / "CHILD_ADMISSION.json", canonical(child_admission))
        env = dict(os.environ)
        env.update(OMP_NUM_THREADS="1", MKL_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1",
                   HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", TOKENIZERS_PARALLELISM="false")
        report["controlled_environment"] = {k: env[k] for k in (
            "OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS",
            "HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE", "TOKENIZERS_PARALLELISM")}
        report["child_limits"] = {"cpu_soft": cpu_soft, "cpu_hard": cpu_hard,
                                  "address_space": address, "wall_seconds": wall,
                                  "native_child_max_calls": 88 if mode == "model152" else 0,
                                  "each_native_CPU_hard": 1 if mode == "model152" else None,
                                  "each_native_AS": 256 << 20 if mode == "model152" else None}
        write_bytes(output / "INTENT.json", canonical(report))
        stdout = (output / "worker.stdout").open("xb")
        stderr = (output / "worker.stderr").open("xb")
        streams = [stdout, stderr]
        child_started = time.monotonic()
        report["start_attempted"] = True
        child = subprocess.Popen([str(python), "-I", "-B", "-c", boot,
                 str(root / "validation" / source), str(output / "CHILD_ADMISSION.json")],
                 stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                 cwd=output, env=env, start_new_session=True)
        report.update(handle_returned=True, pid=child.pid)
        deadline = min(child_started + wall, start + 540)
        while not report.get("primary_terminal_received"):
            owned_children.reap_ready(report, "normal_observation")
            now = time.monotonic()
            if report.get("primary_terminal_received"):
                need(now <= deadline, "LATE_TERMINAL_OBSERVATION")
                break
            need(now < deadline, "WORKER_WALL_LIMIT")
            need(all((output / name).stat().st_size <= LOG_CAP
                     for name in ("worker.stdout", "worker.stderr")), "LOG_CAP")
            need(output_inventory(output, False)["bytes"] <= RETAINED_PAYLOAD_CAP, "TOTAL_OUTPUT_CAP")
            time.sleep(0.05)
        report["child_wall_before_cleanup"] = time.monotonic() - child_started
    except BaseException as error:
        report["errors"].append({"type": type(error).__name__, "message": str(error)[:512]})
    finally:
        if report.get("ownership"):
            try:
                owned_children.cleanup(report, child, seconds=5.0)
            except BaseException as error:
                report["terminal_unknown"] = True
                report["errors"].append({"stage": "cleanup", "type": type(error).__name__})
        elif report["start_attempted"]:
            report["terminal_unknown"] = True
        for stream in streams:
            try:
                stream.flush(); os.fsync(stream.fileno()); stream.close()
            except BaseException as error:
                report["errors"].append({"stage": "log_close", "type": type(error).__name__})
        if report.get("primary_terminal_received") and not report.get("terminal_unknown"):
            try:
                report["source_after"] = source_check(root, freeze)
                need(report["source_after"] == report["source_before"], "SOURCE_AFTER")
                report["python_after"] = identity(python, report["python_before"])
                if mode == "model152":
                    report["assets_after"] = {name: identity(Path(path), profile["assets"][name])
                                               for name, path in sorted(admission["assets"].items())}
                    need(report["assets_after"] == report["assets_before"], "ASSET_AFTER")
                inv = output_inventory(output, True)
                need(inv["bytes"] <= RETAINED_PAYLOAD_CAP, "TOTAL_OUTPUT_CAP")
                need(all((output / n).stat().st_size <= LOG_CAP for n in
                         ("worker.stdout", "worker.stderr")), "LOG_CAP")
                report["inventory_complete"] = True
                inv["scope"] = "All regular output files after terminal/log close, before this manifest and OWNER_RESULT"
                raw_manifest = canonical(inv)
                write_bytes(output / "OUTPUT_MANIFEST.json", raw_manifest)
                report["manifest"] = {"bytes": len(raw_manifest), "sha256": hashlib.sha256(raw_manifest).hexdigest()}
                name = "COMBINATION_RESULT.json" if mode == "model152" else "INTERFACE_RESULT.json"
                observed = read_json(output / name)
                report["child_result"] = identity(output / name)
                report["child_status"] = observed.get("status")
                report["scientific_success"] = (mode == "model152" and
                                                observed.get("scientific_gates_passed") is True)
                if mode == "interfaces8":
                    need(observed.get("status") == "passed" and observed.get("groups") == 8 and
                         observed.get("API_entries") == 9 and len(observed.get("records", [])) == 9 and
                         all(r.get("pass") is True for r in observed["records"]), "INTERFACE_RESULT")
                else:
                    need(observed.get("status") in ("completed_passed", "completed_negative"),
                         "COMBINATION_INCOMPLETE")
                need(report.get("whole_owned_cpu_seconds") is not None and
                     report["whole_owned_cpu_seconds"] <= (450 if mode == "model152" else 15),
                     "WHOLE_OWNED_CPU_GATE")
                need(report["primary_exit_code"] == 0 and report.get("complete_owned_cost_available") and
                     not report.get("cleanup_errors") and not report["errors"], "TECHNICAL_TERMINAL")
                report["status"] = "completed_scientific_pass" if report["scientific_success"] else (
                    "completed_interfaces" if mode == "interfaces8" else "completed_scientific_negative")
            except BaseException as error:
                report["errors"].append({"stage": "post_terminal", "type": type(error).__name__,
                                         "message": str(error)[:512]})
        if not report["status"].startswith("completed_"):
            report["status"] = "UNKNOWN" if report.get("terminal_unknown") else "failed_retained_prefix"
        report["owner_cpu_before_final_serialization"] = time.process_time() - cpu_start
        report["owner_wall_before_final_serialization"] = time.monotonic() - start
        report["receipt_cutoff"] = "Before final receipt encoding/write/stdout; file and stdout use one frozen byte string"
        # This is a whole-owner observation, not an invented native per-call CPU.
        raw = canonical(report)
        need(len(raw) <= METADATA_CAP, "FINAL_RECEIPT_CAP")
        try:
            write_bytes(output / "OWNER_RESULT.json", raw)
        except BaseException as error:
            report["status"] = "failed_final_receipt_write"
            report["errors"].append({"stage": "receipt_write", "type": type(error).__name__})
            raw = canonical(report)
            need(len(raw) <= METADATA_CAP, "FINAL_FAILURE_RECEIPT_CAP")
        sys.stdout.buffer.write(raw); sys.stdout.buffer.flush()
    signal.alarm(0)
    return 0 if report["status"].startswith("completed_") else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1]))
