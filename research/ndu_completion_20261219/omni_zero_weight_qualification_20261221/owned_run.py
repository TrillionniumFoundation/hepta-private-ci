"""SOURCE ONLY. Reuse the frozen Owner; preserve actual wait and ECHILD."""
import importlib.util
import os
from pathlib import Path
import time
import traceback
from zero_common import LIMITS, identity, require

def load_owner(path):
    spec = importlib.util.spec_from_file_location("ndu_zero_frozen_owner", path)
    require(spec is not None and spec.loader is not None, "fixed_owner_spec")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.Owner, module.info_dict

def run_owned(Owner, info_dict, command, output, seconds, absolute_deadline, record, io_errors):
    output = Path(output)
    output.mkdir(exist_ok=False)
    row = {"command": command, "started": False, "actual_wait_exit": None,
           "timed_out": False, "passed": False, "errors": []}
    owner = Owner(lambda item: record({"stage": output.name, **item}))
    started = time.monotonic()
    out_path, err_path = output / "stdout.log", output / "stderr.log"
    try:
        with out_path.open("xb") as stdout, err_path.open("xb") as stderr:
            try:
                require(time.monotonic() < absolute_deadline, "deadline_before_owner_prepare")
                owner.prepare()
                require(not io_errors, "event_io_before_launch")
                require(time.monotonic() < absolute_deadline, "deadline_before_child_launch")
                owner.launch(command, stdout, stderr)
                row["started"], row["pid_from_popen"] = True, owner.process.pid
                deadline = min(absolute_deadline, time.monotonic() + seconds)
                while True:
                    info = owner.observe_leader()
                    if info is not None:
                        row["initial_terminal_unreaped"] = info_dict(info)
                        break
                    if time.monotonic() >= deadline:
                        row["timed_out"] = True
                        break
                    if io_errors or any(p.stat().st_size > LIMITS["output_bytes"] for p in (out_path, err_path)):
                        raise RuntimeError("owned_stage_log_limit_or_io_failure")
                    time.sleep(min(0.05, max(0.0, deadline-time.monotonic())))
            except BaseException:
                row["errors"].append(traceback.format_exc())
            finally:
                if owner.process is not None:
                    # Hold the leader unreaped, preventing PGID reuse during this one group signal.
                    try:
                        owner.terminate_group_once()
                    except BaseException:
                        row["errors"].append(traceback.format_exc())
                    try:
                        require(not owner.wait_leader(5), "owned_leader_not_terminal_after_cleanup")
                        terminal = owner.observe_leader()
                        require(terminal is not None, "owned_terminal_missing")
                        row["terminal_unreaped"] = info_dict(terminal)
                        expected = terminal.si_status if terminal.si_code == os.CLD_EXITED else -terminal.si_status
                        row["actual_wait_exit"] = owner.reap_leader()
                        require(row["actual_wait_exit"] == expected, "WNOWAIT_actual_wait_disagree")
                        row["descendants"] = owner.drain_adopted()
                    except BaseException:
                        row["errors"].append(traceback.format_exc())
    except BaseException:
        row["errors"].append(traceback.format_exc())
    row["elapsed_seconds"] = time.monotonic() - started
    row["streams"] = {p.name: identity(p) for p in (out_path, err_path) if p.is_file()}
    row["passed"] = (row["started"] and row["actual_wait_exit"] == 0 and not row["timed_out"]
                     and not row["errors"] and not io_errors
                     and row.get("descendants", {}).get("complete") is True
                     and row.get("descendants", {}).get("final_waitid") == "ECHILD"
                     and len(row["streams"]) == 2
                     and all(x["bytes"] <= LIMITS["output_bytes"] for x in row["streams"].values()))
    record({"event": "owned_stage_finished", **row})
    if io_errors:
        row["passed"] = False
    return row
