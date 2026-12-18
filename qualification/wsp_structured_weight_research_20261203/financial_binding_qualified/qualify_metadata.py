"""Single isolated Cargo metadata-contract qualification; no production call.

Scientific library/tests contain no I/O, process, model, NDU, reward arithmetic,
or training entry point. This owner launches one pinned compiler/test command.
"""
import sys
import time
ENTRY = time.monotonic()
import ctypes
import hashlib
import json
import math
import os
from pathlib import Path
import re
import resource
import signal
import stat
import subprocess
import traceback
import zipfile

CHILD_ENTRY = resource.getrusage(resource.RUSAGE_CHILDREN)
CHILD_ENTRY_CPU = CHILD_ENTRY.ru_utime + CHILD_ENTRY.ru_stime


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pin(path):
    raw = Path(path).read_bytes()
    return {"bytes": len(raw), "sha256": sha(raw)}


def pairs(values):
    out = {}
    for k, v in values:
        need(k not in out, "duplicate JSON key")
        out[k] = v
    return out


def parse(raw):
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda x: (_ for _ in ()).throw(ValueError("nonfinite JSON")))


def fsync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    need(len(raw) <= (1 << 20), "bounded owner JSON")
    with Path(path).open("xb") as f:
        need(f.write(raw) == len(raw), "complete write")
        f.flush()
        os.fsync(f.fileno())
    need(Path(path).read_bytes() == raw, "complete owner JSON readback")
    return {"bytes": len(raw), "sha256": sha(raw)}


def children():
    raw = Path(f"/proc/self/task/{os.getpid()}/children").read_text()
    return [int(x) for x in raw.split()]


def alarm(signum, frame):
    raise TimeoutError("single qualification setup/run/persistence watchdog")


def cost():
    own = resource.getrusage(resource.RUSAGE_SELF)
    waited = resource.getrusage(resource.RUSAGE_CHILDREN)
    delta = waited.ru_utime + waited.ru_stime - CHILD_ENTRY_CPU
    return {
        "owner_CPU_seconds": own.ru_utime + own.ru_stime,
        "waited_children_CPU_at_entry": CHILD_ENTRY_CPU,
        "waited_children_CPU_delta_seconds": delta,
        "combined_CPU_seconds": own.ru_utime + own.ru_stime + max(0.0, delta),
        "entry_wall_seconds": time.monotonic() - ENTRY,
        "CPU_scope": "full owner process CPU plus this owner's reaped child-family delta; no absolute inherited-child-zero assumption",
    }


def within_budget(c):
    return (all(math.isfinite(c[k]) and c[k] >= 0 for k in
                ("owner_CPU_seconds", "waited_children_CPU_delta_seconds", "combined_CPU_seconds", "entry_wall_seconds"))
            and c["combined_CPU_seconds"] <= 10 and c["entry_wall_seconds"] <= 30)


def verify_sources(root, expected):
    actual = {}
    for path in sorted(root.rglob("*")):
        need(not path.is_symlink(), "source symlink forbidden")
        if path.is_file():
            need(path.stat().st_nlink == 1, "unique source file")
            actual[str(path.relative_to(root))] = pin(path)
    need(actual == expected, "complete immutable source file inventory")
    return actual


def verify_tools(expected):
    out = {}
    for name, spec in expected.items():
        path = Path(spec["path"])
        need(path.is_absolute() and path.is_file() and not path.is_symlink(), "explicit complete tool executable")
        actual = pin(path)
        need(actual == spec["pin"], "full tool bytes identity: " + name)
        out[name] = {"path": str(path), **actual}
    return out


def release(reserve, owned):
    if owned and reserve.exists():
        reserve.unlink()


