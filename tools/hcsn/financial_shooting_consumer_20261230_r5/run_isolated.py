"""Owned financial shooting worker; no financial rebuild or automatic retry."""
import argparse, ctypes, hashlib, json, os, resource, runpy
import signal, subprocess, sys, time, traceback, uuid, zipfile
from pathlib import Path

REQUEST_ID = "hcsn-financial-shooting-reset-20261230-v1"
SCIENCE_COMMIT = "b2107d9117126121a1ab6eb560dbe74095ed8078"
MIB = 1024**2
PARENT_MIN, PARENT_MAX, WORKER_BYTES = 256*MIB, 4096*MIB, 512*MIB
SCIENCE_WALL_SECONDS, READY_SECONDS, ARTIFACT_BYTES = 240, 30, 32*MIB
WORKER_CPU_SECONDS, WORKER_FILE_BYTES = (200, 210), 64*MIB
QUALIFIER = "tools.hcsn.financial_shooting_consumer_20261230_r5.qualify"


def sha256_file(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(65536), b""):
            digest.update(block)
    return digest.hexdigest()


def write_json(path, value):
    path = Path(path)
    temp = path.with_name(path.name + ".tmp-" + str(os.getpid()))
    with temp.open("w", encoding="utf-8") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2, allow_nan=False)
        handle.write("\n")
        handle.flush()
    os.replace(temp, path)


def process_identity(pid):
    fields = Path("/proc/"+str(pid)+"/stat").read_text().rsplit(")", 1)[1].split()
    return {"pid": int(pid), "pgid": os.getpgid(pid), "start_ticks": int(fields[19])}


def memory_snapshot():
    values = {}
    for line in Path("/proc/self/status").read_text().splitlines():
        if line.startswith(("VmSize:", "VmRSS:", "VmPeak:")):
            key, rest = line.split(":", 1)
            values[key+"_bytes"] = int(rest.split()[0])*1024
    values["ru_maxrss_bytes"] = int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)*1024
    return values


def require_linux():
    if sys.platform != "linux" or not hasattr(os, "sched_setaffinity") or sys.flags.optimize != 0:
        raise RuntimeError("Registered Linux affinity/rlimit environment required")


def pin_own_threads(cpu):
    for _ in range(3):
        for path in Path("/proc/self/task").iterdir():
            try:
                os.sched_setaffinity(int(path.name), {cpu})
            except ProcessLookupError:
                pass
        masks = {}
        for path in Path("/proc/self/task").iterdir():
            try:
                masks[path.name] = sorted(os.sched_getaffinity(int(path.name)))
            except ProcessLookupError:
                pass
        if masks and all(mask == [cpu] for mask in masks.values()):
            return masks
    raise RuntimeError("Every owned thread must share the one declared CPU")


def verify_sources(root, manifest_path, digest):
    root, manifest_path = Path(root).resolve(), Path(manifest_path).resolve()
    if sha256_file(manifest_path) != digest:
        raise RuntimeError("Frozen manifest bytes changed")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if (manifest.get("science_commit") != SCIENCE_COMMIT
            or manifest.get("request_id") != REQUEST_ID
            or manifest.get("numeric_dependencies") != []):
        raise RuntimeError("Unexpected execution or dependency identity")
    verified = []
    for item in manifest["files"]:
        relative = Path(item["path"])
        if relative.is_absolute() or ".." in relative.parts:
            raise RuntimeError("Manifest path escapes source root")
        path = root/relative
        if path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(root):
            raise RuntimeError("Missing or redirected source: "+item["path"])
        if path.stat().st_size != item["bytes"] or sha256_file(path) != item["sha256"]:
            raise RuntimeError("Source mismatch: "+item["path"])
        verified.append(item["path"])
    return manifest, verified


