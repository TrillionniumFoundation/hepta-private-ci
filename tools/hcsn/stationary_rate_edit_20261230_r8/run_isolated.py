"""Inspect by default; one gated Linux worker with fixed limits and no retry."""
import argparse
import ctypes
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import runpy
import shutil
import signal
import subprocess
import sys
import time
import traceback
import zipfile

REQUEST_ID = "hcsn-stationary-rate-r8-20261230-v1"
SCIENCE_COMMIT = "9927af0c2d28224a120741e2a7822b918aac02b0"
QUALIFIER = "tools/hcsn/stationary_rate_edit_20261230_r8/qualify.py"
FIELD_SHA = "46ec4550742de460dd28689e6c20b4f00cb79047e107956005bd9dfc71d195f6"
FIELD_BYTES = 6858811
MIB = 1024**2
PARENT_BYTES, WORKER_BYTES = 256*MIB, 768*MIB
READY_SECONDS, OUTER_SECONDS = 30, 240
WORKER_CPU = (185, 190)
PARENT_EXTRA_CPU = (60, 65)
FILE_BYTES, ARTIFACT_BYTES = 64*MIB, 32*MIB


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def sha(path):
    state = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(65536), b""):
            state.update(block)
    return state.hexdigest()


def save(path, value):
    path = Path(path)
    temporary = path.with_name(path.name+".tmp")
    with temporary.open("w", encoding="utf-8") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2, allow_nan=False)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temporary, path)


def identity(pid):
    tail = Path("/proc/"+str(pid)+"/stat").read_text().rsplit(")", 1)[1].split()
    return dict(pid=pid, pgid=os.getpgid(pid), start_ticks=int(tail[19]))


def memory():
    result = {}
    for line in Path("/proc/self/status").read_text().splitlines():
        if line.startswith(("VmSize:", "VmRSS:", "VmPeak:")):
            key, value = line.split(":", 1)
            result[key+"_bytes"] = int(value.split()[0])*1024
    usage = resource.getrusage(resource.RUSAGE_SELF)
    result.update(maximum_rss_bytes=usage.ru_maxrss*1024,
                  user_cpu_seconds=usage.ru_utime, system_cpu_seconds=usage.ru_stime)
    return result


def pin_threads(cpu):
    for _ in range(3):
        for item in Path("/proc/self/task").iterdir():
            try:
                os.sched_setaffinity(int(item.name), {cpu})
            except ProcessLookupError:
                pass
        masks = {}
        for item in Path("/proc/self/task").iterdir():
            try:
                masks[item.name] = sorted(os.sched_getaffinity(int(item.name)))
            except ProcessLookupError:
                pass
        if masks and all(mask == [cpu] for mask in masks.values()):
            return masks
    raise RuntimeError("All owned threads must share one declared CPU")


def environment():
    require(sys.platform == "linux" and hasattr(os, "sched_setaffinity"),
            "Registered Linux resource APIs required")
    require(sys.implementation.name == "cpython" and sys.version_info[:2] in
            ((3, 12), (3, 13), (3, 14)) and not sys.flags.optimize, "Registered CPython required")
    require(sys.float_info.radix == 2 and sys.float_info.mant_dig == 53
            and sys.float_info.max_exp == 1024, "IEEE binary64 required")
    libc = ctypes.CDLL(None, use_errno=True)
    libc.fegetround.argtypes, libc.fegetround.restype = (), ctypes.c_int
    require(libc.fegetround() == 0, "Round-to-nearest required")
    return libc


def verify_sources(args):
    root, path = Path(args.root).resolve(), Path(args.manifest).resolve()
    require(path.is_file() and not path.is_symlink() and path.is_relative_to(root),
            "Manifest must be owned by the frozen source root")
    require(sha(path) == args.manifest_sha256, "Frozen manifest digest differs")
    manifest = json.loads(path.read_text())
    require(manifest["request_id"] == REQUEST_ID and manifest["science_commit"] == SCIENCE_COMMIT
            and manifest["field"]["sha256"] == FIELD_SHA
            and manifest["field"]["bytes"] == FIELD_BYTES, "Manifest identity mismatch")
    verified = {}
    for item in manifest["files"]:
        relative = Path(item["path"])
        require(not relative.is_absolute() and ".." not in relative.parts
                and item["path"] not in verified, "Unsafe or duplicate source path")
        file = root/relative
        require(file.is_file() and not file.is_symlink() and file.resolve().is_relative_to(root),
                "Source missing or redirected")
        require(file.stat().st_size == item["bytes"] and sha(file) == item["sha256"],
                "Frozen source differs: "+item["path"])
        verified[item["path"]] = item["sha256"]
    for name in ("rate_core.py", "qualify.py", "run_isolated.py"):
        require("tools/hcsn/stationary_rate_edit_20261230_r8/"+name in verified,
                "Required executable missing from manifest")
    field = Path(args.field).resolve()
    require(field.is_file() and field.stat().st_size == FIELD_BYTES and sha(field) == FIELD_SHA,
            "Cached exact FIELD identity differs")
    return manifest, verified


