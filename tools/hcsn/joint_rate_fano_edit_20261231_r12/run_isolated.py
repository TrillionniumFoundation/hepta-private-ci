"""Owned joint rate/Fano edit worker; original small domain and no scientific retry."""
import argparse, ctypes, hashlib, json, os, resource, runpy
import signal, subprocess, sys, time, traceback, uuid, zipfile
from pathlib import Path

REQUEST_ID = "hcsn-joint-rate-fano-edit-r12-20261231-v1"
SCIENCE_COMMIT = "0db0566a3bc844420d91b080091f115829db0f46"
MIB = 1024**2
PARENT_MIN, PARENT_MAX, WORKER_BYTES = 256*MIB, 4096*MIB, 768*MIB
SCIENCE_WALL_SECONDS, READY_SECONDS, ARTIFACT_BYTES = 240, 30, 32*MIB
WORKER_CPU_SECONDS, WORKER_FILE_BYTES = (200, 210), 64*MIB
DIRECTORY = "tools/hcsn/joint_rate_fano_edit_20261231_r12"
QUALIFIER = DIRECTORY+"/qualify.py"
PINNED_SOURCES = {
    "tools/hcsn/rate_variability_20261231_r11/variance_core.py":
        "cdf685c52bfc02a44bb315f861692807b25ec1ac0d7eff9dfe1dedd6eeb49623",
    DIRECTORY+"/editor.py": "3c6843f13427461d60816349a0734383d2e7925f82363f86b3f2cf6fa85627e7",
    DIRECTORY+"/qualify.py": "3d09e8549cda2be4b9854c49cc40222eda245e230fc1571ab42a6183f5c399f0"}
PINNED_INPUTS = {
    "inputs/FIELD.json": (6858811,"46ec4550742de460dd28689e6c20b4f00cb79047e107956005bd9dfc71d195f6"),
    "inputs/FINITE_INVERSE_RESULTS.json":
        (87413,"bb31ab2c609893e95478488d87712ab40f9eba5c5b85e2506e0425151e9f9ac8")}
EXPECTED_CHECKS = (
    "source_resource_and_fixed_inputs_preflight",
    "fixed_target_inside_original_small_domain","ten_arithmetic_controls_without_oracle",
    "bounded_bisection_residual","actual_stored_drift_two_fresh_solves",
    "F64_joint_target_gate","F32_joint_target_gate","stored_pair_bytes_and_qualified_prefix",
    "write_attempts_and_completions_separate","runtime_not_adopted","exact_cost_identities",
    "source_identity_before_after","inputs_identity_after","scientific_180_seconds")


def accepted_count_identity(result):
    counts = result.get("budget",{}).get("counts",{})
    b = counts.get("bisection_points")
    if type(b) is not int or not 1 <= b <= 18:
        return False
    n = b+2
    expected = dict(solves=n,steps=157*n,field_transform_terms=36267,
        coefficient_rounds=128*157*n,recurrence_products=2904*157*n,
        residual_products=4950*157*n,queries=n,observations=2,
        point_attempts=n,bisection_points=b,stored_format_points=2,
        parameter_write_attempts=4,parameter_write_completions=4,control_attempts=10)
    edit = result.get("edit",{})
    return (counts == expected and edit.get("accepted") is True
        and result.get("runtime_adopted") is False and edit.get("runtime_adopted") is False
        and edit.get("qualified_copies_written") == 2
        and result.get("parameter_fields_valid_for_use") is True
        and len(edit.get("point_calls",[])) == n
        and all(row.get("status") == "completed" for row in edit.get("point_calls",[]))
        and result.get("whole_request_file_admission") == {
            "PROPOSED_F64.bin":False,"PROPOSED_F32.bin":False,
            "QUALIFIED_F64.bin":True,"QUALIFIED_F32.bin":True})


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
        os.fsync(handle.fileno())
    os.replace(temp, path)


def process_identity(pid):
    fields = Path("/proc/"+str(pid)+"/stat").read_text().rsplit(")", 1)[1].split()
    return {"pid": int(pid), "pgid": os.getpgid(pid), "start_ticks": int(fields[19])}