def worker(args):
    require_linux()
    resource.setrlimit(resource.RLIMIT_AS, (WORKER_BYTES, WORKER_BYTES))
    resource.setrlimit(resource.RLIMIT_CPU, WORKER_CPU_SECONDS)
    resource.setrlimit(resource.RLIMIT_FSIZE, (WORKER_FILE_BYTES, WORKER_FILE_BYTES))
    masks = pin_own_threads(args.cpu)
    libc = ctypes.CDLL(None, use_errno=True)
    libc.prctl.argtypes = (ctypes.c_int, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong)
    libc.prctl.restype = ctypes.c_int
    libc.fegetround.argtypes, libc.fegetround.restype = (), ctypes.c_int
    if libc.prctl(1, signal.SIGTERM, 0, 0, 0) != 0:
        raise OSError(ctypes.get_errno(), "PR_SET_PDEATHSIG failed")
    if os.getppid() != args.parent_pid or libc.fegetround() != 0:
        raise RuntimeError("Owner changed or floating rounding mode is unregistered")
    work = Path(args.work).resolve()
    owner = json.loads((work/"OWNED_REQUEST.json").read_text())
    if owner["request_id"] != REQUEST_ID or owner["parent"]["pid"] != args.parent_pid:
        raise RuntimeError("Worker does not belong to this request")
    _, verified = verify_sources(args.root, args.manifest, args.manifest_sha256)
    if (any(name in sys.modules for name in ("mpmath", "numpy", "scipy"))
            or any(name.startswith("tools.hcsn.") for name in sys.modules)):
        raise RuntimeError("Scientific module loaded before isolated resource gate")
    masks = pin_own_threads(args.cpu)
    state = {"request_id": REQUEST_ID, "stage": "awaiting_parent_gate",
             "identity": process_identity(os.getpid()), "parent_pid": os.getppid(),
             "thread_affinities": masks,
             "rlimit_as": list(resource.getrlimit(resource.RLIMIT_AS)),
             "memory": memory_snapshot(), "numeric_dependencies": [],
             "numeric_library_imported_before_gate": False,
             "rlimit_cpu": list(resource.getrlimit(resource.RLIMIT_CPU)),
             "rlimit_fsize": list(resource.getrlimit(resource.RLIMIT_FSIZE)),
             "manifest_sha256": args.manifest_sha256, "verified_file_count": len(verified),
             "parent_death_signal": "SIGTERM", "rounding_mode": libc.fegetround(),
             "scientific_module_imported": False}
    if (state["rlimit_as"] != [WORKER_BYTES, WORKER_BYTES]
            or state["rlimit_cpu"] != list(WORKER_CPU_SECONDS)
            or state["rlimit_fsize"] != [WORKER_FILE_BYTES, WORKER_FILE_BYTES]
            or state["identity"]["pgid"] != os.getpid()
            or state["memory"]["VmSize_bytes"] > WORKER_BYTES):
        raise RuntimeError("Actual worker resource gate failed")
    write_json(work/"WORKER_READY.json", state)
    gate = os.read(args.gate_fd, 1)
    os.close(args.gate_fd)
    if gate != b"G" or os.getppid() != args.parent_pid:
        raise RuntimeError("No owning-parent execution gate")
    admitted = json.loads((work/"RESOURCE_HANDSHAKE.json").read_text())
    parent_limit = admitted["parent_limit_bytes"]
    if (not PARENT_MIN <= parent_limit <= PARENT_MAX
            or admitted["parent"]["rlimit_as"] != [parent_limit, parent_limit]
            or any(mask != [args.cpu] for mask in admitted["parent"]["thread_affinities"].values())
            or admitted["worker"]["identity"] != state["identity"]
            or admitted["manifest_sha256"] != args.manifest_sha256):
        raise RuntimeError("Resource handshake mismatch")
    verify_sources(args.root, args.manifest, args.manifest_sha256)
    os.chdir(args.root)
    sys.path.insert(0, str(Path(args.root).resolve()))
    sys.argv = [QUALIFIER, "--output", str(work/"science"),
                "--source-commit", SCIENCE_COMMIT, "--root", str(Path(args.root).resolve())]
    write_json(work/"SCIENCE_STARTED.json",
               {"request_id": REQUEST_ID, "identity": state["identity"],
                "source_commit": SCIENCE_COMMIT, "resource_gate_verified": True,
                "monotonic_start": time.monotonic()})
    code = 1
    try:
        runpy.run_module(QUALIFIER, run_name="__main__", alter_sys=False)
        code = 0
    except SystemExit as error:
        code = error.code if isinstance(error.code, int) else 1
    finally:
        write_json(work/"WORKER_TERMINAL.json",
                   {"request_id": REQUEST_ID, "exit_code": code, "identity": state["identity"],
                    "memory": memory_snapshot(),
                    "rlimit_as": list(resource.getrlimit(resource.RLIMIT_AS)),
                    "thread_affinities": pin_own_threads(args.cpu),
                    "rlimit_cpu": list(resource.getrlimit(resource.RLIMIT_CPU)),
                    "rlimit_fsize": list(resource.getrlimit(resource.RLIMIT_FSIZE))})
    return code



