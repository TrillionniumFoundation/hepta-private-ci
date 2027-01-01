"""One owned worker, bounded real resources, subreaper cleanup; no model imports."""
from __future__ import annotations
import argparse, ctypes, json, math, os, pathlib, resource, signal, subprocess, sys, time, traceback
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import once_common as C

def alarm_handler(signum, frame):
    raise TimeoutError("outer absolute deadline or termination signal")

def child_ids():
    text = pathlib.Path(f"/proc/self/task/{os.getpid()}/children").read_text()
    return [int(x) for x in text.split()]

def cgroup_state():
    lines = pathlib.Path("/proc/self/cgroup").read_text().splitlines()
    groups = [x.split(":", 2)[2] for x in lines if x.startswith("0::")]
    C.need(len(groups) == 1, "one cgroup-v2 membership required")
    group = pathlib.PurePosixPath(groups[0])
    C.need(group.is_absolute() and ".." not in group.parts, "unsafe cgroup path")
    base = pathlib.Path("/sys/fs/cgroup").joinpath(*group.parts[1:])
    quota = (base/"cpu.max").read_text().split()
    memory = (base/"memory.max").read_text().strip()
    C.need(len(quota) == 2 and quota[0] != "max" and int(quota[0]) == 4*int(quota[1])
           and int(quota[1]) > 0, "actual cgroup must cap four CPUs")
    C.need(memory != "max" and int(memory) in C.MEMORY_CHOICES, "actual 2GiB/4GiB cgroup cap required")
    def usage():
        rows = dict(x.split() for x in (base/"cpu.stat").read_text().splitlines())
        return int(rows["usage_usec"])
    return {"path": str(base), "cpu_max": " ".join(quota), "memory_max": int(memory)}, usage

def observe(pid):
    return os.waitid(os.P_PID, pid, os.WEXITED | os.WNOWAIT | os.WNOHANG)

def exit_code(info):
    if info is None:
        return None
    return info.si_status if info.si_code == os.CLD_EXITED else -info.si_status

def cleanup_owned(proc, deadline):
    report = {"term_attempted": False, "final_group_kill_attempted": False,
              "worker_reaped": False, "adopted_children": [], "all_direct_children_reaped": False}
    if observe(proc.pid) is None:
        report["term_attempted"] = True
        try:
            os.killpg(proc.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        term_end = min(deadline, time.monotonic()+0.75)
        while time.monotonic() < term_end and observe(proc.pid) is None:
            time.sleep(0.01)
    report["final_group_kill_attempted"] = True
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    pending = {}
    while time.monotonic() < deadline:
        # The supervisor is a dedicated subreaper. These are its own direct
        # children, not a scan or signal of unrelated processes.
        for pid in child_ids():
            if pid == proc.pid or pid in pending:
                continue
            fd = os.pidfd_open(pid, 0)
            item = {"pid": pid, "pidfd_opened": True, "kill_sent": False, "reaped": False}
            pending[pid] = (fd, item)
            report["adopted_children"].append(item)
            try:
                signal.pidfd_send_signal(fd, signal.SIGKILL)
                item["kill_sent"] = True
            except ProcessLookupError:
                pass
        if not report["worker_reaped"]:
            info = observe(proc.pid)
            if info is not None:
                report["worker_waitid_code"] = exit_code(info)
                report["worker_returncode"] = proc.wait(timeout=0)
                C.need(report["worker_returncode"] == report["worker_waitid_code"], "worker exit changed")
                report["worker_reaped"] = True
        for pid, (fd, item) in list(pending.items()):
            info = os.waitid(os.P_PIDFD, fd, os.WEXITED | os.WNOWAIT | os.WNOHANG)
            if info is not None:
                item["returncode"] = exit_code(info)
                os.waitid(os.P_PIDFD, fd, os.WEXITED)
                item["reaped"] = True
                os.close(fd)
                del pending[pid]
        if report["worker_reaped"] and not pending and not child_ids():
            report["all_direct_children_reaped"] = True
            return report
        time.sleep(0.01)
    for fd, _ in pending.values():
        os.close(fd)
    report["cleanup_deadline_exhausted"] = True
    return report

def worker_limits(parent_pid):
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(1, signal.SIGKILL, 0, 0, 0) != 0 or os.getppid() != parent_pid:
        os._exit(98)
    resource.setrlimit(resource.RLIMIT_CPU, (2400, 2401))
    resource.setrlimit(resource.RLIMIT_AS, (C.PROGRAM_AS, C.PROGRAM_AS))
    resource.setrlimit(resource.RLIMIT_FSIZE, (256*1024**2, 256*1024**2))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGALRM, signal.SIGTERM, signal.SIGINT, signal.SIGXCPU})

