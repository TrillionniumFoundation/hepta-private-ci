"""OFFLINE_HISTORICAL_REPLAY: bounded observation of pinned old snapshots.

Default is read-only preflight. Original trainer resource thresholds, manual
hold, Value priority and global flock are retained. This independent research
profile requests no new training candidate, registration or prospective trial.
The original new-candidate calendar and production services are not modified.
The worker enters the pinned original Landlock/seccomp sandbox before torch.
"""
from __future__ import annotations
import argparse, ctypes, fcntl, hashlib, importlib, json, os, resource
import signal, sqlite3, stat, subprocess, sys, time
from pathlib import Path
from capture_core import need, pin, read_bound, wire, write_once

def file_sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as stream:
        while chunk := stream.read(1 << 20): h.update(chunk)
    return h.hexdigest()

def load_request(path):
    raw = Path(path).read_bytes(); request = json.loads(raw)
    need(request["schema"] == "hepta.wsp.laya-offline-activation-request.v2", "REQUEST_SCHEMA")
    need(request["read_only_historical_replay"] is True and request["new_holdout_rows"] == 0,
         "REPLAY_SCOPE")
    need(request["execution_profile"] == "OFFLINE_HISTORICAL_REPLAY", "OFFLINE_REPLAY_PROFILE")
    need(request["no_prospective_or_production_requests"] == {
        "new_candidate": True, "new_training_job": True, "new_forward_trial": True,
        "live_source_refresh": True, "owner_role": True, "production_writes": True},
        "NO_PROSPECTIVE_OR_PRODUCTION_REQUESTS")
    here = Path(__file__).resolve().parent
    for name, ident in request["capture_source_pins"].items():
        need(Path(name).name == name and pin((here/name).read_bytes()) == ident, "CAPTURE_SOURCE_PIN")
    return request, pin(raw)

def source_modules(request):
    """No model package is imported here; all selected original bytes are pinned."""
    guard = json.loads(read_bound(request["active_guard_config"]))
    config = json.loads(read_bound(request["active_original_config"]))
    read_bound(request["safetensors_buffer_loader_source"])
    need(guard["original_config"] == request["active_original_config"]["path"] and
         guard["original_config_sha256"] == request["active_original_config"]["identity"]["sha256"],
         "ACTIVE_ORIGINAL_CONFIGURATION")
    need(config["runtime_directory"] == request["historical_runtime_root"] and
         config["require_worker_sandbox"] is True and config["automatic_trading"] is False,
         "ORIGINAL_RUNTIME_AND_SCOPE")
    root = Path(config["runtime_directory"])
    for rel, sha in config["runtime_sha256"].items():
        p = Path(rel)
        need(not p.is_absolute() and ".." not in p.parts and
             file_sha(root/p) == sha, "ORIGINAL_RUNTIME_FILE:" + rel)
    guardroot = Path(request["guard_module_root"])
    for name, sha in guard["guard_files_sha256"].items():
        need(Path(name).name == name and file_sha(guardroot/"historical_training"/name) == sha,
             "GUARD_RUNTIME_FILE:" + name)
    sys.path[:0] = [str(guardroot), str(root/"learn"), str(root/"scripts")]
    guard_module = importlib.import_module("historical_training.resident_resource_guard")
    priority = importlib.import_module("historical_training.value_priority_admission")
    resident = importlib.import_module("laya_cell.resident")
    need(Path(guard_module.__file__).resolve() == (guardroot/"historical_training/resident_resource_guard.py").resolve(),
         "SELECTED_GUARD_IMPORT")
    need(Path(resident.__file__).resolve() == (root/"learn/laya_cell/resident.py").resolve(), "SELECTED_RESIDENT_IMPORT")
    need("torch" not in sys.modules, "NO_TORCH_DURING_PREFLIGHT")
    need(guard["resource_rule"] == guard_module.RESOURCE_RULE and guard["max_heavy_workers"] == 1,
         "UNMODIFIED_RESOURCE_POLICY")
    return guard, config, guard_module, priority