def terminal_summary(work):
    """Read bounded summary and verify large raw files without loading solutions."""
    science = Path(work)/"science"
    summary_path, receipt_path = science/"SUMMARY.json", science/"FINAL_RECEIPT.json"
    if (summary_path.is_symlink() or receipt_path.is_symlink()
            or not summary_path.is_file() or summary_path.stat().st_size > 8*MIB
            or not receipt_path.is_file() or receipt_path.stat().st_size > MIB):
        raise RuntimeError("Missing or oversized scientific terminal summary/receipt")
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    execution_id = summary.get("execution_id", "")
    identifier = uuid.UUID(execution_id)
    if (str(identifier) != execution_id or identifier.version != 4
            or receipt.get("execution_id") != execution_id
            or summary.get("source_commit") != SCIENCE_COMMIT
            or receipt.get("source_commit") != SCIENCE_COMMIT
            or receipt.get("accepted") is not summary.get("accepted")
            or summary.get("request_id") != REQUEST_ID or receipt.get("request_id") != REQUEST_ID):
        raise RuntimeError("Scientific UUID/source/receipt identity mismatch")
    expected_sources = {
        "core.py": "2e6a16d3f010b821b8bdeb5af568edcdc0bf2d7af7ce64d519b67daac24201f6",
        "financial_consumer.py": "8f67a412aa5fcd77b67670a47b891abd6671cdcaf86ca64b2ac7bb16ccf74192",
        "qualify.py": "37d3af23a5e66c9b4200f8ca7cf0d2f317d0dd62b0428044443cd3a1acebe478",
    }
    if summary.get("source_sha256") != expected_sources:
        raise RuntimeError("Terminal scientific source hashes changed")
    listed = receipt.get("files", {})
    entries = list(science.iterdir())
    if any(p.is_symlink() or not p.is_file() for p in entries):
        raise RuntimeError("Unexpected nonregular scientific artifact")
    actual = {p.name for p in entries}
    if set(listed) != actual-{"FINAL_RECEIPT.json"} or "RESULTS.json" not in listed:
        raise RuntimeError("Final receipt does not cover all scientific raw files")
    for name, row in listed.items():
        if Path(name).name != name:
            raise RuntimeError("Scientific receipt path escapes its directory")
        path = science/name
        if (path.is_symlink() or not path.is_file() or path.stat().st_size > WORKER_FILE_BYTES
                or path.stat().st_size != row["bytes"] or sha256_file(path) != row["sha256"]):
            raise RuntimeError("Scientific raw artifact mismatch: "+name)
    return summary, receipt


def terminate_owned(child, identity):
    records = []
    if child is None or child.poll() is not None:
        return records
    for sig, grace in ((signal.SIGTERM, 3.), (signal.SIGKILL, 10.)):
        if child.poll() is not None:
            break
        try:
            current = process_identity(child.pid)
        except (ProcessLookupError, FileNotFoundError):
            child.wait(timeout=grace)
            break
        if current != identity or current["pgid"] != child.pid:
            records.append({"signal": sig.name, "sent": False, "reason": "IDENTITY_MISMATCH"})
            break
        try:
            os.killpg(child.pid, sig)
        except ProcessLookupError:
            records.append({"signal": sig.name, "sent": False,
                            "reason": "PROCESS_GROUP_ALREADY_EXITED",
                            "owned_group": child.pid, "identity": identity})
            child.wait(timeout=grace)
            break
        records.append({"signal": sig.name, "sent": True, "owned_group": child.pid,
                        "identity": identity})
        try:
            child.wait(timeout=grace)
        except subprocess.TimeoutExpired:
            continue
    return records


