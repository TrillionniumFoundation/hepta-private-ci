"""One bounded owned qualification; no automatic science retries."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time
import traceback

def identity(path):
    data = Path(path).read_bytes()
    return dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())

def write(path, value):
    Path(path).write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False)+"\n")

def main(a):
    source = Path(__file__).resolve().parent
    output = Path(a.output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    start = time.monotonic_ns()
    report = dict(passed=False, publication=a.publication, automatic_retry=False)
    owner = None
    before = {}
    try:
        if sys.flags.optimize or identity(source/"SOURCE_FREEZE.json")["sha256"] != a.freeze_sha256:
            raise ValueError("assertions and exact freeze required")
        freeze = json.loads((source/"SOURCE_FREEZE.json").read_text())
        before = {k: identity(source/k) for k in freeze["sources"]}
        if before != freeze["sources"]:
            raise ValueError("source identity mismatch")
        bindings = json.loads((source/"SOURCE_BINDINGS.json").read_text())
        if identity(sys.executable) != bindings["python_binary"]:
            raise ValueError("Python identity mismatch")
        sys.path.insert(0, str(source))
        from ownership import Owner
        with (output/"OWNERSHIP.jsonl").open("x") as journal:
            def emit(row):
                journal.write(json.dumps(row, sort_keys=True)+"\n")
                journal.flush()
            owner = Owner(emit)
            with (output/"stdout.log").open("xb") as out, (output/"stderr.log").open("xb") as err:
                owner.prepare()
                command = [sys.executable, "-I", "-B", str(source/"qualify.py"),
                           "--upstream", a.upstream, "--output", str(output/"science"),
                           "--publication", a.publication, "--freeze-sha256", a.freeze_sha256]
                try:
                    owner.launch(command, out, err)
                    report["timed_out"] = owner.wait_leader(300)
                finally:
                    if owner.process is not None and not owner.reaped:
                        owner.terminate_group_once()
                        report["child_exit_code"] = owner.reap_leader()
                        report["adopted"] = owner.drain_adopted()
        science_path = output/"science/RESULT.json"
        report["science_passed"] = science_path.exists() and json.loads(science_path.read_text()).get("passed") is True
        report["passed"] = (not report.get("timed_out", True) and report.get("child_exit_code") == 0
                            and report.get("adopted", {}).get("complete") is True and report["science_passed"])
    except BaseException as error:
        report.update(error_type=type(error).__name__, error=str(error), traceback=traceback.format_exc())
    finally:
        after = {k: identity(source/k) for k in before}
        report.update(source_unchanged=bool(before) and before == after,
                      source_before=before, source_after=after, elapsed_ns=time.monotonic_ns()-start)
        report["passed"] = report["passed"] and report["source_unchanged"]
        write(output/"EXECUTION.json", report)
        write(output/"ARTIFACTS.json", {str(p.relative_to(output)): identity(p) for p in sorted(output.rglob("*")) if p.is_file() and p.name != "ARTIFACTS.json"})
    print(json.dumps({k: report.get(k) for k in ("passed", "child_exit_code", "timed_out", "elapsed_ns")}))
    return 0 if report["passed"] else 1

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("upstream", "output", "publication", "freeze-sha256"):
        parser.add_argument("--"+name, required=True)
    sys.exit(main(parser.parse_args()))
