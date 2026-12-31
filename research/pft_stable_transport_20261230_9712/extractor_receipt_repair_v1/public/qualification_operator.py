"""One bounded stdlib failure-path qualification; no scientific retry."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

WALL_SECONDS = 30
BOOTSTRAP = '''import os,resource,runpy,sys
def lower(kind,soft,hard):
 a,b=resource.getrlimit(kind)
 cap=lambda old,new:new if old==resource.RLIM_INFINITY else min(old,new)
 hard=cap(b,hard);resource.setrlimit(kind,(min(cap(a,soft),hard),hard))
lower(resource.RLIMIT_CPU,15,20)
lower(resource.RLIMIT_AS,512<<20,512<<20)
lower(resource.RLIMIT_FSIZE,2<<20,2<<20)
lower(resource.RLIMIT_NOFILE,128,128)
lower(resource.RLIMIT_CORE,0,0)
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
if os.nice(0)<15:os.nice(15-os.nice(0))
sys.argv=sys.argv[1:]
runpy.run_path(sys.argv[0],run_name='__main__')
'''


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def read(path, record, stage, cap=2<<20):
    observed = record.setdefault("file_io", {}).setdefault(stage, {"attempted": 0, "completed": 0, "bytes_read": 0})
    observed["attempted"] += 1
    with Path(path).open("rb") as stream:
        raw = stream.read(cap+1)
    observed["bytes_read"] += len(raw)
    require(len(raw) <= cap, "Operator read cap exceeded")
    observed["completed"] += 1
    return raw


def snapshot(root, roster, record, stage):
    observed = {}
    for name, expected in roster.items():
        relative = Path(name)
        require(not relative.is_absolute() and ".." not in relative.parts, "Invalid source-relative path")
        observed[name] = identity(read(root/relative, record, stage))
        require(observed[name] == expected, "Frozen source identity differs: "+name)
    return observed


def main(args):
    started, self_cpu = time.monotonic(), time.process_time()
    root = Path(__file__).resolve().parent
    output = Path(args.out).resolve()
    record = {"schema": "pft.extractor-receipt-repair.operator.v1", "status": "STARTING",
              "qualification_attempts": 0, "automatic_retry": False, "launch_attempted": False,
              "process_started": False, "child_terminal_received": False, "child_exit_code": None,
              "terminal_unknown": False, "errors": [], "artifact_errors": [],
              "wall_limit_seconds": WALL_SECONDS, "cleanup_seconds": 5,
              "actual_model_or_fetch_or_cloud_calls": 0, "old_qualifications_run": 0,
              "HOME_overridden": False}
    process, helper, freeze, result = None, None, None, None
    created, invocation_started = False, None
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    try:
        output.mkdir(exist_ok=False)
        created = True
        freeze_raw = read(args.freeze, record, "freeze", 65536)
        require(identity(freeze_raw)["sha256"] == args.freeze_sha256, "Freeze SHA differs")
        freeze = json.loads(freeze_raw)
        record["freeze"] = identity(freeze_raw)
        record["source_before"] = snapshot(root, freeze["files"], record, "source_before")
        executable = Path(sys.executable).resolve()
        require(str(executable) == freeze["interpreter"]["path"], "Interpreter path differs")
        executable_identity = identity(read(executable, record, "interpreter", 32<<20))
        require(executable_identity == freeze["interpreter"]["identity"], "Interpreter binary differs")
        record["interpreter"] = {"path": str(executable), "version": sys.version,
                                 "identity": executable_identity}
        helper_path = root/"wire_process_cleanup_v2.py"
        require(identity(read(helper_path, record, "helper", 65536)) == {
            "bytes": 5292, "sha256": "68fb08f90bb11ba305aaaa8fdbe5a97405c7e351a927f03cb706cb5b55dcf8c2"},
            "Owned-child cleanup helper differs")
        spec = importlib.util.spec_from_file_location("frozen_cleanup", helper_path)
        helper = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(helper)
        child_output = output/"controls"
        child_output.mkdir()
        with (output/"STDOUT.private.txt").open("xb") as stdout, (output/"STDERR.private.txt").open("xb") as stderr:
            record["qualification_attempts"] = 1
            record["launch_attempted"] = True
            invocation_started = time.monotonic()
            process = subprocess.Popen([sys.executable, "-I", "-B", "-S", "-c", BOOTSTRAP,
                                        str(root/"qualify_receipt_repair.py"),
                                        str(root/"extract_features.py"), str(child_output)],
                                       cwd=root, env=os.environ.copy(), stdout=stdout, stderr=stderr,
                                       start_new_session=True)
            record["process_started"] = True
            while True:
                waited = os.wait4(process.pid, os.WNOHANG)
                if helper.observe_terminal(process, record, waited, "normal_wait"):
                    break
                if time.monotonic()-invocation_started >= WALL_SECONDS:
                    raise TimeoutError("Qualification wall limit")
                time.sleep(0.02)
    except BaseException as error:
        record["errors"].append({"type": type(error).__name__, "message": str(error)[:2048]})
    finally:
        if helper is not None:
            helper.cleanup_child(process, record)
            elapsed = 0.0 if invocation_started is None else time.monotonic()-invocation_started
            helper.finalize_cost(process, record, before, resource.getrusage(resource.RUSAGE_CHILDREN), elapsed)
        else:
            record["cleanup_attempted"] = False
        if record["launch_attempted"] and not record["process_started"]:
            record.update(terminal_unknown=True, complete_child_cost_available=False,
                          whole_child_tree_cpu_seconds=None, waited_process_peak_rss_kib=None)
        record["invocation_wall_scope"] = "Immediately before owned Popen through terminal observation and bounded cleanup; includes launch overhead"
        inventory = {}
        if created:
            for name, cap in (("STDOUT.private.txt", 2<<20), ("STDERR.private.txt", 2<<20),
                              ("controls/QUALIFICATION_RESULT.json", 256<<10)):
                try:
                    path = output/name
                    if path.exists():
                        raw = read(path, record, "artifact_inventory", cap)
                        inventory[name] = identity(raw)
                        if name.endswith("QUALIFICATION_RESULT.json"):
                            result = json.loads(raw)
                except BaseException as error:
                    record["artifact_errors"].append({"path": name, "type": type(error).__name__})
        record["artifacts"] = inventory
        try:
            record["source_after"] = snapshot(root, freeze["files"], record, "source_after") if freeze is not None else {}
            record["source_unchanged"] = freeze is not None and record["source_before"] == record["source_after"]
        except BaseException as error:
            record["source_unchanged"] = False
            record["errors"].append({"type": type(error).__name__, "stage": "source_after"})
        if result is not None:
            record["qualification_summary"] = {k: result[k] for k in ("passed", "case_count", "assertions", "scope",
                "fixture_counters_are_not_model_calls", "real_environment_metadata_admission_executed", "main_terminal_control_preflight_stub")}
        planned = freeze["case_names"] if freeze is not None else []
        actual = [case["name"] for case in result.get("cases", [])] if result is not None else []
        passed = (record["child_terminal_received"] and record["child_exit_code"] == 0
                  and not record["terminal_unknown"] and not record["errors"] and not record["artifact_errors"]
                  and record.get("source_unchanged") and result is not None and result.get("passed") is True
                  and len(actual) == len(planned) == 22 and actual == planned)
        record["status"] = "COMPLETED_PASSED" if passed else "FAILED_OR_INCOMPLETE"
        record["operator_self_cost_before_receipt"] = {"cpu_seconds": time.process_time()-self_cpu,
            "wall_seconds": time.monotonic()-started, "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
        record["scope"] = "One new stdlib fault qualification; no model, scientific import, original suite, cloud task or production write"
        raw = (json.dumps(record, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()
        try:
            require(created, "Output directory was not created by this invocation")
            with (output/"OPERATOR.private.json").open("xb") as stream:
                require(stream.write(raw) == len(raw), "Short operator receipt write")
        except BaseException as error:
            record["status"] = "FAILED_OR_INCOMPLETE"
            record["receipt_write_error"] = type(error).__name__
            raw = (json.dumps(record, sort_keys=True, allow_nan=False)+"\n").encode()
        print(raw.decode(), end="", flush=True)
    return 0 if record["status"] == "COMPLETED_PASSED" else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("out", "freeze", "freeze-sha256"):
        parser.add_argument("--"+name, required=True)
    raise SystemExit(main(parser.parse_args()))