def inspect(args):
    environment()
    manifest, verified = verify_sources(args)
    state = memory()
    require(state["VmSize_bytes"] <= PARENT_BYTES,
            "Parent exceeds fixed 256 MiB; refuse before science, no dynamic expansion")
    hard = resource.getrlimit(resource.RLIMIT_AS)[1]
    require(hard == resource.RLIM_INFINITY or hard >= WORKER_BYTES,
            "Inherited hard address-space limit cannot support the worker")
    return dict(request_id=REQUEST_ID, science_commit=SCIENCE_COMMIT,
        source_count=len(verified), source_sha256=verified, field_sha256=FIELD_SHA,
        current_memory=state, parent_limit_bytes=PARENT_BYTES, worker_limit_bytes=WORKER_BYTES,
        total_scientific_process_address_limit_bytes=PARENT_BYTES+WORKER_BYTES,
        available_cpus=sorted(os.sched_getaffinity(0)), scientific_calls=0,
        resources_mutated=False, python=sys.version)


def worker(args):
    libc = environment()
    resource.setrlimit(resource.RLIMIT_AS, (WORKER_BYTES, WORKER_BYTES))
    resource.setrlimit(resource.RLIMIT_CPU, WORKER_CPU)
    resource.setrlimit(resource.RLIMIT_FSIZE, (FILE_BYTES, FILE_BYTES))
    masks = pin_threads(args.cpu)
    libc.prctl.argtypes = (ctypes.c_int, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong)
    libc.prctl.restype = ctypes.c_int
    if libc.prctl(1, signal.SIGTERM, 0, 0, 0) != 0:
        raise OSError(ctypes.get_errno(), "PR_SET_PDEATHSIG")
    require(os.getppid() == args.parent_pid, "Owning parent disappeared")
    work = Path(args.work).resolve()
    owner = json.loads((work/"OWNED_REQUEST.json").read_text())
    require(owner["request_id"] == REQUEST_ID
            and owner["parent"] == identity(args.parent_pid), "Owner identity changed")
    _, verified = verify_sources(args)
    own = identity(os.getpid())
    state = dict(request_id=REQUEST_ID, identity=own, parent_pid=os.getppid(),
        thread_affinities=masks, rlimit_as=list(resource.getrlimit(resource.RLIMIT_AS)),
        rlimit_cpu=list(resource.getrlimit(resource.RLIMIT_CPU)),
        rlimit_fsize=list(resource.getrlimit(resource.RLIMIT_FSIZE)), memory=memory(),
        manifest_sha256=args.manifest_sha256, verified_source_count=len(verified),
        rounding_mode=libc.fegetround(), parent_death_signal="SIGTERM",
        scientific_module_imported=False)
    require(own["pgid"] == own["pid"] and state["rlimit_as"] == [WORKER_BYTES]*2
            and state["memory"]["VmSize_bytes"] <= WORKER_BYTES, "Worker resource admission failed")
    save(work/"WORKER_READY.json", state)
    gate = os.read(args.gate_fd, 1)
    os.close(args.gate_fd)
    require(gate == b"G" and os.getppid() == args.parent_pid, "Owning-parent gate absent")
    handshake = json.loads((work/"RESOURCE_HANDSHAKE.json").read_text())
    require(handshake["request_id"] == REQUEST_ID and handshake["worker"]["identity"] == own
            and handshake["manifest_sha256"] == args.manifest_sha256
            and handshake["parent"]["rlimit_as"] == [PARENT_BYTES]*2
            and all(mask == [args.cpu] for mask in handshake["parent"]["thread_affinities"].values()),
            "Resource handshake differs")
    verify_sources(args)
    os.chdir(args.root)
    qualifier_path = str(Path(args.root).resolve()/QUALIFIER)
    sys.argv = [qualifier_path, "--root", args.root, "--field", args.field,
        "--manifest", args.manifest, "--manifest-sha256", args.manifest_sha256,
        "--handshake", str(work/"RESOURCE_HANDSHAKE.json"), "--output", str(work/"science"),
        "--execution-id", REQUEST_ID, "--source-commit", SCIENCE_COMMIT]
    save(work/"SCIENCE_STARTED.json", dict(request_id=REQUEST_ID, identity=own,
        source_commit=SCIENCE_COMMIT, resource_gate_verified=True, monotonic_start=time.monotonic()))
    code, failures = 1, []
    try:
        runpy.run_path(qualifier_path, run_name="__main__")
        code = 0
    except SystemExit as error:
        code = error.code if isinstance(error.code, int) else 1
    except BaseException as error:
        failures.append(dict(stage="qualifier", type=type(error).__name__, message=str(error),
                             traceback=traceback.format_exc()))
    finally:
        try:
            _, after = verify_sources(args)
            unchanged = after == verified
        except BaseException as error:
            unchanged = False
            failures.append(dict(stage="source_after", type=type(error).__name__, message=str(error)))
        if not unchanged:
            code = 1
        save(work/"WORKER_TERMINAL.json", dict(request_id=REQUEST_ID, identity=own,
            exit_code=code, source_identity_after=unchanged, failures=failures,
            memory=memory(), thread_affinities=pin_threads(args.cpu),
            rlimit_as=list(resource.getrlimit(resource.RLIMIT_AS)),
            rlimit_cpu=list(resource.getrlimit(resource.RLIMIT_CPU)),
            rlimit_fsize=list(resource.getrlimit(resource.RLIMIT_FSIZE))))
    return code


