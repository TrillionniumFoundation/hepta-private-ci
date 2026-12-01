"""New public-only four-control launcher; no private inputs or scientific job."""
import ast
import base64
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def save(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with Path(path).open("xb") as f:
        if f.write(raw) != len(raw):
            raise IOError("short public-control receipt")
        f.flush()
        os.fsync(f.fileno())
    return pin(raw)


def main():
    started, cpu = time.monotonic(), time.process_time()
    plan_raw = (HERE / "PUBLIC_CONTROL_PLAN.json").read_bytes()
    plan = json.loads(plan_raw)
    if plan["status"] != "FROZEN_FOR_ONE_NEW_PUBLIC_FOUR_CONTROL_RUN":
        raise ValueError("DRAFT public controls have no execution authorization")
    output = HERE / "public_control_output"
    output.mkdir(mode=0o700, exist_ok=False)
    report = dict(schema="hepta-fresh5-public-four-control-external-v1",
                  status="STARTING", plan=pin(plan_raw), private_inputs=False,
                  science_calls=0, original_controls_repeated=False,
                  numeric_or_provider_qualification=False,
                  child_started=False, child_reaped=False, child_cost_complete=False,
                  known_single_child_source_contract=True,
                  execution_retry_authorized=False, cleanup_certain=False)
    child, handle, waited = None, None, None
    error = None
    try:
        if sys.version_info[:2] != (3, 12) or importlib.metadata.version("numpy") != "2.3.5":
            raise ValueError("declared public interface dependency versions")
        report["dependency_versions"] = dict(python=sys.version, numpy=importlib.metadata.version("numpy"))
        sources = {}
        for name, expected in plan["source_files"].items():
            path = HERE / name
            raw = path.read_bytes()
            if path.is_symlink() or pin(raw) != expected:
                raise ValueError("public source changed: " + name)
            ast.parse(raw, filename=name)
            sources[name] = expected
        if pin((HERE / "METHOD_PROTOCOL.DRAFT.json").read_bytes()) != plan["method_draft"]:
            raise ValueError("fixed primary DRAFT identity")
        # No scientific run module is imported. The public test uses literal
        # callback arrays and actual journaling/controller/guard interfaces.
        save(output / "SOURCE_ADMISSION.json",
             dict(status="COMPLETE", sources=sources, private_input_paths=0))
        fixtures = output / "fixtures"
        fixtures.mkdir()
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONHASHSEED="0",
                   OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1",
                   MKL_NUM_THREADS="1", NUMEXPR_NUM_THREADS="1",
                   FRESH5_PUBLIC_CONTROL_ROOT=str(fixtures.resolve()))

        def limits():
            resource.setrlimit(resource.RLIMIT_CPU, (30, 35))
            resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))
            resource.setrlimit(resource.RLIMIT_FSIZE, (32 << 20, 32 << 20))

        with (output / "STDOUT.log").open("xb") as out, \
             (output / "STDERR.log").open("xb") as err:
            report["launch_attempted"] = True
            child = subprocess.Popen([sys.executable, "-B", str(HERE / "test_fresh5.py")],
                                     stdin=subprocess.DEVNULL, stdout=out, stderr=err,
                                     cwd=HERE, env=env, close_fds=True, preexec_fn=limits)
            report.update(child_started=True, pid=child.pid)
            try:
                handle = os.pidfd_open(child.pid)
            except BaseException as exc:
                report["pidfd_error"] = dict(type=type(exc).__name__, message=str(exc)[:512])
                # No wait/reap has occurred, so this still-owned child's PID
                # cannot have been recycled. No further process is started.
                os.kill(child.pid, signal.SIGKILL)
                report["initial_owned_pid_kill"] = True
            deadline = time.monotonic() + (90 if handle is not None else 5)
            while True:
                got = os.wait4(child.pid, os.WNOHANG)
                if got[0]:
                    waited = got
                    break
                if time.monotonic() >= deadline:
                    if handle is None:
                        raise TimeoutError("owned child not reaped after initial cleanup")
                    report["timed_out"] = True
                    signal.pidfd_send_signal(handle, signal.SIGKILL)
                    cleanup_end = time.monotonic() + 5
                    while time.monotonic() < cleanup_end:
                        got = os.wait4(child.pid, os.WNOHANG)
                        if got[0]:
                            waited = got
                            break
                        time.sleep(0.01)
                    if waited is None:
                        raise TimeoutError("public control cleanup remains unknown")
                    break
                time.sleep(0.01)
            pid, status, usage = waited
            if pid != child.pid:
                raise RuntimeError("one original child wait4 identity")
            child.returncode = os.waitstatus_to_exitcode(status)
            report.update(child_reaped=True, child_cost_complete=True,
                          exit_code=child.returncode,
                          waited_cpu_seconds=usage.ru_utime + usage.ru_stime)
            for stream in (out, err):
                stream.flush()
                os.fsync(stream.fileno())
        # The frozen test has no subprocess/fork path. A caller with other
        # children or any unexpected live/waitable child cannot publish.
        try:
            remaining = os.waitid(os.P_ALL, 0, os.WEXITED | os.WNOHANG | os.WNOWAIT)
        except ChildProcessError:
            report["cleanup_certain"] = True
        else:
            report["remaining_child_observed"] = remaining is not None
            raise RuntimeError("only ECHILD closes the public single-child gate")
        report["streams"] = {name: pin((output / name).read_bytes())
                             for name in ("STDOUT.log", "STDERR.log")}
        if child.returncode != 0 or report.get("timed_out") or "pidfd_error" in report:
            raise RuntimeError("original public control attempt failed")
        result_raw = (output / "CONTROL_RESULT.json").read_bytes()
        result = json.loads(result_raw)
        if (result["status"] != "PASS" or result["tests_run"] != 4
                or result["controls"] != plan["controls"]
                or result["failures"] != 0 or result["errors"] != 0):
            raise ValueError("all four original new controls must return PASS")
        if any(result["counts"][key] != 0 for key in plan["zero_real_work_counters"]):
            raise ValueError("public interfaces called forbidden scientific work")
        report["control_result"] = pin(result_raw)
        if report["waited_cpu_seconds"] > 30 or time.monotonic() - started > 100:
            raise TimeoutError("public complete cost gate")
        report["status"] = "PASS"
    except BaseException as exc:
        error = dict(type=type(exc).__name__, message=str(exc)[:1024])
        report["status"] = "FAILED_OR_UNKNOWN"
    finally:
        if handle is not None:
            os.close(handle)
        report.update(error=error, observer_cpu_before_final=time.process_time() - cpu,
                      wall_before_final=time.monotonic() - started,
                      final_receipt_and_exit_excluded_from_observer_cpu=True)
        save(output / "EXTERNAL_WAIT.json", report)
        # Only an actually reaped child plus ECHILD authorizes the complete
        # directory artifact. UNKNOWN emits this small receipt to console.
        if report["cleanup_certain"]:
            save(output / "SAFE_TO_PACKAGE.json", dict(safe=True, child_reaped=True,
                 source_contract="One public test child; no other process creation",
                 original_controls_repeated=False))
        print(json.dumps(report, sort_keys=True, allow_nan=False), flush=True)
        for name in ("STDOUT.log", "STDERR.log"):
            if report["cleanup_certain"] and (output / name).exists():
                raw = (output / name).read_bytes()
                if len(raw) <= 262144:
                    print(json.dumps(dict(original_stream=name, pin=pin(raw),
                          full_base64=base64.b64encode(raw).decode()), sort_keys=True), flush=True)
    raise SystemExit(0 if report["status"] == "PASS" else 1)


if __name__ == "__main__":
    main()
