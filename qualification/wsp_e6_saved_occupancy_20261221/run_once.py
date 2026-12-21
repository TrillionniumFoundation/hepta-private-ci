"""One-launch independent parent with wait4 accounting and retained failure."""
import hashlib, json, os, resource, signal, subprocess, sys, time, traceback
from pathlib import Path


def sha(b):
    return hashlib.sha256(b).hexdigest()


def write(path, value):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    with path.open("xb") as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    return dict(path=str(path), bytes=len(raw), sha256=sha(raw))


def verify(pin):
    path = Path(pin["path"])
    if path.is_symlink() or not path.is_file():
        raise ValueError("regular pinned file")
    b = path.read_bytes()
    if len(b) != pin["bytes"] or sha(b) != pin["sha256"]:
        raise ValueError("pinned bytes: " + str(path))
    return b


def main():
    here = Path(__file__).resolve().parent
    manifest_bytes = (here / "PREPARATION_MANIFEST.json").read_bytes()
    if len(sys.argv) != 2 or sha(manifest_bytes) != sys.argv[1]:
        raise ValueError("frozen preparation manifest")
    manifest = json.loads(manifest_bytes)
    for pin in manifest["files"]:
        verify(pin)
    ppin = manifest["protocol"]
    p = json.loads(verify(ppin))
    write(here / "SCIENCE_CLAIM.json", dict(scientific_key=p["scientific_key"], manifest_sha256=sys.argv[1], process_launch_budget=1, automatic_retry=False, created_unix_seconds=time.time()))
    execution = Path(p["execution_root"])
    execution.mkdir(mode=0o700)
    control, work = execution / "control", execution / "work"
    control.mkdir(); work.mkdir()
    errors, child, usage, exit_code = [], None, None, None
    started = time.monotonic()
    timeout, completed, checked = False, False, []
    result_pin = None
    try:
        for pin in p["input_pins"].values():
            verify(pin)
        python = p["python_executable"]
        env = os.environ.copy()
        env.update(PYTHONHASHSEED="0", PYTHONDONTWRITEBYTECODE="1", OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1")
        def preexec():
            os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
            os.setpriority(os.PRIO_PROCESS, 0, 15)
            for key, value in ((resource.RLIMIT_CPU, (90, 91)), (resource.RLIMIT_AS, (1073741824, 1073741824)),
                               (resource.RLIMIT_FSIZE, (4194304, 4194304)), (resource.RLIMIT_NOFILE, (64, 64)),
                               (resource.RLIMIT_CORE, (0, 0))):
                resource.setrlimit(key, value)
        with (control / "CHILD_STDOUT.log").open("xb") as stdout, (control / "CHILD_STDERR.log").open("xb") as stderr:
            child = subprocess.Popen([python, "-I", "-B", str(here / "source/scientific_entry.py"), ppin["path"], ppin["sha256"]], cwd=work, env=env, stdout=stdout, stderr=stderr, preexec_fn=preexec, start_new_session=True)
            write(control / "CHILD_LAUNCH.json", dict(pid=child.pid, launch_attempts=1, protocol=ppin))
            deadline = time.monotonic() + 240
            while True:
                pid, status, usage = os.wait4(child.pid, os.WNOHANG)
                if pid:
                    exit_code = os.waitstatus_to_exitcode(status); child.returncode = exit_code; break
                if time.monotonic() > deadline:
                    timeout = True
                    os.killpg(child.pid, signal.SIGKILL)
                    pid, status, usage = os.wait4(child.pid, 0)
                    exit_code = os.waitstatus_to_exitcode(status); child.returncode = exit_code; break
                time.sleep(0.2)
        result_path = Path(p["scientific_output_root"]) / "RESULT.json"
        if result_path.exists():
            b = result_path.read_bytes(); result = json.loads(b)
            result_pin = dict(path=str(result_path), bytes=len(b), sha256=sha(b))
            for row in result["completed_artifacts"]:
                pin = dict(row, path=str(result_path.parent / row["path"]))
                verify(pin); checked.append(pin)
            entry = json.loads((work / "ENTRY_RESULT.json").read_bytes())
            completed = result["scientific_completed"] is True and entry["scientific_completed"] is True and not entry["runtime_denials_observed"]
        else:
            errors.append("scientific RESULT absent")
    except BaseException as exc:
        errors.append(dict(type=type(exc).__name__, message=str(exc), traceback=traceback.format_exc()))
        if child is not None and child.returncode is None:
            try:
                os.killpg(child.pid, signal.SIGKILL)
                _, status, usage = os.wait4(child.pid, 0)
                exit_code = os.waitstatus_to_exitcode(status); child.returncode = exit_code
            except ProcessLookupError:
                pass
    receipt = dict(scientific_key=p["scientific_key"], success=completed and exit_code == 0 and not timeout and not errors,
        scientific_completed=completed, child_launch_attempts=int(child is not None), child_exit_code=exit_code, timeout=timeout,
        child_wait4=None if usage is None else dict(user_cpu_seconds=usage.ru_utime, system_cpu_seconds=usage.ru_stime, max_rss_kib=usage.ru_maxrss),
        parent_wall_seconds=time.monotonic()-started, scientific_result=result_pin,
        collection_complete=completed and not errors, verified_artifacts=checked, errors=errors,
        old_files_written=False, automatic_retry=False)
    rpin = write(control / "PROCESS_RECEIPT.json", receipt)
    write(here / "SCIENCE_CLAIM.json.terminal.json", dict(scientific_key=p["scientific_key"], success=receipt["success"], process_receipt=rpin, repeat_forbidden=True))
    print(json.dumps({k:receipt[k] for k in ("success", "scientific_completed", "child_exit_code", "child_wait4", "parent_wall_seconds", "scientific_result", "errors")}, sort_keys=True))
    return 0 if receipt["success"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