def owned_child_identity(child,parent_identity):
    if process_identity(os.getpid()) != parent_identity:
        raise RuntimeError("Owning parent identity changed")
    fields = Path("/proc/"+str(child.pid)+"/stat").read_text().rsplit(")",1)[1].split()
    group = os.getpgid(child.pid)
    if int(fields[1]) != parent_identity["pid"] or int(fields[2]) != child.pid or group != child.pid:
        raise RuntimeError("Worker is not this parent's direct session-leader child")
    return {"pid":child.pid,"pgid":group,"start_ticks":int(fields[19])}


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
    root, manifest_path = Path(root).resolve(), Path(manifest_path)
    if (manifest_path.is_symlink() or not manifest_path.is_file()
            or not manifest_path.resolve().is_relative_to(root)
            or manifest_path.stat().st_size > MIB or sha256_file(manifest_path) != digest):
        raise RuntimeError("Frozen owned manifest bytes changed")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if (manifest.get("science_commit") != SCIENCE_COMMIT
            or manifest.get("request_id") != REQUEST_ID
            or manifest.get("numeric_dependencies") != []
            or not 1 <= len(manifest["files"]) <= 64):
        raise RuntimeError("Unexpected execution or dependency identity")
    verified = {}
    for item in manifest["files"]:
        relative = Path(item["path"])
        if relative.is_absolute() or ".." in relative.parts or item["path"] in verified:
            raise RuntimeError("Unsafe or duplicate manifest path")
        path = root/relative
        if path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(root):
            raise RuntimeError("Missing or redirected source: "+item["path"])
        if path.stat().st_size != item["bytes"] or sha256_file(path) != item["sha256"]:
            raise RuntimeError("Source mismatch: "+item["path"])
        verified[item["path"]] = item["sha256"]
    for path,digest in PINNED_SOURCES.items():
        if verified.get(path) != digest:
            raise RuntimeError("Fixed scientific source pin differs: "+path)
    for path,(size,digest) in PINNED_INPUTS.items():
        if verified.get(path) != digest or (root/path).stat().st_size != size:
            raise RuntimeError("Fixed scientific input pin differs: "+path)
    if DIRECTORY+"/run_isolated.py" not in verified:
        raise RuntimeError("Owned wrapper missing from manifest")
    return manifest, verified


def parent_resources(args):
    """Apply effective soft ceilings before source/data IO; harden after child fork."""
    require_linux()
    state = memory_snapshot()
    supplied = args.parent_limit
    limit = proposed_parent_limit(state) if supplied is None else supplied
    if (type(limit) is not int or not PARENT_MIN <= limit <= PARENT_MAX
            or limit % (64*MIB) or state["VmSize_bytes"] > limit):
        raise RuntimeError("Parent memory budget admission failed")
    soft,hard = resource.getrlimit(resource.RLIMIT_AS)
    if supplied is not None and soft != limit:
        raise RuntimeError("Bootstrap parent ceiling was not actually applied")
    if hard != resource.RLIM_INFINITY and hard < max(limit,WORKER_BYTES):
        raise RuntimeError("Inherited hard ceiling cannot support this child")
    resource.setrlimit(resource.RLIMIT_AS,(limit,hard))
    cpu = min(os.sched_getaffinity(0)) if args.cpu is None else args.cpu
    masks = pin_own_threads(cpu)
    usage = resource.getrusage(resource.RUSAGE_SELF)
    cpu_base = int(usage.ru_utime+usage.ru_stime)+1
    old_cpu = resource.getrlimit(resource.RLIMIT_CPU)
    planned_cpu = ((cpu_base+60,cpu_base+65) if supplied is None
                   else (old_cpu[0],old_cpu[0]+5))
    if (planned_cpu[0] == resource.RLIM_INFINITY or planned_cpu[0] < cpu_base
            or planned_cpu[0] > cpu_base+60):
        raise RuntimeError("Bootstrap CPU budget is absent or invalid")
    if old_cpu[1] != resource.RLIM_INFINITY and old_cpu[1] < max(planned_cpu[1],WORKER_CPU_SECONDS[1]):
        raise RuntimeError("Inherited CPU hard limit cannot support parent/worker")
    resource.setrlimit(resource.RLIMIT_CPU,(planned_cpu[0],old_cpu[1]))
    resource.setrlimit(resource.RLIMIT_FSIZE,(WORKER_FILE_BYTES,WORKER_FILE_BYTES))
    args.parent_limit,args.cpu,args.parent_cpu_limits = limit,cpu,planned_cpu
    return {"request_id":REQUEST_ID,"identity":process_identity(os.getpid()),
            "parent_limit_bytes":limit,"worker_limit_bytes":WORKER_BYTES,
            "total_address_limit_bytes":limit+WORKER_BYTES,
            "memory_before":state,"memory_after":memory_snapshot(),
            "thread_affinities":masks,"rlimit_as":list(resource.getrlimit(resource.RLIMIT_AS)),
            "rlimit_cpu":list(resource.getrlimit(resource.RLIMIT_CPU)),
            "planned_hardened_parent_cpu":list(planned_cpu),
            "rlimit_fsize":list(resource.getrlimit(resource.RLIMIT_FSIZE)),
            "resources_mutated":True,"scientific_calls":0}