def running_controller(config_path, runtime_root, guardroot):
    matches = []
    for entry in Path("/proc").iterdir():
        if not entry.name.isdecimal(): continue
        try:
            args = (entry/"cmdline").read_bytes().split(b"\0")
            if b"historical_training.resident_resource_guard" not in args: continue
            expected = str(config_path).encode()
            if expected not in args or b"trainer" not in args: continue
            environ = (entry/"environ").read_bytes().split(b"\0")
            paths = [x.split(b"=", 1)[1].decode() for x in environ if x.startswith(b"PYTHONPATH=")]
            need(len(paths) == 1 and paths[0].split(os.pathsep)[:2] ==
                 [str(guardroot), str(Path(runtime_root)/"learn")], "RUNNING_SOURCE_IMPORT_PATH")
            need(Path(os.readlink(entry/"cwd")) == Path(runtime_root), "RUNNING_SOURCE_CWD")
            matches.append(int(entry.name))
        except (FileNotFoundError, ProcessLookupError): continue
    need(len(matches) == 1, "ONE_BOUND_ACTIVE_TRAINER_CONTROLLER")
    return matches[0]

def preflight(request):
    cpu, wall = time.process_time(), time.monotonic()
    guard, config, module, priority = source_modules(request)
    now = int(time.time()*1000)
    need(file_sha(guard["period_path"]) == guard["period_sha256"], "ORIGINAL_PERIOD_PIN")
    controller = running_controller(request["active_guard_config"]["path"],
        config["runtime_directory"], request["guard_module_root"])
    mem = module.parse_meminfo(Path("/proc/meminfo").read_text())
    pressure = module.parse_full_psi(Path("/proc/pressure/memory").read_text())
    resources = module.assess_resources(mem, pressure, now,
        os.path.lexists(guard["manual_hold_path"]), role="trainer")
    statuspath = Path(config["control_directory"])/"status.json"
    rawstatus = statuspath.read_bytes(); status = json.loads(rawstatus)
    reasons = list(resources["reasons"])
    if not 0 <= now-status["at_ms"] <= 120000: reasons.append("CONTROLLER_STATUS_STALE_OR_FUTURE")
    if status.get("job_counts", {}).get("RUNNING") != 0: reasons.append("ORIGINAL_TRAINING_WORKER_ACTIVE")
    if status.get("state") == "WORKER_TERMINATION_PENDING": reasons.append("ORIGINAL_WORKER_TERMINATION_PENDING")
    if status.get("last_candidate_id") != request["candidate_id"]: reasons.append("CURRENT_CANDIDATE_CHANGED")
    # Read-only transaction; never instantiate a Supervisor or reserve rows.
    dbpath = Path(config["control_directory"])/"scheduler.sqlite"
    db = sqlite3.connect(dbpath.as_uri()+"?mode=ro", uri=True, timeout=2)
    try:
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        running = db.execute("SELECT COUNT(*) FROM jobs WHERE status='RUNNING'").fetchone()[0]
    finally: db.close()
    if running: reasons.append("RUNNING_JOB_IN_READONLY_SQL_SNAPSHOT")
    # The original registration calendar belongs to new-candidate/trial
    # scheduling. This profile requests neither. Resource/manual-hold/priority
    # gates remain unchanged and must pass twice around the same global flock.
    value_evidence = None
    if guard.get("value_priority") is not None:
        hold, reason, value_evidence = priority.decision(guard["value_priority"], "trainer", now)
        if hold: reasons.append(reason)
    report = {"schema": "hepta.wsp.laya-offline-activation-preflight.v2", "at_ms": now,
        "ready_before_shared_lease": not reasons, "reasons": sorted(set(reasons)),
        "active_controller_pid": controller, "original_controller_status": pin(rawstatus),
        "original_status_state_observed": status["state"],
        "actual_original_resource_assessment": resources,
        "execution_profile": "OFFLINE_HISTORICAL_REPLAY",
        "prospective_calendar_applied": False,
        "prospective_calendar_scope": "UNCHANGED_NEW_CANDIDATE_AND_FORWARD_REGISTRATION_ONLY",
        "new_training_job_requested": False, "new_candidate_requested": False,
        "new_forward_trial_requested": False, "original_services_or_rules_changed": False,
        "value_priority_evidence": value_evidence, "new_trial_allocations": 0,
        "role": "OFFLINE_HISTORICAL_REPLAY", "resource_threshold_profile_source": "trainer",
        "priority_policy_role_source": "trainer", "source_scope": "PINNED_HISTORICAL_TRAIN_SNAPSHOTS",
        "current_live_quote_readiness_is_not_claimed": True,
        "global_shared_lease_acquired": False, "torch_imported": "torch" in sys.modules,
        "model_payload_reads": 0, "GPU_initialized": False,
        "production_service_or_configuration_writes": 0,
        "CPU_seconds": time.process_time()-cpu, "wall_seconds": time.monotonic()-wall}
    need(not report["torch_imported"], "NO_TORCH_PREFLIGHT")
    return report, guard, config

