"""Single bounded local hybrid run, preserving all complete stage originals."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import subprocess
import sys
import time

sys.dont_write_bytecode = True
SOURCE_PIN = {"bytes": 4784, "sha256": "8e6e7c60302e4e269a0dd636e03d34207214d0e32c7fa2b0ceff287d623d240d"}
TASK = "ndu-hia-next64-cash-hybrid-29c21622-v1"
CHILD = None
OWNER_SIGNALS = {signal.SIGALRM, signal.SIGTERM, signal.SIGXCPU, signal.SIGXFSZ}


def need(ok, why):
    if ok is not True:
        raise ValueError(why)


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def token(s):
    return [s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns,
            s.st_mode, s.st_uid, s.st_gid, s.st_nlink]


def read(path, cap=16 << 20):
    need(path.is_absolute() and path == path.resolve(), "canonical file")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and 0 <= before.st_size <= cap, "bounded regular file")
        blocks, left = [], cap + 1
        while left:
            block = os.read(fd, min(65536, left))
            if not block:
                break
            blocks.append(block)
            left -= len(block)
        raw = b"".join(blocks)
        need(len(raw) == before.st_size
             and token(before) == token(os.fstat(fd)) == token(path.lstat()),
             "stable whole file")
        return raw, token(before)
    finally:
        os.close(fd)


def observe(path, cap=16 << 20):
    raw, t = read(path, cap)
    return {"pin": pin(raw), "token": t}


def write(path, obj):
    raw = (json.dumps(obj, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    need(len(raw) <= 1 << 20, "record cap")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    need(read(path)[0] == raw, "whole record readback")
    return pin(raw)


def sources(source):
    raw, mt = read(source / "SOURCE_MANIFEST.json")
    need(pin(raw) == SOURCE_PIN, "fixed hybrid source manifest")
    m = json.loads(raw)
    need(m["schema"] == "hepta.hia-next64.cash-hybrid-source.v1", "source schema")
    actual, dirs = set(), set()
    for p in source.rglob("*"):
        need(not p.is_symlink(), "no source symlinks")
        if p.is_file():
            actual.add(p.relative_to(source).as_posix())
        elif p.is_dir():
            dirs.add(p.relative_to(source).as_posix())
        else:
            raise ValueError("regular source namespace")
    expected = set(m["files"]) | {"SOURCE_MANIFEST.json"}
    need(actual == expected, "complete source namespace")
    expected_dirs = {q.as_posix() for name in expected for q in Path(name).parents
                     if q != Path(".")}
    need(dirs == expected_dirs, "complete source directory namespace")
    files = {}
    for name, identity in m["files"].items():
        got = observe(source / name)
        need(got["pin"] == identity, "source identity: " + name)
        files[name] = got
    return {"manifest": SOURCE_PIN, "manifest_token": mt, "files": files}


def close_owner(signum, _):
    if CHILD is not None and CHILD.poll() is None:
        try:
            os.killpg(CHILD.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    os._exit(124)


def run_stage(stage, source, out, before, plan, parent=None):
    global CHILD
    need(not out.exists() and source not in out.parents and out not in source.parents,
         "new stage directory")
    need(sources(source) == before, "source before stage")
    parent_seen = {}
    if parent is not None:
        raw, t = read(parent / "PROCESS.json")
        pr = json.loads(raw)
        need(pr["returncode"] == 0 and pr["timed_out"] is False
             and pr["source_before"] == before == pr["source_after"],
             "same-source successful prior stage")
        parent_seen["PROCESS.json"] = {"pin": pin(raw), "token": t}
        for name, identity in pr["outputs"].items():
            got = observe(parent / name)
            need(got == identity, "whole prior output: " + name)
            parent_seen[name] = got
    if stage == "compile":
        cmd = ["/usr/bin/gcc", "-std=c11", "-D_POSIX_C_SOURCE=200809L", "-O2",
               "-fno-fast-math", "-ffp-contract=off", "-frounding-math", "-Wall",
               "-Wextra", "-Werror", "-no-pie", str(source / "hybrid_cash_gplus.c"),
               str(source / "native/NATIVE_OBJECT.o"), "-lm", "-o",
               str(out / "hybrid_cash_gplus")]
        wall, cpu, memory = 60, 45, 768 << 20
        extras = ["hybrid_cash_gplus"]
    elif stage == "native":
        need(pr["stage"] == "compile", "compile parent")
        cmd = [str(parent / "hybrid_cash_gplus"), str(source / "parent/INPUT.txt"),
               str(out / "HIA_CALLS.jsonl")]
        wall, cpu, memory = 60, 45, 256 << 20
        extras = ["HIA_CALLS.jsonl"]
    else:
        need(stage == "saved" and pr["stage"] == "native", "native parent")
        cmd = [plan["python"], "-E", "-s", "-S", "-B", "-u",
               str(source / "read_hybrid_saved.py"), "--input", str(source / "parent/INPUT.txt"),
               "--cases", str(source / "parent/CASES.json"), "--math-trace",
               str(parent / "STDOUT.original"), "--call-trace", str(parent / "HIA_CALLS.jsonl"),
               "--out", str(out / "saved_reader")]
        wall, cpu, memory = 135, 120, 768 << 20
        extras = ["saved_reader/RESULT.json", "saved_reader/MUTATIONS.json",
                  "saved_reader/HIA_CALLS_REVIEW.json", "saved_reader/HYBRID_RESULT.json"]
    need(cmd == plan["stages"][stage]["argv"], "actual argv equals preregistered argv")
    limits = {"wall_seconds": wall, "cpu_soft_seconds": cpu, "cpu_hard_seconds": cpu + 5,
              "address_bytes": memory, "file_bytes": 16 << 20, "nofile": 64,
              "one_cpu": True, "nice_increment": 15, "core_bytes": 0}
    need(limits == plan["stages"][stage]["limits"], "preregistered limits")
    out.mkdir(mode=0o700)
    write(out / "NORMAL.json", {"stage": stage, "argv": cmd, "limits": limits,
                               "source": SOURCE_PIN, "parent": parent_seen})

    def child_limits():
        resource.setrlimit(resource.RLIMIT_CPU, (cpu, cpu + 5))
        resource.setrlimit(resource.RLIMIT_AS, (memory, memory))
        resource.setrlimit(resource.RLIMIT_FSIZE, (16 << 20, 16 << 20))
        resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        os.nice(15)
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
        for sig in OWNER_SIGNALS:
            signal.signal(sig, signal.SIG_DFL)
        signal.pthread_sigmask(signal.SIG_UNBLOCK, OWNER_SIGNALS)

    start = time.monotonic_ns()
    timed_out, signals, launch_error, rc = False, [], None, None
    env = {"PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C",
           "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1"}
    with (out / "STDOUT.original").open("xb") as so, (out / "STDERR.original").open("xb") as se:
        try:
            # Publish the owned handle before delivering a pending owner close signal.
            old_mask = signal.pthread_sigmask(signal.SIG_BLOCK, OWNER_SIGNALS)
            try:
                CHILD = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=so, stderr=se,
                                         cwd=source, env=env, start_new_session=True,
                                         preexec_fn=child_limits)
            finally:
                signal.pthread_sigmask(signal.SIG_SETMASK, old_mask)
            try:
                rc = CHILD.wait(timeout=wall)
            except subprocess.TimeoutExpired:
                timed_out = True
                for sig in (signal.SIGTERM, signal.SIGKILL):
                    try:
                        os.killpg(CHILD.pid, sig)
                        signals.append(int(sig))
                    except ProcessLookupError:
                        pass
                    try:
                        rc = CHILD.wait(timeout=5)
                        break
                    except subprocess.TimeoutExpired:
                        continue
                need(rc is not None, "child terminal state unobserved")
        except Exception as e:
            launch_error = {"type": type(e).__name__, "message": str(e)}
            if CHILD is not None and CHILD.poll() is None:
                try:
                    os.killpg(CHILD.pid, signal.SIGKILL)
                    rc = CHILD.wait(timeout=5)
                except (ProcessLookupError, subprocess.TimeoutExpired):
                    pass
        finally:
            so.flush()
            se.flush()
            os.fsync(so.fileno())
            os.fsync(se.fileno())
    elapsed = time.monotonic_ns() - start
    pid = CHILD.pid if CHILD is not None else None
    if CHILD is not None and CHILD.poll() is not None:
        CHILD = None
    outputs = {n: observe(out / n) for n in ["STDOUT.original", "STDERR.original"]}
    for n in extras:
        if (out / n).exists():
            outputs[n] = observe(out / n)
    after = sources(source)
    need(after == before, "whole source unchanged")
    for name, identity in parent_seen.items():
        need(observe(parent / name) == identity, "whole parent unchanged: " + name)
    rec = {"schema": "hepta.hia-next64.hybrid-stage-process.v1", "stage": stage,
           "argv": cmd, "pid": pid, "returncode": rc, "timed_out": timed_out,
           "launch_or_wait_error": launch_error, "elapsed_ns": elapsed, "signals": signals,
           "limits": limits, "source_before": before, "source_after": after,
           "parent": parent_seen, "outputs": outputs}
    process_pin = write(out / "PROCESS.json", rec)
    need(rc == 0 and not timed_out and launch_error is None, "stage failed: " + stage)
    need(all(n in outputs for n in extras), "all stage originals")
    return {"directory": str(out), "process": process_pin, "elapsed_ns": elapsed,
            "outputs": {n: x["pin"] for n, x in outputs.items()}}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--plan", required=True)
    p.add_argument("--review", required=True)
    a = p.parse_args()
    plan_raw, _ = read(Path(a.plan))
    review_raw, _ = read(Path(a.review))
    plan, review = json.loads(plan_raw), json.loads(review_raw)
    required_flags = {"complete_source_and_object_review", "host_abi_and_compiler_observed",
                      "bounded_stage_adaptation_reviewed", "complete_saved_chain_reviewed"}
    need(plan["schema"] == "hepta.hia-next64.hybrid-root-plan.v1"
         and review["schema"] == "hepta.hia-next64.cash-hybrid.root-review.v1"
         and plan["task"] == review["task"] == TASK and review["approved"] is True
         and type(review["flags"]) is dict and set(review["flags"]) == required_flags
         and all(review["flags"][k] is True for k in required_flags), "root admission")
    need(review["execution_plan"] == pin(plan_raw)
         and plan["source_manifest"] == review["source_manifest"] == SOURCE_PIN,
         "root plan source join")
    need(pin(read(Path(__file__).resolve())[0]) == plan["runner"], "frozen runner")
    source, output = Path(plan["source"]), Path(plan["output"])
    need(source.is_absolute() and source == source.resolve() and output.is_absolute()
         and output == output.resolve() and not output.exists()
         and source not in output.parents and output not in source.parents, "new actual namespace")
    before = sources(source)
    observed_tools = {}
    for name, item in plan["tools"].items():
        path = Path(item["path"])
        got = observe(path, 32 << 20)
        need(got["pin"] == {"bytes": item["bytes"], "sha256": item["sha256"]}, "tool identity")
        observed_tools[name] = got
    need(Path("/usr/bin/gcc").resolve() == Path(plan["tools"]["gcc"]["path"]), "gcc binding")
    need(Path(plan["python"]).resolve() == Path(plan["tools"]["python3"]["path"]), "Python binding")
    output.mkdir(mode=0o700)
    write(output / "ROOT_INPUTS.json", {"plan": pin(plan_raw), "review": pin(review_raw),
                                      "source": before, "tools": observed_tools})
    actual, errors = {}, []
    try:
        for stage, parent_stage in (("compile", None), ("native", "compile"), ("saved", "native")):
            actual[stage] = run_stage(stage, source, output / stage, before, plan,
                                      output / parent_stage if parent_stage else None)
        result_raw, _ = read(output / "saved/saved_reader/HYBRID_RESULT.json")
        result = json.loads(result_raw)
        need(result["passed"] is True and result["fixed_positive"] == 29
             and result["fixed_rejections"] == 15 and result["original_mutations_checked"] == 8
             and result["reader_native_calls"] == 0 and result["full_Gplus_HIA"] is False,
             "complete hybrid qualification")
        for name, item in plan["tools"].items():
            need(observe(Path(item["path"]), 32 << 20) == observed_tools[name], "unchanged tool")
    except Exception as e:
        errors.append({"type": type(e).__name__, "message": str(e)})
    record = {"schema": "hepta.hia-next64.hybrid-root-result.v1", "task": TASK,
              "passed": not errors and len(actual) == 3, "actual_stages": actual,
              "errors": errors, "source_manifest": SOURCE_PIN,
              "plan": pin(plan_raw), "review": pin(review_raw),
              "new_math_roots_in_reader": 0, "full_Gplus_HIA": False,
              "scope": "All neighbor choices in original C/libm cash Gplus are native HIA."}
    rp = write(output / "ROOT_RESULT.json", record)
    print(json.dumps({"passed": record["passed"], "result": rp, "errors": errors}, sort_keys=True), flush=True)
    if CHILD is not None and CHILD.poll() is None:
        close_owner(signal.SIGTERM, None)
    return 0 if record["passed"] else 1


if __name__ == "__main__":
    os.umask(0o077)
    # Keep the owner's soft limits small, while permitting child-specific hard limits.
    resource.setrlimit(resource.RLIMIT_CPU, (30, 130))
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 1 << 30))
    resource.setrlimit(resource.RLIMIT_FSIZE, (16 << 20, 16 << 20))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    for sig in OWNER_SIGNALS:
        signal.signal(sig, close_owner)
    signal.setitimer(signal.ITIMER_REAL, 330)
    try:
        sys.exit(main())
    finally:
        # Even failed final preservation must not leave an unobserved child running.
        if CHILD is not None and CHILD.poll() is None:
            close_owner(signal.SIGTERM, None)