def verify_owner(work, parent_pid):
    owner = json.loads((Path(work)/"OWNED_REQUEST.json").read_text())
    if (owner.get("request_id") != REQUEST_ID or os.getppid() != parent_pid
            or owner.get("parent") != process_identity(parent_pid)):
        raise RuntimeError("Owning parent identity changed")
    return owner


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
    actual_death_signal = ctypes.c_int(-1)
    if (libc.prctl(2,ctypes.addressof(actual_death_signal),0,0,0) != 0
            or actual_death_signal.value != int(signal.SIGTERM)):
        raise RuntimeError("Actual PR_GET_PDEATHSIG does not match SIGTERM")
    if os.getppid() != args.parent_pid or libc.fegetround() != 0:
        raise RuntimeError("Owner changed or floating rounding mode is unregistered")
    work = Path(args.work).resolve()
    owner = verify_owner(work,args.parent_pid)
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
             "parent_death_signal":signal.Signals(actual_death_signal.value).name,
              "parent_death_signal_number":actual_death_signal.value,"rounding_mode":libc.fegetround(),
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
    owner = verify_owner(work,args.parent_pid)
    admitted = json.loads((work/"RESOURCE_HANDSHAKE.json").read_text())
    parent_limit = admitted["parent_limit_bytes"]
    if (admitted.get("request_id") != REQUEST_ID
            or admitted["parent"]["identity"] != owner["parent"]
            or not PARENT_MIN <= parent_limit <= PARENT_MAX
            or admitted["parent"]["rlimit_as"] != [parent_limit, parent_limit]
            or any(mask != [args.cpu] for mask in admitted["parent"]["thread_affinities"].values())
            or admitted["worker"]["identity"] != state["identity"]
            or admitted["manifest_sha256"] != args.manifest_sha256):
        raise RuntimeError("Resource handshake mismatch")
    verify_sources(args.root, args.manifest, args.manifest_sha256)
    verify_owner(work,args.parent_pid)
    os.chdir(args.root)
    qualifier_path = Path(args.root).resolve()/QUALIFIER
    sys.argv = [str(qualifier_path),"--root",str(Path(args.root).resolve()),
        "--field",str(Path(args.root).resolve()/"inputs/FIELD.json"),
        "--finite-domain",str(Path(args.root).resolve()/"inputs/FINITE_INVERSE_RESULTS.json"),
        "--manifest",args.manifest,"--manifest-sha256",args.manifest_sha256,
        "--handshake",str(work/"RESOURCE_HANDSHAKE.json"),"--output",str(work/"science"),
        "--request-id",REQUEST_ID,"--source-commit",SCIENCE_COMMIT]
    write_json(work/"SCIENCE_STARTED.json",
               {"request_id": REQUEST_ID, "identity": state["identity"],
                "source_commit": SCIENCE_COMMIT, "resource_gate_verified": True,
                "monotonic_start": time.monotonic()})
    code,failures = 1,[]
    try:
        runpy.run_path(str(qualifier_path),run_name="__main__")
        code = 0
    except SystemExit as error:
        code = error.code if isinstance(error.code, int) else 1
    except BaseException as error:
        failures.append({"type":type(error).__name__,"message":str(error),
                         "traceback":traceback.format_exc()})
    finally:
        try:
            _,after = verify_sources(args.root,args.manifest,args.manifest_sha256)
            unchanged = after == verified
        except BaseException as error:
            unchanged = False
            failures.append({"stage":"worker_postflight","type":type(error).__name__,"message":str(error)})
        if not unchanged:
            code = 1
        write_json(work/"WORKER_TERMINAL.json",
                   {"request_id": REQUEST_ID, "exit_code": code, "identity": state["identity"],
                    "source_identity_after":unchanged,"failures":failures,
                    "memory": memory_snapshot(),
                    "rlimit_as": list(resource.getrlimit(resource.RLIMIT_AS)),
                    "thread_affinities": pin_own_threads(args.cpu),
                    "rlimit_cpu": list(resource.getrlimit(resource.RLIMIT_CPU)),
                    "rlimit_fsize": list(resource.getrlimit(resource.RLIMIT_FSIZE))})
    return code