def inherited_lease(fd, expected):
    need(fd >= 3, "INHERITED_LEASE_FD")
    f, p = os.fstat(fd), os.stat(expected, follow_symlinks=False)
    need((f.st_dev, f.st_ino) == (p.st_dev, p.st_ino) and stat.S_ISREG(f.st_mode) and
         f.st_uid == os.geteuid() and not f.st_mode & 0o077, "SAME_GLOBAL_LEASE")
    fcntl.flock(fd, fcntl.LOCK_EX|fcntl.LOCK_NB)
    os.set_inheritable(fd, False)

def execution_cgroup():
    """Require a bounded transient cgroup; do not write any cgroup settings."""
    lines = Path("/proc/self/cgroup").read_text().splitlines()
    relative = [s[3:] for s in lines if s.startswith("0::")]
    need(len(relative) == 1 and relative[0].startswith("/") and ".." not in Path(relative[0]).parts,
         "CGROUP_V2_REQUIRED")
    group = Path("/sys/fs/cgroup")/relative[0].lstrip("/")
    memory = (group/"memory.max").read_text().strip()
    quota, period = (group/"cpu.max").read_text().split()
    need(memory.isdecimal() and (3 << 30) <= int(memory) <= (6 << 30), "BOUNDED_3_TO_6GIB_CGROUP")
    need(quota.isdecimal() and period.isdecimal() and 0 < int(quota)*100 <= int(period)*150,
         "AT_MOST_150_PERCENT_CPU_CGROUP")
    return {"memory_max_bytes": int(memory), "cpu_quota": int(quota), "cpu_period": int(period),
            "worker_timeout_seconds": 600, "original_admission_still_required": True}

def worker(args, request, request_pin):
    need(args.controller_pid == os.getppid(), "LIVE_CONTROLLER_PARENT")
    libc = ctypes.CDLL(None, use_errno=True)
    need(libc.prctl(1, signal.SIGKILL, 0, 0, 0) == 0 and os.getppid() == args.controller_pid,
         "PARENT_DEATH_GUARD")
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    guard, config, *_ = source_modules(request)
    inherited_lease(args.lease_fd, Path(guard["state_root"])/"heavy-worker.lock")
    admission = json.loads(Path(args.admission).read_bytes())
    need(admission["request"] == request_pin and admission["controller_pid"] == args.controller_pid and
         admission["second_check"]["ready_before_shared_lease"] is True and
         0 <= time.time_ns()-admission["issued_unix_ns"] <= 30_000_000_000,
         "CURRENT_BOUND_ADMISSION")
    output = Path(request["output_directory"])
    need(Path(args.admission).parent == output and output.is_dir(), "OWN_OUTPUT")
    # The internal entry validates current admission itself. A same-owner
    # controller-supplied receipt is not a substitute for fresh policy/caps.
    worker_limits = execution_cgroup()
    worker_check, _, _ = preflight(request)
    write_once(output/"WORKER_PREFLIGHT.private.json", wire({
        "request": request_pin, "fresh_check": worker_check,
        "execution_limits": worker_limits, "shared_lease_verified": True})+b"\n")
    need(worker_check["ready_before_shared_lease"] is True, "WORKER_CURRENT_RESOURCE_OR_PRIORITY_HOLD")
    from laya_cell import resident_hip_runtime as hip
    context = hip.prepare_worker(config, "predict")
    readonly = [config["base_directory"], str(Path(config["python"]).parent.parent),
        config["runtime_directory"], request["guard_module_root"], str(Path(__file__).parent),
        str(Path(args.request)), guard["state_root"], guard["period_path"]]
    readonly.extend(x["path"] for x in (request["job"], request["rows"], request["dataset"],
        request["closed_action_source"], request["active_guard_config"], request["active_original_config"],
        request["base_manifest"]))
    for item in request["models"].values():
        readonly.extend([item["manifest"]["path"], item["adapter"]["path"]])
    if context is not None: readonly.extend(context["readonly"])
    from sandbox import enter
    receipt = enter({"output_dir": str(output), "period_path": config["period_path"],
        "legacy_capture": str(Path.home()/".local/state/heptatrader/paper-driver/cost-observations.jsonl"),
        "oms_path": config["oms_path"], "export_dir": config["export_directory"],
        "read_only_paths": readonly})
    receipt.update(research_capture=True, execution_profile="OFFLINE_HISTORICAL_REPLAY",
                   original_prediction_runtime_only=True,
                   forward_trial_created=False, owner_role_claimed=False)
    write_once(output/"SANDBOX.private.json", wire(receipt)+b"\n")
    hip.activate(context)
    import torch
    hip.prove(context, "AFTER_TORCH_BEFORE_MODEL")
    from capture_core import run_capture
    result = run_capture(request, output, context)
    print(json.dumps({"capture_complete": True, "counts": result["counts"]}), flush=True)