def cleanup_owned(proc, isolated, cleanup):
    """Only after proven initial isolation may adopted children be considered ours."""
    if proc is not None:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        except BaseException:
            cleanup.append({"kind": "killpg_error", "error": traceback.format_exc()})
    if not isolated:
        return
    deadline = time.monotonic() + 2.0
    while time.monotonic() < deadline:
        for pid in children():
            try:
                os.kill(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        reaped = False
        while True:
            try:
                pid, status, usage = os.wait4(-1, os.WNOHANG)
            except ChildProcessError:
                break
            if pid == 0:
                break
            cleanup.append({"kind": "reaped", "pid": pid, "wait_status": status,
                            "CPU_seconds": usage.ru_utime + usage.ru_stime})
            if proc is not None and pid == proc.pid:
                proc.returncode = os.waitstatus_to_exitcode(status)
            reaped = True
        if not children():
            return
        if not reaped:
            time.sleep(0.01)
    cleanup.append({"kind": "unreaped_owned_children", "pids": children()})


def main():
    need(sys.flags.optimize == 0 and len(sys.argv) == 3, "unoptimized fixed protocol invocation")
    pp = Path(sys.argv[1]); pr = pp.read_bytes()
    need(sha(pr) == sys.argv[2], "complete frozen execution protocol SHA")
    p = parse(pr)
    need(p["status"] == "FROZEN_APPROVED_METADATA_TESTS" and p["execution_approved"] is True,
         "explicit fixed execution authorization")
    root = Path(p["remote_root"])
    need(pp.parent == root and Path(__file__).resolve() == root / "qualify_metadata.py", "isolated fixed owner namespace")
    need(pin(Path(__file__)) == p["owner"], "actual owner source pin")
    need(Path(sys.executable).resolve() == Path(p["tools"]["python"]["path"]), "actual pinned Python")
    need(p["budgets"] == {"combined_CPU_seconds": 10, "entry_wall_seconds": 30,
                          "guarded_phase_wall_seconds": 27, "cargo_wait_seconds": 22,
                          "cleanup_seconds": 2, "AS_bytes": 4 * 1024**3,
                          "outer_memory_max_bytes": 1024**3, "outer_timeout_seconds": 35}, "fixed approved resource scope")
    resource.setrlimit(resource.RLIMIT_CPU, (10, 11))
    resource.setrlimit(resource.RLIMIT_AS, (4 * 1024**3, 4 * 1024**3))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    signal.signal(signal.SIGALRM, alarm)
    signal.setitimer(signal.ITIMER_REAL, max(.001, 27 - (time.monotonic() - ENTRY)))
    out = root / "actual_v1"; out_owned = False
    reserve = out / "RECEIPT_RESERVE.bin"; reserve_owned = False
    isolated = False; proc = None; cleanup = []; failure = None
    result = {"status": "FAILED_RETAINED", "complete": False, "protocol_sha256": sha(pr),
              "owner": p["owner"], "cargo_launch_count": 0, "test_function_count_expected": 24,
              "new_model_forward": 0, "new_NDU_calls": 0, "new_policy_DP": 0,
              "new_training": 0, "new_remote_reward_reads": 0,
              "metadata_contract_tests_only": True, "model_quality_acceptance": False,
              "policy_effect_authority": False}
    try:
        need(children() == [], "initial isolated owner has no pre-existing children")
        libc = ctypes.CDLL(None, use_errno=True)
        need(libc.prctl(36, 1, 0, 0, 0) == 0, "enable child subreaper")
        isolated = True
        statv = os.statvfs(root)
        need(statv.f_bavail * statv.f_frsize >= 256 * (1 << 20), "minimum private build/output free space")
        out.mkdir(); out_owned = True
        with reserve.open("xb") as f:
            reserve_owned = True
            raw = hashlib.shake_256(b"hepta.financial-eval-binding.metadata-owner.v1").digest(1 << 20)
            need(f.write(raw) == len(raw), "complete receipt reserve")
            f.flush(); os.fsync(f.fileno())
        need(reserve.stat().st_blocks * 512 >= (1 << 20), "physically allocated receipt reserve")
        write(out / "PROTOCOL_COPY.json", p)
        source = root / "source"
        before = verify_sources(source, p["source_files"])
        tools_before = verify_tools(p["tools"])
        write(out / "SOURCE_BEFORE.json", before)
        write(out / "TOOLS_BEFORE.json", tools_before)
        for ancestor in [source, *source.parents]:
            need(not (ancestor / ".cargo/config").exists() and not (ancestor / ".cargo/config.toml").exists(),
                 "foreign Cargo project/ancestor config forbidden")
        target = root / "target"; target.mkdir()
        cargo_home = root / "cargo_home"; cargo_home.mkdir()
        temporary = out / "tmp"; temporary.mkdir()
        toolchain_bin = str(Path(p["tools"]["cargo"]["path"]).parent)
        env = {
            "PATH": toolchain_bin + ":/usr/bin:/bin", "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8",
            "CARGO_HOME": str(cargo_home), "CARGO_TARGET_DIR": str(target),
            "CARGO_BUILD_JOBS": "1", "CARGO_INCREMENTAL": "0", "RUST_TEST_THREADS": "1",
            "RUSTC": p["tools"]["rustc"]["path"], "TMPDIR": str(temporary),
            "RUSTFLAGS": "-C target-cpu=x86-64 -C target-feature=-fma -C codegen-units=1",
            "CARGO_PROFILE_DEV_DEBUG": "0", "CARGO_PROFILE_TEST_DEBUG": "0",
            "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
        }
        argv = [p["tools"]["cargo"]["path"], "test", "--color", "never", "--manifest-path",
                str(source / "Cargo.toml"), "--locked", "--offline", "--lib", "--", "--test-threads=1"]
        write(out / "COMMAND.json", {"argv": argv, "cwd": str(source), "env": env,
                                      "dependency_download_authorized": False, "new_target": str(target)})
        with (out / "cargo.stdout").open("xb") as stdout, (out / "cargo.stderr").open("xb") as stderr:
            proc = subprocess.Popen(argv, cwd=source, env=env, stdout=stdout, stderr=stderr, start_new_session=True)
            result["cargo_launch_count"] = 1
            deadline = min(ENTRY + 27, time.monotonic() + 22)
            while True:
                pid, status, usage = os.wait4(proc.pid, os.WNOHANG)
                if pid:
                    proc.returncode = os.waitstatus_to_exitcode(status)
                    result["cargo_wait"] = {"returncode": proc.returncode,
                                             "CPU_seconds_including_children_it_waited": usage.ru_utime + usage.ru_stime,
                                             "maxrss_platform_KiB": usage.ru_maxrss}
                    break
                need(time.monotonic() < deadline, "fixed single cargo wait deadline")
                time.sleep(.01)
            stdout.flush(); os.fsync(stdout.fileno()); stderr.flush(); os.fsync(stderr.fileno())
        leftovers = children()
        result["normal_exit_remaining_children"] = leftovers
        need(not leftovers, "normal Cargo exit left unexpected owned descendants")
        need(proc.returncode == 0, "single Cargo command must complete successfully")
        stdout_raw = (out / "cargo.stdout").read_bytes(); stderr_raw = (out / "cargo.stderr").read_bytes()
        need(len(stdout_raw) <= (1 << 20) and len(stderr_raw) <= (1 << 20), "bounded complete compiler/test logs")
        text = stdout_raw.decode("utf-8", "strict")
        passed = re.findall(r"^test (tests::[a-z0-9_]+) \.\.\. ok$", text, re.M)
        need(len(passed) == 24 and sorted(passed) == sorted(p["test_names"]), "all and only 24 frozen metadata tests passed")
        need(len(set(passed)) == 24 and "running 24 tests" in text, "one complete test harness")
        need(len(re.findall(r"^test result: ok\. 24 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out;", text, re.M)) == 1,
             "complete Rust harness success summary")
        result["test_functions_passed"] = passed
        result["source_after"] = verify_sources(source, before)
        result["tools_after"] = verify_tools(p["tools"])
        need(pp.read_bytes() == pr and pin(Path(__file__)) == p["owner"], "owner/protocol unchanged after execution")
        result["stdout"] = pin(out / "cargo.stdout"); result["stderr"] = pin(out / "cargo.stderr")
        result["status"] = "OBSERVED_ALL24_METADATA_CONTRACT_TESTS_PASS"
        result["complete"] = True
    except BaseException:
        failure = traceback.format_exc()
        result.update(status="FAILED_RETAINED", complete=False, error=failure)
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        if proc is not None and (proc.returncode is None or (isolated and children())):
            result["unexpected_process_cleanup_needed"] = True
            result.update(status="FAILED_PROCESS_FAMILY_RETAINED", complete=False)
            try:
                cleanup_owned(proc, isolated, cleanup)
            except BaseException:
                cleanup.append({"kind": "cleanup_exception", "error": traceback.format_exc()})
        result["cleanup"] = cleanup
        if isolated:
            result["remaining_owned_children"] = children()
            if result["remaining_owned_children"]:
                result.update(status="FAILED_UNREAPED_CHILDREN", complete=False)
        release(reserve, reserve_owned)
    result["cost_before_retention"] = cost()
    if not within_budget(result["cost_before_retention"]):
        result.update(status="FAILED_RESOURCE_GATE", complete=False)
    if out_owned:
        result_pin = write(out / "RESULT.json", result)
        archive = out / "COMPLETE_METADATA_EVIDENCE.zip"
        with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_DEFLATED) as z:
            for path in sorted(out.iterdir()):
                if path.is_file() and path not in (archive, reserve):
                    z.write(path, "actual/" + path.name)
            z.write(root / "qualify_metadata.py", "qualify_metadata.py")
            z.write(pp, "PROTOCOL_FROZEN.json")
            for rel in p["source_files"]:
                z.write(root / "source" / rel, "source/" + rel)
        with archive.open("rb") as f:
            os.fsync(f.fileno())
        with zipfile.ZipFile(archive) as z:
            for name in z.namelist():
                z.read(name)
            need(z.testzip() is None, "complete archive CRC/readback")
        fsync_dir(out)
        end = cost()
        complete = result["complete"] and failure is None and within_budget(end)
        complete_cost = {**end, "status": "COMPLETE_METADATA_TEST_QUALIFICATION" if complete else "FAILED_RETAINED",
                         "complete": complete, "result": result_pin, "archive": pin(archive),
                         "scope": "through complete evidence archive close/fsync/readback and directory fsync; final small cost/stdout/exit separately covered by final gate and outer exit"}
        cost_pin = write(out / "COMPLETE_COST.json", complete_cost); fsync_dir(out)
        final_cost = cost()
        complete = complete and within_budget(final_cost)
        print(json.dumps({"status": "COMPLETE_METADATA_TEST_QUALIFICATION" if complete else "FAILED_RETAINED",
                          "complete": complete, "result": result_pin, "complete_cost": cost_pin,
                          "final_post_persistence_cost": final_cost, "model_quality_acceptance": False}, sort_keys=True), flush=True)
        return 0 if complete else 1
    print(json.dumps({**result, "complete": False, "final_cost": cost(), "no_output_directory_owned": True}, sort_keys=True), flush=True)
    return 1


if __name__ == "__main__":
    try:
        code = main()
    except BaseException:
        print(json.dumps({"status": "FAILED_SETUP_OR_RETENTION_STDOUT_ONLY", "complete": False,
                          "error": traceback.format_exc(), "cost": cost(),
                          "partial_work_not_assigned_zero": True}, sort_keys=True), flush=True)
        code = 1
    sys.exit(code)