def terminate_owned(child, expected):
    records = []
    if child is None or child.poll() is not None:
        return records
    for sig, grace in ((signal.SIGTERM, 3.), (signal.SIGKILL, 10.)):
        if child.poll() is not None:
            break
        try:
            current = identity(child.pid)
        except (ProcessLookupError, FileNotFoundError):
            child.wait(timeout=grace)
            break
        if current != expected or current["pgid"] != child.pid:
            records.append(dict(signal=sig.name, sent=False, reason="IDENTITY_MISMATCH"))
            break
        try:
            os.killpg(child.pid, sig)
        except ProcessLookupError:
            records.append(dict(signal=sig.name, sent=False, reason="OWNED_GROUP_EXITED"))
            try:
                child.wait(timeout=grace)
            except subprocess.TimeoutExpired:
                pass
            break
        records.append(dict(signal=sig.name, sent=True, identity=expected))
        try:
            child.wait(timeout=grace)
        except subprocess.TimeoutExpired:
            continue
    return records


def archive_all(work, destination):
    require(not destination.exists() and not destination.is_relative_to(work), "New external archive required")
    files, manifest = [], {}
    for path in sorted(work.rglob("*")):
        require(not path.is_symlink(), "Symlink in owned artifact tree")
        if path.is_file():
            relative = path.relative_to(work).as_posix()
            manifest[relative] = dict(bytes=path.stat().st_size, sha256=sha(path))
            files.append((path, relative))
    save(work/"RAW_ARTIFACT_MANIFEST.json", manifest)
    files.append((work/"RAW_ARTIFACT_MANIFEST.json", "RAW_ARTIFACT_MANIFEST.json"))
    with zipfile.ZipFile(destination, "x", zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for path, relative in files:
            archive.write(path, relative)
    receipt = dict(bytes=destination.stat().st_size, sha256=sha(destination),
        within_32MiB=destination.stat().st_size <= ARTIFACT_BYTES, all_available_raw_files_retained=True)
    save(work/"ARCHIVE_RECEIPT.json", receipt)
    return receipt


def execute(args):
    environment()
    root, work, destination = Path(args.root).resolve(), Path(args.work).resolve(), Path(args.archive).resolve()
    require(not work.exists() and not destination.exists() and not destination.is_relative_to(work),
            "Existing owned request or artifact refuses replay")
    work.mkdir(parents=True)
    began = time.monotonic()
    record = dict(request_id=REQUEST_ID, science_commit=SCIENCE_COMMIT, stage="preflight",
        science_gate_writes=0, gate_write_intent=False, timed_out=False, cleanup=[],
        scientific_resubmissions=0, manifest_sha256=args.manifest_sha256)
    child, child_identity, gate_write = None, None, None
    try:
        preflight = inspect(args)
        save(work/"INSPECTION.json", preflight)
        manifest, verified = verify_sources(args)
        cpu = min(os.sched_getaffinity(0))
        old_hard = resource.getrlimit(resource.RLIMIT_AS)[1]
        resource.setrlimit(resource.RLIMIT_AS, (PARENT_BYTES, old_hard))
        pin_threads(cpu)
        shutil.copyfile(args.manifest, work/"EXECUTION_MANIFEST.json")
        shutil.copyfile(args.field, work/"INPUT_FIELD.json")
        for entry in manifest["files"]:
            path = work/"SOURCE_SNAPSHOT"/entry["path"]
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(root/entry["path"], path)
            require(sha(path) == entry["sha256"], "Archive source snapshot differs")
        require(sha(work/"EXECUTION_MANIFEST.json") == args.manifest_sha256, "Copied manifest differs")
        parent_identity = identity(os.getpid())
        save(work/"OWNED_REQUEST.json", dict(request_id=REQUEST_ID, parent=parent_identity))
        gate_read, gate_write = os.pipe()
        env = dict(os.environ)
        env.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1",
                   HCSN_EXECUTION_PROVIDER=args.provider_label)
        command = [sys.executable, "-B", str(Path(__file__).resolve()), "--worker",
            "--root", str(root), "--field", str(work/"INPUT_FIELD.json"),
            "--manifest", str(Path(args.manifest).resolve()), "--manifest-sha256", args.manifest_sha256,
            "--work", str(work), "--cpu", str(cpu), "--parent-pid", str(os.getpid()),
            "--gate-fd", str(gate_read)]
        save(work/"WORKER_INVOCATION.json", dict(request_id=REQUEST_ID, executable="same CPython",
            module="run_isolated.py --worker", source_manifest_sha256=args.manifest_sha256,
            input_field_sha256=FIELD_SHA, provider=args.provider_label, automatic_retries=0))
        deadline = time.monotonic()+OUTER_SECONDS
        with (work/"SCIENCE_STDOUT.txt").open("xb") as stdout, (work/"SCIENCE_STDERR.txt").open("xb") as stderr:
            child = subprocess.Popen(command, cwd=root, env=env, stdin=subprocess.DEVNULL,
                stdout=stdout, stderr=stderr, pass_fds=(gate_read,), start_new_session=True)
            os.close(gate_read)
            child_identity = identity(child.pid)
            resource.setrlimit(resource.RLIMIT_AS, (PARENT_BYTES, PARENT_BYTES))
            used = resource.getrusage(resource.RUSAGE_SELF)
            cpu_base = math.ceil(used.ru_utime+used.ru_stime)
            parent_cpu = (cpu_base+PARENT_EXTRA_CPU[0], cpu_base+PARENT_EXTRA_CPU[1])
            resource.setrlimit(resource.RLIMIT_CPU, parent_cpu)
            resource.setrlimit(resource.RLIMIT_FSIZE, (FILE_BYTES, FILE_BYTES))
            parent_state = dict(identity=parent_identity, memory=memory(),
                thread_affinities=pin_threads(cpu), rlimit_as=list(resource.getrlimit(resource.RLIMIT_AS)),
                rlimit_cpu=list(resource.getrlimit(resource.RLIMIT_CPU)),
                rlimit_fsize=list(resource.getrlimit(resource.RLIMIT_FSIZE)))
            require(parent_state["memory"]["VmSize_bytes"] <= PARENT_BYTES, "Parent memory admission failed")
            ready_deadline = min(deadline, time.monotonic()+READY_SECONDS)
            while not (work/"WORKER_READY.json").exists():
                require(child.poll() is None, "Worker exited before science gate")
                if time.monotonic() >= ready_deadline:
                    raise TimeoutError("Worker readiness deadline")
                time.sleep(.05)
            state = json.loads((work/"WORKER_READY.json").read_text())
            require(state["identity"] == child_identity and state["rlimit_as"] == [WORKER_BYTES]*2
                and state["rlimit_cpu"] == list(WORKER_CPU) and state["rlimit_fsize"] == [FILE_BYTES]*2
                and state["manifest_sha256"] == args.manifest_sha256
                and state["scientific_module_imported"] is False
                and all(mask == [cpu] for mask in state["thread_affinities"].values()),
                "Worker handshake failed")
            handshake = dict(request_id=REQUEST_ID, manifest_sha256=args.manifest_sha256,
                parent_limit_bytes=PARENT_BYTES, worker_limit_bytes=WORKER_BYTES,
                total_address_limit_bytes=PARENT_BYTES+WORKER_BYTES, logical_cpu=cpu,
                parent=parent_state, worker=state, outer_deadline_from_launch_seconds=OUTER_SECONDS)
            save(work/"RESOURCE_HANDSHAKE.json", handshake)
            require(child.poll() is None, "Worker died before gate")
            record["gate_write_intent"] = True
            save(work/"WRAPPER_STATUS.json", record)
            require(os.write(gate_write, b"G") == 1, "Unique gate write failed")
            os.close(gate_write)
            gate_write = None
            record.update(science_gate_writes=1, stage="science_released")
            save(work/"WRAPPER_STATUS.json", record)
            try:
                record["worker_returncode"] = child.wait(timeout=max(.001, deadline-time.monotonic()))
            except subprocess.TimeoutExpired:
                record["timed_out"] = True
                raise TimeoutError("Fixed 240-second total worker deadline")
        path = work/"science"/"RESULTS.json"
        require(path.is_file() and path.stat().st_size <= 8*MIB, "Missing or oversized scientific result")
        result = json.loads(path.read_text())
        terminal = json.loads((work/"WORKER_TERMINAL.json").read_text())
        _, after = verify_sources(args)
        record["source_identity_after"] = after == verified
        record["science_accepted"] = (record["worker_returncode"] == 0 and result.get("accepted") is True
            and result.get("execution_id") == REQUEST_ID and result.get("source_commit") == SCIENCE_COMMIT
            and terminal["request_id"] == REQUEST_ID and terminal["exit_code"] == 0
            and terminal["identity"] == child_identity and terminal["source_identity_after"] is True
            and terminal["rlimit_as"] == [WORKER_BYTES]*2
            and terminal["rlimit_cpu"] == list(WORKER_CPU)
            and terminal["rlimit_fsize"] == [FILE_BYTES]*2
            and all(mask == [cpu] for mask in terminal["thread_affinities"].values())
            and after == verified)
        record["stage"] = "worker_terminal"
    except BaseException as error:
        record.update(stage="wrapper_failed", science_accepted=False,
            failure=dict(type=type(error).__name__, message=str(error), traceback=traceback.format_exc()))
    finally:
        if gate_write is not None:
            os.close(gate_write)
        try:
            record["cleanup"] = terminate_owned(child, child_identity)
        except BaseException as error:
            record["cleanup_failure"] = dict(type=type(error).__name__, message=str(error))
        record["owned_worker_reaped"] = child is None or child.poll() is not None
        record["elapsed_before_archive_seconds"] = time.monotonic()-began
        record["parent_terminal_memory"] = memory()
        record["parent_terminal_rlimit_as"] = list(resource.getrlimit(resource.RLIMIT_AS))
        record["allocation_release_claimed"] = False
        save(work/"WRAPPER_STATUS.json", record)
    try:
        archive = archive_all(work, destination)
    except BaseException as error:
        archive = dict(created=destination.exists(), failure=dict(type=type(error).__name__, message=str(error)))
        save(work/"ARCHIVE_FAILURE.json", archive)
    final = dict(request_id=REQUEST_ID, science_commit=SCIENCE_COMMIT,
        science_accepted=record.get("science_accepted", False), science_gate_writes=record["science_gate_writes"],
        owned_worker_reaped=record["owned_worker_reaped"], archive=archive,
        elapsed_including_archive_seconds=time.monotonic()-began, allocation_release_claimed=False)
    save(work/"FINAL_EXECUTION_RECEIPT.json", final)
    print(json.dumps(final, allow_nan=False))
    return 0 if final["science_accepted"] and final["owned_worker_reaped"] and archive.get("within_32MiB") else 1


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--execute", action="store_true")
    mode.add_argument("--worker", action="store_true")
    for name in ("root", "field", "manifest", "manifest-sha256"):
        parser.add_argument("--"+name, required=True)
    for name in ("work", "archive"):
        parser.add_argument("--"+name)
    parser.add_argument("--provider-label", default="unspecified CPU execution")
    for name in ("cpu", "parent-pid", "gate-fd"):
        parser.add_argument("--"+name, type=int)
    args = parser.parse_args()
    require(len(args.manifest_sha256) == 64 and all(c in "0123456789abcdef"
            for c in args.manifest_sha256), "Full frozen manifest SHA256 required")
    if args.worker:
        require(args.work is not None and None not in (args.cpu, args.parent_pid, args.gate_fd),
                "Incomplete worker arguments")
        return worker(args)
    if args.execute:
        require(args.work is not None and args.archive is not None, "Fresh output paths required")
        return execute(args)
    print(json.dumps(inspect(args), allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
