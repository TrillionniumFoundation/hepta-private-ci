"""Bounded owner of one frozen recursive-control reference gate; stdlib only."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import signal
import subprocess
import sys
import time
import traceback

START = time.monotonic()
WALL, CLEANUP = 10.0, 2.0
RSS_LIMIT, TOTAL_LIMIT = 256*1024*1024, 2*1024*1024
JSON_LIMIT, LOG_LIMIT = 64*1024, 64*1024
PINS = {
    "recursive_control_reference.py": ("abaa899a0e42b568e3c0e8c27669eb43ce17fae5", 6196),
    "verify_recursive_control.py": ("dd0176f4c01bcfa42ea6a0451959406af169eb00", 16251),
    "PROTOCOL_ZH.md": ("48f9ab65bfaf7b5313f1cf905e03428b09765c78", 6703),
}
GROUPS = ["exact_tree_and_adjoint", "independent_differences",
          "wrong_adjoint_and_one_proposal", "global_ce_comparator",
          "domain_and_extension"]
ENTRY = """import hashlib,sys
p=sys.argv[1]; expected=sys.argv[2]
with open(p,'rb') as f: raw=f.read(65537)
actual=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\\0'+raw).hexdigest()
if len(raw)>65536 or actual!=expected: raise SystemExit('runner snapshot pin differs')
sys.argv=[p]+sys.argv[3:]
exec(compile(raw,p,'exec'),{'__name__':'__main__','__file__':p})
"""


def need(value, message):
    if not value:
        raise RuntimeError(message)


def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(),
                git_blob=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest())


def raw_source(path, pin=None):
    need(path.is_file() and not path.is_symlink(), "ordinary input required")
    raw = path.read_bytes()
    need(len(raw) <= 64*1024, "input exceeds64KiB")
    if pin:
        need(identity(raw)["git_blob"] == pin[0] and len(raw) == pin[1], "source pin differs")
    return raw


def write_json(path, value):
    raw = (json.dumps(value, indent=2, sort_keys=True, allow_nan=False)+"\n").encode()
    need(len(raw) <= JSON_LIMIT, "final JSON exceeds64KiB")
    path.write_bytes(raw)


def profile():
    need(sys.platform == "darwin" and sys.version_info[:3] == (3, 9, 6),
         "frozen ordinary macOS CPython3.9.6 profile required")
    need(sys.flags.isolated == 1 and sys.flags.optimize == 0 and sys.dont_write_bytecode,
         "require -I -B and optimize0")
    os.setpriority(os.PRIO_PROCESS, 0, 15)
    need(os.getpriority(os.PRIO_PROCESS, 0) == 15, "nice15 not observed")


def usage(r):
    return dict(cpu_seconds=r.ru_utime+r.ru_stime, peak_rss_bytes=r.ru_maxrss)


def group_exists(pgid):
    try:
        os.killpg(pgid, 0)
        return True
    except ProcessLookupError:
        return False


def inventory(root):
    files, total = {}, 0
    for base, dirs, names in os.walk(root):
        for name in dirs:
            need(not (Path(base)/name).is_symlink(), "output symlink directory")
        for name in names:
            path = Path(base)/name
            need(path.is_file() and not path.is_symlink(), "output nonordinary file")
            need(path.stat().st_size <= TOTAL_LIMIT, "output member exceeds envelope")
            raw = path.read_bytes()
            files[path.relative_to(root).as_posix()] = identity(raw)
            total += len(raw)
            need(len(files) <= 32 and total <= TOTAL_LIMIT, "output envelope exceeded")
    return files, total


def child(args):
    profile()
    resource.setrlimit(resource.RLIMIT_CPU, (5, 6))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    need(0 < args.remaining_seconds <= 8, "child duration invalid")
    snapshot = args.source_root
    source = {name: raw_source(snapshot/name, pin) for name, pin in PINS.items()}
    limits = dict(schema="hepta.recursive-control-child-start.v1",
        python=sys.version, platform=platform.platform(), isolated=sys.flags.isolated,
        optimize=sys.flags.optimize, nice=os.getpriority(os.PRIO_PROCESS, 0),
        cpu=list(resource.getrlimit(resource.RLIMIT_CPU)),
        core=list(resource.getrlimit(resource.RLIMIT_CORE)),
        as_inherited=list(resource.getrlimit(resource.RLIMIT_AS)),
        rss_scope="observed peak only; no hard RSS or affinity claim",
        clock_scope="child-local start plus remaining duration", remaining_seconds=args.remaining_seconds)
    write_json(args.output/"actual_child_started.json", limits)
    remaining = args.remaining_seconds-(time.monotonic()-START)
    need(0 < remaining <= 8, "child setup exhausted its duration")
    p = snapshot/"verify_recursive_control.py"
    sys.argv = [str(p), "--core", str(snapshot/"recursive_control_reference.py"),
                "--output", str(args.output/"results"),
                "--remaining-seconds", str(remaining)]
    exec(compile(source[p.name], str(p), "exec"), {"__name__": "__main__", "__file__": str(p)})


def validate(report):
    need(report["complete"] is True and report["model_training"] is False
         and report["stochastic_samples"] == 0, "child result scope/complete differs")
    need(report["source_before"] == report["source_after"], "child source changed")
    for key, name in (("core", "recursive_control_reference.py"), ("verifier", "verify_recursive_control.py")):
        got = report["source_before"][key]
        need((got["git_blob"], got["bytes"]) == PINS[name], "child source identity mismatch")
    groups = report["groups"]
    need([g["name"] for g in groups] == GROUPS and all(g["passed"] is True for g in groups),
         "fixed groups incomplete")
    need(groups[0]["result"]["policies"] == 4 and groups[0]["result"]["histories"] == 64
         and groups[0]["result"]["derivative_equalities"] == 28, "tree count differs")
    need(groups[1]["result"]["exact_coordinates"] == 7 and groups[1]["result"]["exact_steps"] == 2
         and groups[1]["result"]["logit_comparisons"] == 12, "derivative cohort differs")
    need(groups[2]["result"]["adopted"] is False
         and groups[2]["result"]["selected_between_proposals"] is False, "adoption scope differs")
    need(groups[3]["result"]["eta"] == 1 and groups[3]["result"]["profiles"] == 4, "CE cohort differs")
    need(groups[4]["result"]["extension_points"] == 5
         and len(groups[4]["result"]["rejections"]) == 12, "domain cohort differs")


def parent(args):
    deadline = START+WALL
    source_root, output = args.source_root, args.output
    need(source_root.is_absolute() and source_root.resolve() == source_root,
         "canonical absolute source root required")
    need(output.is_absolute() and output.resolve() == output and not output.exists(),
         "create-only canonical output required")
    need(source_root != output and source_root not in output.parents
         and output not in source_root.parents, "source/output must be disjoint")
    output.mkdir(mode=0o700)
    report = dict(schema="hepta.recursive-control-runner.v1", passed=False,
                  launch_attempts=0, child_launches_with_pid=0, timed_out=False,
                  resource_scope="Mac peak-RSS observation, no hard RSS/affinity guarantee",
                  limits=dict(parent_wall_seconds=WALL, child_cpu=[5, 6],
                      child_duration_max_seconds=8, cleanup_seconds=CLEANUP,
                      parent_plus_child_peak_rss_bytes=RSS_LIMIT,
                      input_plus_output_bytes=TOTAL_LIMIT))
    originals, input_bytes = {}, 0
    proc, reaped, child_usage, returncode = None, False, None, None
    stdout = stderr = None
    try:
        profile()
        own = Path(__file__).resolve()
        need(own == source_root/"bounded_runner.py", "runner outside admitted source root")
        need(set(p.name for p in source_root.iterdir()) == set(PINS)|{"bounded_runner.py"},
             "source directory must contain exactly four frozen inputs")
        originals = {name: raw_source(source_root/name, pin) for name, pin in PINS.items()}
        originals[own.name] = raw_source(own)
        input_bytes = sum(len(raw) for raw in originals.values())
        need(input_bytes <= 256*1024, "input envelope exceeded")
        report["source_before"] = {name: identity(raw) for name, raw in originals.items()}
        snapshot = output/"source_snapshot"
        snapshot.mkdir(mode=0o700)
        for name, raw in originals.items():
            with (snapshot/name).open("xb") as stream:
                stream.write(raw)
            need((snapshot/name).read_bytes() == raw, "snapshot differs")
        duration = min(8.0, deadline-time.monotonic()-1.0)
        need(duration > 0, "no child duration remains")
        stdout, stderr = (output/"child.stdout.txt").open("xb"), (output/"child.stderr.txt").open("xb")
        command = [sys.executable, "-I", "-B", "-c", ENTRY,
                   str(snapshot/"bounded_runner.py"), report["source_before"]["bounded_runner.py"]["git_blob"],
                   "--child", "--source-root", str(snapshot), "--output", str(output),
                   "--remaining-seconds", str(duration)]
        launched = time.monotonic()
        child_stop = launched+duration
        report.update(launch_attempts=1, child_relative_duration_seconds=duration,
                      command_without_source_bytes=command[:4]+["<pinned same-byte launcher>"]+command[5:])
        proc = subprocess.Popen(command, stdout=stdout, stderr=stderr, start_new_session=True)
        report.update(child_launches_with_pid=1, child_pid=proc.pid)
        while True:
            pid, status, found_usage = os.wait4(proc.pid, os.WNOHANG)
            now = time.monotonic()
            if pid:
                reaped, child_usage = True, found_usage
                returncode = os.waitstatus_to_exitcode(status)
                proc.returncode = returncode
                report["child_elapsed_observed_seconds"] = now-launched
                if now > child_stop or now > deadline:
                    report["timed_out"] = True
                    raise TimeoutError("completed child observed after fixed deadline")
                break
            if now > child_stop or now > deadline:
                report["timed_out"] = True
                raise TimeoutError("owned child exceeded relative/parent deadline")
            need(os.fstat(stdout.fileno()).st_size <= LOG_LIMIT
                 and os.fstat(stderr.fileno()).st_size <= LOG_LIMIT, "log cap exceeded")
            time.sleep(min(0.01, max(0.001, min(child_stop, deadline)-now)))
        need(returncode == 0, "child exited nonzero")
        need(not group_exists(proc.pid), "descendants remained after leader exit")
        limits = json.loads((output/"actual_child_started.json").read_bytes())
        need(limits["cpu"] == [5, 6] and limits["core"] == [0, 0]
             and limits["nice"] == 15 and limits["isolated"] == 1 and limits["optimize"] == 0,
             "actual child limits differ")
        child_report_raw = (output/"results/verification.json").read_bytes()
        need(len(child_report_raw) <= 1024*1024, "child report exceeds1MiB")
        child_report = json.loads(child_report_raw)
        validate(child_report)
        report.update(passed=True, actual_child_limits=limits,
                      verification=identity(child_report_raw), groups=GROUPS)
    except Exception:
        report.update(passed=False, failure=traceback.format_exc())
    finally:
        cleanup_start = time.monotonic()
        cleanup_end = cleanup_start+CLEANUP
        try:
            if proc is not None:
                if group_exists(proc.pid):
                    report["passed"] = False
                    report["group_needed_kill"] = True
                    os.killpg(proc.pid, signal.SIGKILL)
                while True:
                    if not reaped:
                        pid, status, found_usage = os.wait4(proc.pid, os.WNOHANG)
                        if pid:
                            reaped, child_usage = True, found_usage
                            returncode = os.waitstatus_to_exitcode(status)
                            proc.returncode = returncode
                    absent = not group_exists(proc.pid)
                    if reaped and absent:
                        break
                    need(time.monotonic() < cleanup_end, "cleanup failed to reap/close group")
                    time.sleep(min(0.01, max(0.001, cleanup_end-time.monotonic())))
                report.update(group_absent=absent, reaped=reaped)
            else:
                report.update(group_absent=None, reaped=False)
            report["cleanup_elapsed_seconds"] = time.monotonic()-cleanup_start
            need(report["cleanup_elapsed_seconds"] <= CLEANUP, "cleanup observed beyond2s")
            for label, stream in (("stdout", stdout), ("stderr", stderr)):
                if stream is not None:
                    report[label+"_bytes"] = os.fstat(stream.fileno()).st_size
                    need(report[label+"_bytes"] <= LOG_LIMIT, "final log cap exceeded")
        except Exception:
            report.update(passed=False, cleanup_or_log_failure=traceback.format_exc())
        finally:
            if stdout is not None:
                stdout.close()
            if stderr is not None:
                stderr.close()
        report["child_returncode"] = returncode
        report["child_usage"] = None if child_usage is None else usage(child_usage)
        report["parent_usage"] = usage(resource.getrusage(resource.RUSAGE_SELF))

        try:
            need(originals, "sources were not admitted")
            need(all(raw_source(source_root/name) == raw
                     and (output/"source_snapshot"/name).read_bytes() == raw
                     for name, raw in originals.items()), "source/snapshot changed")
            report["source_after"] = {name: identity(raw_source(source_root/name)) for name in originals}
            peak = report["parent_usage"]["peak_rss_bytes"]+(0 if child_usage is None else child_usage.ru_maxrss)
            report["parent_plus_child_peak_rss_bytes"] = peak
            need(peak <= RSS_LIMIT, "observed aggregate peak RSS exceeds256MiB")
            files, total = inventory(output)
            need(input_bytes+total <= TOTAL_LIMIT-2*JSON_LIMIT, "final publication reservation exhausted")
            write_json(output/"artifact_inventory.json", dict(
                schema="hepta.recursive-control-artifact-inventory.v1",
                files=files, owned_output_bytes_before_two_final_json=total,
                original_input_bytes=input_bytes, final_json_reserved_bytes=2*JSON_LIMIT))
            report["inventory"] = identity((output/"artifact_inventory.json").read_bytes())
        except Exception:
            report.update(passed=False, finalization_failure=traceback.format_exc())
        report["parent_usage"] = usage(resource.getrusage(resource.RUSAGE_SELF))
        peak = report["parent_usage"]["peak_rss_bytes"]+(0 if child_usage is None else child_usage.ru_maxrss)
        report["parent_plus_child_peak_rss_bytes"] = peak
        if peak > RSS_LIMIT:
            report.update(passed=False, observed_rss_limit_exceeded=True)
        report["resource_observation_stage"] = "after source verification/inventory, before final receipt"
        report["parent_elapsed_before_receipt_seconds"] = time.monotonic()-START
        if time.monotonic() > deadline:
            report.update(passed=False, parent_deadline_exceeded=True)
        write_json(output/"runner_receipt.json", report)
        try:
            _, total = inventory(output)
            need(input_bytes+total <= TOTAL_LIMIT, "final input/output envelope exceeded")
            need(time.monotonic() <= deadline, "parent deadline exceeded after receipt")
        except Exception:
            report.update(passed=False, final_publication_failure=traceback.format_exc())
            write_json(output/"runner_receipt.json", report)
    print(json.dumps(dict(passed=report["passed"], child_returncode=returncode,
                          output=str(output)), sort_keys=True), flush=True)
    if time.monotonic() > deadline:
        report.update(passed=False, parent_deadline_exceeded_after_stdout=True)
        write_json(output/"runner_receipt.json", report)
    return 0 if report["passed"] else 4


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--child", action="store_true")
    parser.add_argument("--remaining-seconds", type=float, default=8.0)
    args = parser.parse_args()
    return child(args) if args.child else parent(args)


if __name__ == "__main__":
    raise SystemExit(main())