def cleanup_direct_after_failed_spawn(deadline):
    report = {"scope": "sole-spawn-attempt direct children", "children": [],
              "all_direct_children_reaped": False}
    pending = {}
    while time.monotonic() < deadline:
        for pid in child_ids():
            if pid in pending:
                continue
            fd = os.pidfd_open(pid, 0)
            item = {"pid": pid, "reaped": False}
            pending[pid] = (fd, item)
            report["children"].append(item)
            try:
                signal.pidfd_send_signal(fd, signal.SIGKILL)
            except ProcessLookupError:
                pass
        for pid, (fd, item) in list(pending.items()):
            info = os.waitid(os.P_PIDFD, fd, os.WEXITED | os.WNOWAIT | os.WNOHANG)
            if info is not None:
                item["returncode"] = exit_code(info)
                os.waitid(os.P_PIDFD, fd, os.WEXITED)
                item["reaped"] = True
                os.close(fd)
                del pending[pid]
        if not pending and not child_ids():
            report["all_direct_children_reaped"] = True
            return report
        time.sleep(0.01)
    for fd, _ in pending.values():
        os.close(fd)
    return report

def main():
    started = time.monotonic()
    success_deadline, hard_deadline = started+C.SUCCESS_S, started+C.HARD_S
    signal.signal(signal.SIGALRM, alarm_handler)
    signal.signal(signal.SIGTERM, alarm_handler)
    signal.signal(signal.SIGINT, alarm_handler)
    signal.signal(signal.SIGCHLD, signal.SIG_DFL)
    signal.signal(signal.SIGXCPU, alarm_handler)
    signal.setitimer(signal.ITIMER_REAL, C.HARD_S)
    resource.setrlimit(resource.RLIMIT_CPU, (20, 2401))
    resource.setrlimit(resource.RLIMIT_AS, (256*1024**2, C.PROGRAM_AS))
    resource.setrlimit(resource.RLIMIT_FSIZE, (256*1024**2, 256*1024**2))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--config-sha256", required=True)
    args = ap.parse_args()
    C.need(hasattr(os, "pidfd_open") and hasattr(os, "P_PIDFD") and
           hasattr(signal, "pidfd_send_signal"), "Linux pidfd APIs required")
    C.need(not child_ids(), "supervisor must start with no children")
    libc = ctypes.CDLL(None, use_errno=True)
    C.need(libc.prctl(36, 1, 0, 0, 0) == 0, "subreaper installation failed")
    actual_cgroup, cpu_usage = cgroup_state()
    cpu_start = cpu_usage()
    c, config_desc, review = C.config_load(args.config, args.config_sha256)
    C.runtime_verify(c)
    C.need(actual_cgroup["memory_max"] == c["resources"]["physical_memory_max_bytes"],
           "actual memory profile differs from root selection")
    frozen, _, before = C.verify_inputs(c["input_freeze"])
    _, _, saved_before = C.verify_saved_inputs(c["saved_inputs"])
    C.need(frozen["layout"] == c["layout"], "layout mismatch")
    C.need(pathlib.Path(__file__).resolve()==C.TASK/"source/run_once_supervisor.py", "fixed supervisor path")
    root = pathlib.Path(c["execution_root"])
    C.need(root.is_absolute() and not root.exists() and root.parent.is_dir(),
           "fresh absolute execution root required; never resume or overwrite")
    C.need(not root.is_symlink(), "execution root symlink")
    for d in before:
        C.need(not pathlib.Path(d["path"]).is_relative_to(root), "execution root contains frozen input")
    root.mkdir(mode=0o700)
    C.fsync_dir(root.parent)
    argv = [c["python_executable"], "-I", "-B",
            str(pathlib.Path(__file__).resolve().with_name("scan_factorial_worker.py")),
            "--config", args.config, "--config-sha256", args.config_sha256,
            "--deadline", repr(success_deadline-2.0)]
    C.create_json(root/"OWNER_INTENT.json", {
        "schema": "hepta.scan-exposure-order.owner-intent.v1",
        "execution_id": c["execution_id"], "science_key": c["science_key"],
        "config": config_desc, "source_freeze": c["source_freeze"],
        "input_freeze": c["input_freeze"], "saved_inputs": c["saved_inputs"],
        "metadata_receipt": c["metadata_receipt"], "final_review": c["final_review"],
        "argv": argv, "resources": c["resources"], "actual_cgroup": actual_cgroup,
        "cgroup_cpu_baseline_usec": cpu_start,
        "monotonic_start": started, "success_deadline": success_deadline,
        "hard_deadline": hard_deadline, "worker_spawn_limit": 1,
        "program_spawn_count_is_not_instrumented_by_supervisor": True})
    proc = None
    cleanup = None
    failure = None
    first_code = None
    attempted = 0
    logs = []
    stdout = open(root/"worker.stdout", "xb", buffering=0)
    stderr = open(root/"worker.stderr", "xb", buffering=0)
    environment = {"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8",
                   "OMP_NUM_THREADS": "4", "OPENBLAS_NUM_THREADS": "4",
                   "MKL_NUM_THREADS": "4", "NUMEXPR_NUM_THREADS": "4"}
    try:
        C.need(time.monotonic() < success_deadline, "deadline before spawn")
        attempted = 1
        parent_pid = os.getpid()
        previous_mask = signal.pthread_sigmask(signal.SIG_BLOCK,
            {signal.SIGALRM, signal.SIGTERM, signal.SIGINT, signal.SIGXCPU})
        try:
            proc = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                                    env=environment, cwd=root, close_fds=True, start_new_session=True,
                                    preexec_fn=lambda: worker_limits(parent_pid))
        finally:
            signal.pthread_sigmask(signal.SIG_SETMASK, previous_mask)
        # The child received the larger hard ceilings; tightening the supervisor
        # here does not retroactively lower the worker's limits.
        resource.setrlimit(resource.RLIMIT_CPU, (20, 21))
        resource.setrlimit(resource.RLIMIT_AS, (256*1024**2, 256*1024**2))
        resource.setrlimit(resource.RLIMIT_FSIZE, (1024**2, 1024**2))
        C.create_json(root/"WORKER_START.json", {
            "schema": "hepta.scan-exposure-order.worker-start.v1", "pid": proc.pid,
            "pgid": proc.pid, "attempt": attempted,
            "elapsed_s": time.monotonic()-started})
        while True:
            info = observe(proc.pid)
            if info is not None:
                first_code = exit_code(info)
                break
            C.need(time.monotonic() < success_deadline, "whole-task wall budget exceeded")
            used = cpu_usage()-cpu_start
            C.need(used >= 0 and used <= int(C.CPU_S*1e6), "aggregate cgroup CPU budget exceeded")
            C.need(os.fstat(stdout.fileno()).st_size <= C.MAX_LOG and
                   os.fstat(stderr.fileno()).st_size <= C.MAX_LOG, "worker log cap exceeded")
            time.sleep(0.02)
    except BaseException as e:
        failure = {"type": type(e).__name__, "message": str(e),
                   "traceback": traceback.format_exc()}
    finally:
        if proc is not None:
            try:
                cleanup = cleanup_owned(proc, hard_deadline-2.0)
            except BaseException as e:
                cleanup = {"all_direct_children_reaped": False, "exception": str(e),
                           "physical_completion": "UNKNOWN"}
                if failure is None:
                    failure = {"type": type(e).__name__, "message": str(e)}
        elif attempted:
            try:
                cleanup = cleanup_direct_after_failed_spawn(hard_deadline-2.0)
            except BaseException as e:
                cleanup = {"all_direct_children_reaped": False, "exception": str(e),
                           "physical_completion": "UNKNOWN"}
        for f in (stdout, stderr):
            f.flush()
            os.fsync(f.fileno())
            logs.append({"path": str(root/("worker.stdout" if f is stdout else "worker.stderr")),
                         "bytes": os.fstat(f.fileno()).st_size})
            f.close()
    artifacts = []
    try:
        C.need(time.monotonic() < hard_deadline-1.0, "no time for terminal preservation")
        C.need(all(x["bytes"] <= C.MAX_LOG for x in logs), "final log cap exceeded")
        C.need(proc is not None and cleanup is not None and
               cleanup.get("worker_reaped") is True and
               cleanup.get("all_direct_children_reaped") is True, "incomplete worker ownership cleanup")
        C.need(first_code == 0 and cleanup["worker_returncode"] == 0, "worker exit not zero")
        C.need(not cleanup["adopted_children"], "successful worker left an adopted subprocess")
        worker_terminal = json.loads((root/"outputs"/"WORKER_TERMINAL.json").read_bytes())
        C.need(worker_terminal["status"] == "completed" and worker_terminal["failure"] is None,
               "worker did not complete")
        result = C.read_bound(worker_terminal["result"])
        C.need(result["schema"]=="hepta.scan-exposure-order.result.v1" and
               result["status"]=="completed" and result["all_three_new_cells_completed"] is True and
               result["old_primary_exact_saved_readout_matches"] is True and
               result["old_primary_weights_identity_matches"] is True and
               result["inherited_primary_result_sha256"]==C.PRIOR_RESULT_SHA,
               "result complete three cells plus exact inherited primary")
        required={"numpy_forward_attempts":49,"numpy_forward_returns":49,
             "numpy_forward_rows":42881,"numpy_chunks_source_inferred_completed":97,
             "train_forward_attempts":900,"train_forward_returns":900,
             "backward_attempts":900,"backward_returns":900,
             "optimizer_attempts":900,"optimizer_returns":900,"checkpoint_forward_returns":12,
             "snapshots_persisted":12,"snapshots_evaluated":12,"trajectories_returned":3,
             "gradient_diagnostics_persisted":6,"torch_rebuild_returns":4}
        for name,expected in required.items():
            C.need(type(result["counts"].get(name)) is int and result["counts"][name]==expected,
                   "actual scientific count: "+name)
        for name,expected in {"npz_archives_saved":20,"gold_loader_returns":1,
             "new_teacher_forwards":0,"new_test_builder_calls":0,
             "integer_scored_arrays":30,"integer_scored_rows":53520,
             "integer_scored_token_positions":2568960}.items():
            C.need(result["additional_counts"][name]==expected,"actual additional count: "+name)
        C.need(result["execution_id"] == c["execution_id"] and
               result["science_key"] == c["science_key"], "result identity mismatch")
        _, _, after = C.verify_inputs(c["input_freeze"])
        C.need(before == after, "frozen input bytes changed")
        _, _, saved_after = C.verify_saved_inputs(c["saved_inputs"])
        C.need(saved_before==saved_after,"saved teacher/schedule/gold/old result bytes changed")
        C.source_verify(c["source_freeze"])
    except BaseException as e:
        if failure is None:
            failure = {"type": type(e).__name__, "message": str(e),
                       "traceback": traceback.format_exc()}
    # This is byte custody only, not a second model/readout/reference pass.
    for path in sorted(root.rglob("*")):
        C.need(not path.is_symlink(), "output symlink rejected")
        if path.is_file():
            artifacts.append({**C.file_desc(path), "relative_path": str(path.relative_to(root))})
    C.need(len(artifacts) <= 4096 and sum(x["bytes"] for x in artifacts) <= C.MAX_OUTPUT,
           "artifact inventory limit")
    manifest = C.create_json(root/"ARTIFACT_MANIFEST.json", {
        "schema": "hepta.scan-exposure-order.artifact-manifest.v1",
        "excludes_itself_and_later_owner_terminal": True, "files": artifacts})
    used = cpu_usage()-cpu_start
    within = time.monotonic() <= success_deadline and 0 <= used <= int(C.CPU_S*1e6)
    if failure is None and not within:
        failure = {"type": "BudgetExceeded", "message": "final wall/aggregate CPU gate"}
    terminal = {"schema": "hepta.scan-exposure-order.owner-terminal.v1",
                "status": "completed" if failure is None else "failed",
                "execution_id": c["execution_id"], "science_key": c["science_key"],
                "worker_spawn_attempts": attempted, "popen_returned": proc is not None,
                "worker_first_observed_returncode": first_code, "cleanup": cleanup,
                "failure": failure, "artifact_manifest": manifest, "logs": logs,
                "actual_cgroup": actual_cgroup, "cgroup_cpu_before_terminal_fsync_usec": used,
                "cgroup_cpu_may_include_other_members_and_is_conservative": True,
                "elapsed_before_terminal_fsync_s": time.monotonic()-started,
                "requires_external_exit0_after_fsync": True,
                "subprocess_cpu_limits_are_not_an_aggregate_cpu_claim": True}
    terminal_desc = C.create_json(root/"OWNER_TERMINAL.json", terminal)
    final_files=[C.file_desc(p) for p in root.rglob("*") if p.is_file()]
    C.need(sum(d["bytes"] for d in final_files)<=C.MAX_OUTPUT and len(final_files)<=4096,
           "final namespace cap includes manifest and owner terminal")
    if failure is None:
        C.need(time.monotonic() <= success_deadline and
               0 <= cpu_usage()-cpu_start <= int(C.CPU_S*1e6), "post-fsync success budget exceeded")
    C.need(time.monotonic() <= hard_deadline, "outer hard deadline exceeded")
    print(json.dumps({"status": terminal["status"], "terminal": terminal_desc}), flush=True)
    signal.setitimer(signal.ITIMER_REAL, 0.0)
    return 0 if failure is None else 1

if __name__ == "__main__":
    raise SystemExit(main())
