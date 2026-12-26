"""Run the four frozen process controls once; never load or run a model."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def check(condition, message):
    if not condition:
        raise ValueError(message)


def original_identity_absent(marker):
    path = Path("/proc") / str(marker["proc_visible_pid"]) / "stat"
    try:
        raw = path.read_text()
    except FileNotFoundError:
        return dict(original_identity_absent=True, proc_pid_absent=True)
    ticks = int(raw.rsplit(")",1)[1].split()[19])
    return dict(original_identity_absent=ticks != marker["proc_start_ticks"],
                proc_pid_absent=False)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    manifest = json.loads((HERE/"SOURCE_MANIFEST.json").read_bytes())
    for name, want in manifest["files"].items():
        raw = (HERE/name).read_bytes()
        check(len(raw) == want["bytes"] and sha(raw) == want["sha256"], "frozen source "+name)
    args.output.mkdir(exist_ok=False)
    supervisor = HERE/"supervise_command_v3.py"
    fixture = HERE/"supervisor_fixture_v3.py"
    definitions = [
        ("normal", [sys.executable, "-B", "-c", "pass"], 0),
        ("nonzero", [sys.executable, "-B", "-c", "import sys;sys.exit(7)"], 125),
        ("new_session_timeout", [sys.executable, "-B", str(fixture), "timeout"], 124),
        ("normal_leak", [sys.executable, "-B", str(fixture), "leak"], 125)]
    records = []
    for name, command, expected_exit in definitions:
        report = args.output/(name+".json")
        marker_path = args.output/(name+"_descendant.json")
        if name in ("new_session_timeout", "normal_leak"):
            command += ["--marker", str(marker_path.resolve())]
        argv = [sys.executable, "-B", str(supervisor), "--timeout", "2",
                "--report", str(report.resolve()), "--", *command]
        outcome = dict(name=name, expected_supervisor_exit=expected_exit, passed=False)
        began = time.perf_counter()
        try:
            with (args.output/(name+".stdout")).open("xb") as stdout, (args.output/(name+".stderr")).open("xb") as stderr:
                done = subprocess.run(argv, stdout=stdout, stderr=stderr, timeout=9,
                                      start_new_session=True, check=False)
            outcome["actual_supervisor_exit"] = done.returncode
            check(done.returncode == expected_exit, "supervisor exit")
            record = json.loads(report.read_bytes())
            check(record["subreaper_verified"] and record["proc_view_verified"], "preflight")
            check(record["cleanup_confirmed_no_children"] and record.get("cleanup_echild_api") == "waitpid",
                  "final ECHILD confirmation")
            check("failure" not in record and "cleanup_failure" not in record, "supervisor failure")
            if name == "normal":
                check(record["complete"] and record["command_exit_code"] == 0
                      and not record["forced_child_pids"], "normal control")
            elif name == "nonzero":
                check(not record["complete"] and record["command_exit_code"] == 7
                      and not record["timed_out"], "nonzero preserved")
            else:
                marker = json.loads(marker_path.read_bytes())
                check(marker["command_pid"] == record["command_pid"], "owned command marker")
                check(marker["parent_pid"] == record["command_pid"], "descendant original parent")
                check(marker["pgid"] == marker["sid"] == marker["pid"]
                      and marker["pgid"] != marker["command_pgid"], "separate session")
                mapped = [x for x in record["mapped_children"] if x["pid"] == marker["pid"]]
                check(any(x["proc_visible_pid"] == marker["proc_visible_pid"] for x in mapped),
                      "adopted child mapping")
                check(marker["pid"] in record["forced_child_pids"], "descendant actually signaled")
                check(any(x["pid"] == marker["pid"] and x["exit_code"] == -9 for x in record["reaped"]),
                      "descendant actually reaped after SIGKILL")
                gone = original_identity_absent(marker)
                check(gone["original_identity_absent"], "original descendant still exists")
                outcome.update(descendant_pid=marker["pid"], descendant_proc_visible_pid=marker["proc_visible_pid"],
                               separate_session=True, adopted_signaled_reaped=True, **gone)
                if name == "new_session_timeout":
                    check(record["timed_out"] and not record["complete"], "timeout classification")
                else:
                    check(record["command_exit_code"] == 0 and not record["timed_out"]
                          and record["unexpected_live_descendants_after_command_exit"]
                          and not record["complete"], "normal leak must fail")
            outcome.update(passed=True, report_sha256=sha(report.read_bytes()),
                           cleanup_wall_seconds=record["cleanup_wall_seconds"])
        except BaseException as error:
            outcome.update(error_type=type(error).__name__, error=str(error))
        outcome["control_wall_seconds"] = time.perf_counter()-began
        records.append(outcome)
    result = dict(schema="r18-weightcode-supervisor-v3-four-controls-v1",
        passed=all(x["passed"] for x in records), controls=records, repetitions_per_control=1,
        source_manifest_sha256=sha((HERE/"SOURCE_MANIFEST.json").read_bytes()),
        model_executed=False, provider_requested=False, external_processes_signaled=False,
        scope="Finite Linux process controls; not proof against arbitrary hostile code or provider SIGKILL")
    with (args.output/"results.json").open("x") as stream:
        json.dump(result, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(json.dumps(result, sort_keys=True))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