def execute(args, request, request_pin):
    first, guard, config = preflight(request)
    if not first["ready_before_shared_lease"]:
        print(json.dumps(first, sort_keys=True), flush=True)
        return 78
    limits = execution_cgroup()
    # Existing cooperating-writer lease only; no alternate lock or new policy.
    lockpath = Path(guard["state_root"])/"heavy-worker.lock"
    fd = os.open(lockpath, os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
    child = None
    try:
        inherited_lease(fd, lockpath)
        second, _, _ = preflight(request)
        if not second["ready_before_shared_lease"]:
            print(json.dumps(second, sort_keys=True), flush=True)
            return 78
        output = Path(request["output_directory"])
        need(output.is_absolute() and not output.exists() and
             output.parent.resolve() == Path(request["owned_output_parent"]).resolve(), "NEW_OWNED_OUTPUT")
        output.mkdir(mode=0o700)
        admission = {"request": request_pin, "controller_pid": os.getpid(),
            "issued_unix_ns": time.time_ns(), "first_check": first, "second_check": second,
            "shared_global_lease_inode": os.fstat(fd).st_ino, "execution_limits": limits}
        admission_path = output/"ADMISSION.private.json"
        write_once(admission_path, wire(admission)+b"\n")
        from laya_cell import resident_hip_runtime as hip
        env = dict(os.environ)
        env.update(PYTHONPATH=config["runtime_directory"]+"/learn:"+request["guard_module_root"],
            PYTHONDONTWRITEBYTECODE="1", OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="2",
            HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", USE_TF="0")
        env = hip.worker_environment(config, env)
        command = [config["python"], "-B", str(Path(__file__).resolve()), "--worker",
            "--request", str(Path(args.request).resolve()), "--admission", str(admission_path),
            "--lease-fd", str(fd), "--controller-pid", str(os.getpid())]
        before = resource.getrusage(resource.RUSAGE_CHILDREN); started = time.monotonic()
        with (output/"WORKER_STDOUT.private.log").open("xb") as stdout, (output/"WORKER_STDERR.private.log").open("xb") as stderr:
            child = subprocess.Popen(command, env=env, cwd=output, pass_fds=(fd,),
                                     stdout=stdout, stderr=stderr)
            try: code = child.wait(timeout=600)
            except subprocess.TimeoutExpired:
                child.terminate()
                try: child.wait(timeout=15)
                except subprocess.TimeoutExpired: child.kill(); child.wait(timeout=15)
                code = 124
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        write_once(output/"PROCESS_COST.private.json", wire({"exit_code": code,
            "worker_including_import_CPU_seconds": after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime,
            "wall_seconds": time.monotonic()-started, "retries": 0})+b"\n")
        return code
    finally:
        # Never release this descriptor while its child remains alive.
        if child is not None and child.poll() is None:
            child.terminate()
            try: child.wait(timeout=15)
            except subprocess.TimeoutExpired: child.kill(); child.wait(timeout=15)
        os.close(fd)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--request", required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--execute", action="store_true")
    mode.add_argument("--worker", action="store_true")
    parser.add_argument("--admission")
    parser.add_argument("--lease-fd", type=int)
    parser.add_argument("--controller-pid", type=int)
    args = parser.parse_args(); os.umask(0o077); sys.dont_write_bytecode = True
    request, identity = load_request(args.request)
    if args.worker:
        worker(args, request, identity); return 0
    if args.execute: return execute(args, request, identity)
    report, _, _ = preflight(request)
    print(json.dumps(report, sort_keys=True), flush=True)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