def terminal_summary(work):
    """Check the complete small result and stream every saved scientific artifact."""
    science = Path(work)/"science"
    paths = {name:science/name for name in ("SUMMARY.json","RESULTS.json")}
    for path in paths.values():
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 8*MIB:
            raise RuntimeError("Missing or oversized scientific terminal record")
    summary = json.loads(paths["SUMMARY.json"].read_text(encoding="utf-8"))
    result = json.loads(paths["RESULTS.json"].read_text(encoding="utf-8"))
    execution_id = summary.get("execution_id","")
    identifier = uuid.UUID(execution_id)
    if (str(identifier) != execution_id or identifier.version != 4
            or result.get("execution_id") != execution_id
            or summary.get("source_commit") != SCIENCE_COMMIT
            or result.get("source_commit") != SCIENCE_COMMIT
            or summary.get("request_id") != REQUEST_ID or result.get("request_id") != REQUEST_ID
            or any(value != result.get(key) for key,value in summary.items())):
        raise RuntimeError("Scientific UUID/source/summary identity mismatch")
    before,after = result.get("source_sha256_before",{}),result.get("source_sha256_after",{})
    if before != after or any(before.get(path) != digest for path,digest in PINNED_SOURCES.items()):
        raise RuntimeError("Terminal scientific source hashes changed")
    all_entries = list(science.rglob("*"))
    if any(p.is_symlink() for p in all_entries):
        raise RuntimeError("Symlink in scientific artifacts")
    if any(not p.is_file() and not p.is_dir() for p in all_entries):
        raise RuntimeError("Nonregular scientific artifact")
    if any(p.is_dir() and p != science/"edit" for p in all_entries):
        raise RuntimeError("Unregistered scientific subdirectory")
    entries = [p for p in all_entries if p.is_file()]
    if (not 1 <= len(entries) <= 64
            or any(not p.resolve().is_relative_to(science.resolve()) for p in entries)
            or sum(p.stat().st_size for p in entries) > 512*MIB):
        raise RuntimeError("Unexpected or oversized scientific artifact set")
    listed = {}
    for path in entries:
        if path.stat().st_size > WORKER_FILE_BYTES:
            raise RuntimeError("Scientific artifact exceeds file limit")
        relative = path.relative_to(science).as_posix()
        listed[relative] = {"bytes":path.stat().st_size,"sha256":sha256_file(path)}
    if result.get("accepted") is True:
        journal = result.get("journal",{})
        stored = listed.get("STEP_EVENTS.jsonl.gz",{})
        required = {"SUMMARY.json","RESULTS.json","LAST_PROGRESS.json","STEP_EVENTS.jsonl.gz",
            "edit/EDIT_RESULTS.json","edit/PROPOSED_F64.bin","edit/PROPOSED_F32.bin",
            "edit/QUALIFIED_F64.bin","edit/QUALIFIED_F32.bin"}
        if (set(listed) != required or journal.get("closed") is not True
                or journal.get("bytes") != stored.get("bytes")
                or journal.get("sha256") != stored.get("sha256")):
            raise RuntimeError("Complete accepted scientific artifacts not present")
        inner = json.loads((science/"edit"/"EDIT_RESULTS.json").read_text(encoding="utf-8"))
        if result.get("edit") != inner:
            raise RuntimeError("Preserved editor terminal differs from outer raw record")
        for name,size in (("F64",16),("F32",8)):
            p = science/"edit"/("PROPOSED_"+name+".bin")
            q = science/"edit"/("QUALIFIED_"+name+".bin")
            if p.stat().st_size != size or q.read_bytes() != p.read_bytes():
                raise RuntimeError("Stored qualified pair differs from proposal")
    receipt = {"request_id":REQUEST_ID,"source_commit":SCIENCE_COMMIT,
               "execution_id":execution_id,"accepted":result.get("accepted") is True,
               "scope":"post-worker saved-file identity; no new oracle or ODE",
               "files":listed,"worker_observed_seconds":result.get("worker_observed_seconds"),
               "scientific_seconds_through_final_checks":result.get("scientific_seconds_through_final_checks")}
    write_json(Path(work)/"SCIENCE_ARTIFACT_RECEIPT.json",receipt)
    return result,receipt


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
            records.append({"signal":sig.name,"sent":False,"reason":"IDENTITY_MISMATCH"})
            child.wait(timeout=10.)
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
    manifest,files,total_bytes = {},[],0
    for path in sorted(work.rglob("*")):
        if path.is_symlink():
            raise RuntimeError("Symlink in owned artifacts")
        if path.is_file():
            relative = path.relative_to(work).as_posix()
            size = path.stat().st_size
            total_bytes += size
            if size > WORKER_FILE_BYTES or total_bytes > 512*MIB or len(files) >= 2000:
                raise RuntimeError("Owned raw artifact budget exceeded; keep original files")
            manifest[relative] = {"bytes":size,"sha256":sha256_file(path)}
            files.append((path,relative))
    write_json(work/"RAW_ARTIFACT_MANIFEST.json", manifest)
    files.append((work/"RAW_ARTIFACT_MANIFEST.json", "RAW_ARTIFACT_MANIFEST.json"))
    with zipfile.ZipFile(archive_path, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for path, relative in files:
            archive.write(path, relative)
    if any(path.stat().st_size != manifest[relative]["bytes"]
           or sha256_file(path) != manifest[relative]["sha256"]
           for path,relative in files if relative != "RAW_ARTIFACT_MANIFEST.json"):
        raise RuntimeError("Raw artifact changed while archiving")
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
    _,verified = verify_sources(args.root,args.manifest,args.manifest_sha256)
    memory = memory_snapshot()
    limit,cpu = args.parent_limit,args.cpu
    masks = pin_own_threads(cpu)
    if (resource.getrlimit(resource.RLIMIT_AS)[0] != limit
            or memory["VmSize_bytes"] > limit):
        raise RuntimeError("Parent ceiling not in effect during inspection")
    return {"request_id":REQUEST_ID,"science_commit":SCIENCE_COMMIT,
            "files_verified":len(verified),"numeric_dependencies":[],
            "current_memory":memory,"thread_affinities":masks,
            "actual_parent_soft_limit_bytes":limit,"worker_limit_bytes":WORKER_BYTES,
            "total_process_address_limit_bytes":limit+WORKER_BYTES,
            "total_1GiB_only_if_parent_256MiB":limit == PARENT_MIN,
            "parent_resource_preparation":args.parent_resource_receipt,
            "science_executed":False,"resources_mutated":True}


def execute(args):
    require_linux()
    root,work = Path(args.root).resolve(),Path(args.work).resolve()
    destination = Path(args.archive).resolve()
    if work.exists() or destination.exists() or destination.is_relative_to(work):
        raise RuntimeError("Existing request/artifact refuses replay or overwrite")
    work.mkdir(parents=True,exist_ok=False)
    child,child_identity,gate_read,gate_write = None,None,None,None
    record = {"request_id":REQUEST_ID,"science_commit":SCIENCE_COMMIT,
              "stage":"preflight","science_gate_writes":0,"gate_write_intent":False,
              "timed_out":False,"cleanup":[],"source_manifest_sha256":args.manifest_sha256,
              "science_accepted":False,"archive_failures":[],
              "worker_creation_attempted":False,"worker_creation_returned":False,
              "worker_creation_unknown":False}
    started = time.monotonic()
    def interrupted(signum,frame):
        raise TimeoutError("Owned parent termination signal "+str(signum))
    for name in ("SIGTERM","SIGXCPU","SIGXFSZ"):
        if hasattr(signal,name):
            signal.signal(getattr(signal,name),interrupted)
    def failure(stage,error):
        return {"stage":stage,"type":type(error).__name__,"message":str(error),
                "traceback":traceback.format_exc()}
    def persist_status():
        try:
            write_json(work/"WRAPPER_STATUS.json",record)
        except BaseException as error:
            record["science_accepted"] = False
            record["archive_failures"].append(failure("status_write",error))
    try:
        write_json(work/"PARENT_RESOURCE_PREPARE.json",args.parent_resource_receipt)
        preflight = inspect(args)
        write_json(work/"INSPECTION.json",preflight)
        (work/"EXECUTION_MANIFEST.json").write_bytes(Path(args.manifest).read_bytes())
        manifest,verified = verify_sources(root,args.manifest,args.manifest_sha256)
        for item in manifest["files"]:
            source,target = root/item["path"],work/"snapshot"/item["path"]
            target.parent.mkdir(parents=True,exist_ok=True)
            with source.open("rb") as ih,target.open("xb") as oh:
                for block in iter(lambda:ih.read(65536),b""):
                    oh.write(block)
            if sha256_file(target) != verified[item["path"]]:
                raise RuntimeError("Saved input/source snapshot changed")
        for name in ("TRANSPORT_EXECUTE.json","BOOTSTRAP_RESOURCES_EXECUTE.json"):
            transport = root/name
            if transport.exists():
                if transport.is_symlink() or transport.stat().st_size > MIB:
                    raise RuntimeError("Invalid transport receipt")
                payload = transport.read_bytes()
                data = json.loads(payload)
                if (data["request_id"] != REQUEST_ID or data["science_commit"] != SCIENCE_COMMIT
                        or data["manifest_sha256"] != args.manifest_sha256
                        or data["action"] != "execute"):
                    raise RuntimeError("Transport receipt identity mismatch")
                (work/name).write_bytes(payload)
        cpu,parent_limit = args.cpu,args.parent_limit
        parent_identity = process_identity(os.getpid())
        write_json(work/"OWNED_REQUEST.json",{"request_id":REQUEST_ID,"parent":parent_identity})
        gate_read,gate_write = os.pipe()
        env = dict(os.environ)
        env.update({"OPENBLAS_NUM_THREADS":"1","OMP_NUM_THREADS":"1",
                    "PYTHONDONTWRITEBYTECODE":"1","HCSN_EXECUTION_PROVIDER":args.provider_label})
        command = [sys.executable,"-B",str(Path(__file__).resolve()),"--worker",
            "--root",str(root),"--manifest",str(Path(args.manifest).resolve()),
            "--manifest-sha256",args.manifest_sha256,"--work",str(work),
            "--gate-fd",str(gate_read),"--cpu",str(cpu),"--parent-pid",str(os.getpid())]
        write_json(work/"WORKER_COMMAND.json",{"argv":command,"cwd":str(root),
            "provider_label":args.provider_label,"automatic_retries":0})
        with (work/"SCIENCE_STDOUT.txt").open("wb") as stdout,(work/"SCIENCE_STDERR.txt").open("wb") as stderr:
            child_started = time.monotonic()
            deadline = child_started+SCIENCE_WALL_SECONDS
            record["worker_creation_intent"] = True
            write_json(work/"WRAPPER_STATUS.json",record)
            record["worker_creation_attempted"] = True
            child = subprocess.Popen(command,cwd=root,env=env,stdin=subprocess.DEVNULL,
                stdout=stdout,stderr=stderr,pass_fds=(gate_read,),start_new_session=True)
            record["worker_creation_returned"] = True
            os.close(gate_read)
            gate_read = None
            child_identity = owned_child_identity(child,parent_identity)
            record["worker_identity"] = child_identity
            resource.setrlimit(resource.RLIMIT_AS,(parent_limit,parent_limit))
            resource.setrlimit(resource.RLIMIT_CPU,args.parent_cpu_limits)
            parent_state = {"identity":parent_identity,"memory":memory_snapshot(),
                "rlimit_as":list(resource.getrlimit(resource.RLIMIT_AS)),
                "rlimit_cpu":list(resource.getrlimit(resource.RLIMIT_CPU)),
                "rlimit_fsize":list(resource.getrlimit(resource.RLIMIT_FSIZE)),
                "thread_affinities":pin_own_threads(cpu)}
            if parent_state["memory"]["VmSize_bytes"] > parent_limit:
                raise RuntimeError("Parent address-space admission failed")
            ready_deadline = min(deadline,child_started+READY_SECONDS)
            while not (work/"WORKER_READY.json").exists():
                if child.poll() is not None:
                    raise RuntimeError("Worker exited before science admission")
                if time.monotonic() >= ready_deadline:
                    raise TimeoutError("Worker readiness deadline exceeded")
                time.sleep(.05)
            state = json.loads((work/"WORKER_READY.json").read_text())
            if (state["request_id"] != REQUEST_ID or state["identity"] != child_identity
                    or state["parent_pid"] != os.getpid()
                    or state["rlimit_as"] != [WORKER_BYTES,WORKER_BYTES]
                    or state["manifest_sha256"] != args.manifest_sha256
                    or not state["thread_affinities"]
                    or any(mask != [cpu] for mask in state["thread_affinities"].values())
                    or state["numeric_dependencies"] != []
                    or state["numeric_library_imported_before_gate"] is not False
                    or state["rlimit_cpu"] != list(WORKER_CPU_SECONDS)
                    or state["rlimit_fsize"] != [WORKER_FILE_BYTES,WORKER_FILE_BYTES]
                    or state["scientific_module_imported"] is not False
                    or state["parent_death_signal_number"] != int(signal.SIGTERM)
                    or state["rounding_mode"] != 0):
                raise RuntimeError("Worker readiness receipt failed resource admission")
            handshake = {"request_id":REQUEST_ID,"manifest_sha256":args.manifest_sha256,
                "parent_limit_bytes":parent_limit,"worker_limit_bytes":WORKER_BYTES,
                "total_address_limit_bytes":parent_limit+WORKER_BYTES,
                "parent":parent_state,"worker":state,"logical_cpu":cpu,
                "worker_start_monotonic":child_started,"worker_deadline_monotonic":deadline,
                "worker_wall_limit_seconds":SCIENCE_WALL_SECONDS}
            write_json(work/"RESOURCE_HANDSHAKE.json",handshake)
            if child.poll() is not None or time.monotonic() >= deadline:
                raise RuntimeError("Worker unavailable before unique gate write")
            record["gate_write_intent"] = True
            record["resource_handshake"] = handshake
            write_json(work/"WRAPPER_STATUS.json",record)
            if os.write(gate_write,b"G") != 1:
                raise RuntimeError("Unique gate write failed")
            os.close(gate_write)
            gate_write = None
            record["science_gate_writes"] = 1
            record["stage"] = "science_released"
            write_json(work/"WRAPPER_STATUS.json",record)
            try:
                record["worker_returncode"] = child.wait(timeout=max(0,deadline-time.monotonic()))
            except subprocess.TimeoutExpired:
                record["timed_out"] = True
                raise TimeoutError("Worker 240-second total deadline exceeded")
            record["child_seconds_through_artifacts"] = time.monotonic()-child_started
        result,receipt = terminal_summary(work)
        record["science_execution_id"] = result["execution_id"]
        record["scientific_raw_files_verified"] = receipt["files"]
        terminal = json.loads((work/"WORKER_TERMINAL.json").read_text())
        record["worker_terminal"] = terminal
        record["science_accepted"] = (
            record["worker_returncode"] == 0 and result.get("accepted") is True
            and result.get("status") == "completed"
            and set(result.get("checks",{})) == set(EXPECTED_CHECKS)
            and all(result["checks"][name] is True for name in EXPECTED_CHECKS)
            and accepted_count_identity(result)
            and terminal.get("request_id") == REQUEST_ID and terminal.get("exit_code") == 0
            and terminal.get("identity") == child_identity
            and terminal.get("source_identity_after") is True
            and terminal.get("failures") == []
            and terminal.get("rlimit_as") == [WORKER_BYTES,WORKER_BYTES]
            and terminal.get("rlimit_cpu") == list(WORKER_CPU_SECONDS)
            and terminal.get("rlimit_fsize") == [WORKER_FILE_BYTES,WORKER_FILE_BYTES]
            and bool(terminal.get("thread_affinities"))
            and all(mask == [cpu] for mask in terminal["thread_affinities"].values()))
        record["stage"] = "worker_terminal"
    except BaseException as error:
        record["stage"] = "wrapper_failed"
        record["failure"] = failure("wrapper",error)
        record["science_accepted"] = False
    finally:
        for label,fd in (("gate_read",gate_read),("gate_write",gate_write)):
            if fd is not None:
                try:
                    os.close(fd)
                except BaseException as error:
                    record["archive_failures"].append(failure(label+"_close",error))
                    record["science_accepted"] = False
        record["worker_creation_returned"] = child is not None
        record["worker_creation_unknown"] = record["worker_creation_attempted"] and child is None
        if child is not None and child.poll() is None and child_identity is None:
            try:
                child_identity = owned_child_identity(child,parent_identity)
                record["worker_identity"] = child_identity
                record["worker_identity_recovered_from_direct_child"] = True
            except BaseException as error:
                record["worker_identity_recovery_failure"] = failure("direct_child_identity",error)
        try:
            record["cleanup"] = terminate_owned(child,child_identity)
        except BaseException as error:
            record["cleanup_failure"] = failure("owned_worker_cleanup",error)
            record["science_accepted"] = False
        record["owned_worker_reaped"] = (not record["worker_creation_attempted"] if child is None
                                          else child.poll() is not None)
        if not record["owned_worker_reaped"]:
            record["science_accepted"] = False
        try:
            _,post_verified = verify_sources(args.root,args.manifest,args.manifest_sha256)
            record["postflight_verification"] = {"passed":True,"verified_files":len(post_verified)}
        except BaseException as error:
            record["postflight_verification"] = {"passed":False,"failure":failure("postflight",error)}
            record["science_accepted"] = False
        record["elapsed_wrapper_seconds_before_archive"] = time.monotonic()-started
        try:
            record["parent_terminal_memory"] = memory_snapshot()
            record["parent_terminal_rlimit_as"] = list(resource.getrlimit(resource.RLIMIT_AS))
            record["parent_terminal_rlimit_cpu"] = list(resource.getrlimit(resource.RLIMIT_CPU))
            record["parent_terminal_thread_affinities"] = pin_own_threads(args.cpu)
            usage = resource.getrusage(resource.RUSAGE_SELF)
            record["parent_rusage"] = {"user_cpu_seconds":usage.ru_utime,
                "system_cpu_seconds":usage.ru_stime,"maximum_rss_bytes":usage.ru_maxrss*1024}
        except BaseException as error:
            record["archive_failures"].append(failure("parent_terminal_resources",error))
            record["science_accepted"] = False
        record["allocation_release_claimed"] = False
        persist_status()
    try:
        archive = archive_all(work,destination)
    except BaseException as error:
        archive = {"created":destination.exists(),"unarchived_raw_files_preserved":True,
                   "failure":failure("archive",error)}
        record["science_accepted"] = False
        try:
            write_json(work/"ARCHIVE_FAILURE.json",archive)
        except BaseException as write_error:
            record["archive_failures"].append(failure("archive_failure_record",write_error))
    final = {"request_id":REQUEST_ID,"science_commit":SCIENCE_COMMIT,
             "science_accepted":record.get("science_accepted",False),
             "science_gate_writes":record["science_gate_writes"],
             "gate_write_intent":record["gate_write_intent"],
             "science_execution_id":record.get("science_execution_id"),
             "owned_worker_reaped":record["owned_worker_reaped"],
             "worker_creation_attempted":record["worker_creation_attempted"],
             "worker_creation_returned":record["worker_creation_returned"],
             "worker_creation_unknown":record["worker_creation_unknown"],"archive":archive,
             "elapsed_wrapper_seconds_including_archive":time.monotonic()-started,
             "archive_failures":record["archive_failures"]}
    try:
        write_json(work/"FINAL_TRANSPORT_RECEIPT.json",final)
    except BaseException as error:
        final["science_accepted"] = False
        final["terminal_write_failure"] = failure("final_transport_receipt",error)
    print(json.dumps(final,ensure_ascii=False,allow_nan=False))
    return 0 if (final["science_accepted"] and final["owned_worker_reaped"]
                 and not final["archive_failures"] and archive.get("within_32MiB")) else 1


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
    parser.add_argument("--parent-limit", type=int)
    parser.add_argument("--parent-pid", type=int)
    parser.add_argument("--gate-fd", type=int)
    args = parser.parse_args()
    if len(args.manifest_sha256) != 64 or any(c not in "0123456789abcdef" for c in args.manifest_sha256):
        parser.error("Manifest digest must be the full frozen SHA256")
    if args.worker:
        if args.work is None or args.cpu is None or args.parent_pid is None or args.gate_fd is None:
            parser.error("Owned worker arguments are incomplete")
        return worker(args)
    args.parent_resource_receipt = parent_resources(args)
    if args.execute:
        if args.work is None or args.archive is None:
            parser.error("Execution requires new work and archive paths")
        return execute(args)
    print(json.dumps(inspect(args), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