def archive_all(work, archive_path):
    work, archive_path = Path(work).resolve(), Path(archive_path).resolve()
    if archive_path.is_relative_to(work) or archive_path.exists():
        raise RuntimeError("Archive must be new and outside the owned request directory")
    manifest, files = {}, []
    for path in sorted(work.rglob("*")):
        if path.is_symlink():
            raise RuntimeError("Symlink in owned artifacts")
        if path.is_file():
            relative = path.relative_to(work).as_posix()
            manifest[relative] = {"bytes": path.stat().st_size, "sha256": sha256_file(path)}
            files.append((path, relative))
    write_json(work/"RAW_ARTIFACT_MANIFEST.json", manifest)
    files.append((work/"RAW_ARTIFACT_MANIFEST.json", "RAW_ARTIFACT_MANIFEST.json"))
    with zipfile.ZipFile(archive_path, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for path, relative in files:
            archive.write(path, relative)
    receipt = {"bytes": archive_path.stat().st_size, "sha256": sha256_file(archive_path),
               "within_32MiB": archive_path.stat().st_size <= ARTIFACT_BYTES,
               "all_raw_files_retained": True}
    write_json(work/"ARCHIVE_RECEIPT.json", receipt)
    return receipt


def proposed_parent_limit(memory):
    quantum = 64*MIB
    limit = max(PARENT_MIN, ((memory["VmSize_bytes"]+quantum-1)//quantum)*quantum+quantum)
    if limit > PARENT_MAX:
        raise RuntimeError("Existing parent exceeds the declared 4GiB address-space ceiling")
    return limit


def inspect(args):
    require_linux()
    _, verified = verify_sources(args.root, args.manifest, args.manifest_sha256)
    memory = memory_snapshot()
    limit = proposed_parent_limit(memory)
    return {"request_id": REQUEST_ID, "science_commit": SCIENCE_COMMIT,
            "files_verified": len(verified), "numeric_dependencies": [],
            "current_memory": memory, "available_cpus": sorted(os.sched_getaffinity(0)),
            "proposed_parent_limit_bytes": limit, "worker_limit_bytes": WORKER_BYTES,
            "total_process_address_limit_bytes": limit+WORKER_BYTES,
            "total_768MiB_only_if_parent_256MiB": limit == PARENT_MIN,
            "science_executed": False, "resources_mutated": False}


def execute(args):
    require_linux()
    root, work = Path(args.root).resolve(), Path(args.work).resolve()
    destination = Path(args.archive).resolve()
    if work.exists() or destination.exists() or destination.is_relative_to(work):
        raise RuntimeError("Existing request/artifact refuses replay or overwrite")
    work.mkdir(parents=True, exist_ok=False)
    child, child_identity, gate_write = None, None, None
    record = {"request_id": REQUEST_ID, "science_commit": SCIENCE_COMMIT,
              "stage": "preflight", "science_gate_writes": 0, "timed_out": False,
              "cleanup": [], "source_manifest_sha256": args.manifest_sha256}
    started = time.monotonic()
    try:
        preflight = inspect(args)
        write_json(work/"INSPECTION.json", preflight)
        (work/"EXECUTION_MANIFEST.json").write_bytes(Path(args.manifest).read_bytes())
        transport = root/"TRANSPORT_EXECUTE.json"
        if transport.exists():
            if transport.is_symlink() or transport.stat().st_size > MIB:
                raise RuntimeError("Invalid source transport receipt")
            payload = transport.read_bytes()
            data = json.loads(payload)
            if (data["request_id"] != REQUEST_ID or data["science_commit"] != SCIENCE_COMMIT
                    or data["manifest_sha256"] != args.manifest_sha256
                    or data["action"] != "execute"):
                raise RuntimeError("Transport receipt identity mismatch")
            (work/"SOURCE_TRANSPORT.json").write_bytes(payload)
        cpu = min(os.sched_getaffinity(0))
        parent_limit = preflight["proposed_parent_limit_bytes"]
        _, old_hard = resource.getrlimit(resource.RLIMIT_AS)
        if old_hard != resource.RLIM_INFINITY and old_hard < max(parent_limit, WORKER_BYTES):
            raise RuntimeError("Inherited hard ceiling cannot meet declared address-space allocation")
        resource.setrlimit(resource.RLIMIT_AS, (parent_limit, old_hard))
        pin_own_threads(cpu)
        parent_identity = process_identity(os.getpid())
        write_json(work/"OWNED_REQUEST.json", {"request_id": REQUEST_ID, "parent": parent_identity})
        gate_read, gate_write = os.pipe()
        env = dict(os.environ)
        env.update({"OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1",
                    "PYTHONDONTWRITEBYTECODE": "1",
                    "HCSN_EXECUTION_PROVIDER": args.provider_label})
        command = [sys.executable, "-B", str(Path(__file__).resolve()), "--worker",
                   "--root", str(root), "--manifest", str(Path(args.manifest).resolve()),
                   "--manifest-sha256", args.manifest_sha256, "--work", str(work),
                   "--gate-fd", str(gate_read), "--cpu", str(cpu),
                   "--parent-pid", str(os.getpid())]
        write_json(work/"WORKER_COMMAND.json", {"argv": command, "cwd": str(root),
                   "provider_label": args.provider_label, "automatic_retries": 0})
        with (work/"SCIENCE_STDOUT.txt").open("wb") as stdout, (work/"SCIENCE_STDERR.txt").open("wb") as stderr:
            child = subprocess.Popen(command, cwd=root, env=env, stdin=subprocess.DEVNULL,
                                     stdout=stdout, stderr=stderr, pass_fds=(gate_read,),
                                     start_new_session=True)
            os.close(gate_read)
            child_identity = process_identity(child.pid)
            resource.setrlimit(resource.RLIMIT_AS, (parent_limit, parent_limit))
            parent_state = {"identity": parent_identity, "memory": memory_snapshot(),
                            "rlimit_as": list(resource.getrlimit(resource.RLIMIT_AS)),
                            "thread_affinities": pin_own_threads(cpu)}
            if parent_state["memory"]["VmSize_bytes"] > parent_limit:
                raise RuntimeError("Parent address-space admission failed")
            deadline = time.monotonic()+READY_SECONDS
            while not (work/"WORKER_READY.json").exists():
                if child.poll() is not None:
                    raise RuntimeError("Worker exited before science admission")
                if time.monotonic() >= deadline:
                    raise TimeoutError("Worker readiness deadline exceeded")
                time.sleep(.05)
            state = json.loads((work/"WORKER_READY.json").read_text())
            if (state["identity"] != child_identity
                    or state["rlimit_as"] != [WORKER_BYTES, WORKER_BYTES]
                    or state["manifest_sha256"] != args.manifest_sha256
                    or any(mask != [cpu] for mask in state["thread_affinities"].values())
                    or state["numeric_dependencies"] != []
                    or state["numeric_library_imported_before_gate"] is not False
                    or state["rlimit_cpu"] != list(WORKER_CPU_SECONDS)
                    or state["rlimit_fsize"] != [WORKER_FILE_BYTES, WORKER_FILE_BYTES]
                    or state["scientific_module_imported"] is not False):
                raise RuntimeError("Worker readiness receipt failed resource admission")
            handshake = {"manifest_sha256": args.manifest_sha256,
                         "parent_limit_bytes": parent_limit,
                         "total_address_limit_bytes": parent_limit+WORKER_BYTES,
                         "parent": parent_state, "worker": state, "logical_cpu": cpu}
            write_json(work/"RESOURCE_HANDSHAKE.json", handshake)
            if child.poll() is not None:
                raise RuntimeError("Worker died before the unique gate write")
            os.write(gate_write, b"G")
            os.close(gate_write)
            gate_write = None
            record["science_gate_writes"] = 1
            record["stage"] = "science_released"
            record["resource_handshake"] = handshake
            write_json(work/"WRAPPER_STATUS.json", record)
            try:
                record["worker_returncode"] = child.wait(timeout=SCIENCE_WALL_SECONDS)
            except subprocess.TimeoutExpired:
                record["timed_out"] = True
                raise TimeoutError("Outer 240-second scientific deadline exceeded")
        result, receipt = terminal_summary(work)
        record["science_execution_id"] = result["execution_id"]
        record["scientific_raw_files_verified"] = receipt["files"]
        record["child_seconds_through_artifacts"] = receipt["child_seconds_through_artifacts"]
        record["science_accepted"] = (record["worker_returncode"] == 0
                                      and result.get("accepted") is True
                                      and result.get("status") == "accepted"
                                      and len(result.get("checks", [])) == 10
                                      and all(row.get("passed") is True for row in result["checks"]))
        record["stage"] = "worker_terminal"
    except BaseException as error:
        record["stage"] = "wrapper_failed"
        record["failure"] = {"type": type(error).__name__, "message": str(error),
                             "traceback": traceback.format_exc()}
        record["science_accepted"] = False
    finally:
        if gate_write is not None:
            os.close(gate_write)
        try:
            record["cleanup"] = terminate_owned(child, child_identity)
        except BaseException as error:
            record["cleanup_failure"] = {"type": type(error).__name__,
                "message": str(error), "traceback": traceback.format_exc()}
            record["science_accepted"] = False
        record["owned_worker_reaped"] = child is None or child.poll() is not None
        try:
            _, post_verified = verify_sources(args.root, args.manifest, args.manifest_sha256)
            record["postflight_verification"] = {"passed": True,
                                                  "verified_files": len(post_verified)}
        except BaseException as error:
            record["postflight_verification"] = {"passed": False,
                "error": type(error).__name__, "message": str(error)}
            record["science_accepted"] = False
            if record["stage"] == "worker_terminal":
                record["stage"] = "postflight_failed"
        record["elapsed_wrapper_seconds"] = time.monotonic()-started
        record["parent_terminal_memory"] = memory_snapshot()
        record["parent_terminal_rlimit_as"] = list(resource.getrlimit(resource.RLIMIT_AS))
        record["allocation_release_claimed"] = False
        write_json(work/"WRAPPER_STATUS.json", record)
    try:
        archive = archive_all(work, destination)
    except BaseException as error:
        archive = {"created": destination.exists(), "all_raw_files_retained": True,
                   "failure": {"type": type(error).__name__, "message": str(error)}}
        write_json(work/"ARCHIVE_FAILURE.json", archive)
    final = {"request_id": REQUEST_ID, "science_commit": SCIENCE_COMMIT,
             "science_accepted": record.get("science_accepted", False),
             "science_gate_writes": record["science_gate_writes"],
             "science_execution_id": record.get("science_execution_id"),
             "owned_worker_reaped": record["owned_worker_reaped"], "archive": archive}
    print(json.dumps(final, ensure_ascii=False, allow_nan=False))
    return 0 if final["science_accepted"] and final["owned_worker_reaped"] and archive.get("within_32MiB") else 1


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--execute", action="store_true")
    mode.add_argument("--worker", action="store_true")
    parser.add_argument("--root", required=True)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--work")
    parser.add_argument("--archive")
    parser.add_argument("--provider-label", default="unspecified CPU execution")
    parser.add_argument("--cpu", type=int)
    parser.add_argument("--parent-pid", type=int)
    parser.add_argument("--gate-fd", type=int)
    args = parser.parse_args()
    if len(args.manifest_sha256) != 64 or any(c not in "0123456789abcdef" for c in args.manifest_sha256):
        parser.error("Manifest digest must be the full frozen SHA256")
    if args.worker:
        if args.work is None or args.cpu is None or args.parent_pid is None or args.gate_fd is None:
            parser.error("Owned worker arguments are incomplete")
        return worker(args)
    if args.execute:
        if args.work is None or args.archive is None:
            parser.error("Execution requires new work and archive paths")
        return execute(args)
    print(json.dumps(inspect(args), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
