"""Four fixed stdlib process cases, with no upstream input or scientific calls."""
import json
import os
from pathlib import Path
import signal
import sys
from retained_process import RetainedChildTimeout, run_retained
from wsp_retention_io import new_directory, write_json

OUT = b"retention-out\x00\xff\n"
ERR = b"retention-err\xfe\n"


def run(output, journal):
    rows = []
    for name in ("exited_zero", "exited_seven", "timeout", "launch_failure"):
        root = new_directory(Path(output) / name)
        script = "import os,time;os.write(1," + repr(OUT) + ");os.write(2," + repr(ERR) + ");"
        script += "time.sleep(20)" if name == "timeout" else "raise SystemExit(" + ("7" if name == "exited_seven" else "0") + ")"
        argv = [sys.executable, "-I", "-S", "-B", "-c", script]
        if name == "launch_failure":
            argv = [str(root / "absent_executable")]
        journal("before_process_case", name=name, argv=argv)
        error, result = None, None
        try:
            result = run_retained(argv, cwd=root, env=dict(os.environ), timeout=2.0,
                                  cleanup_timeout=1.0, output=root)
        except (RetainedChildTimeout, FileNotFoundError) as caught:
            error = {"type": type(caught).__name__, "message": str(caught)}
        terminal = json.loads((root / "UPSTREAM_TERMINAL.json").read_bytes())
        row = {"name": name, "error": error, "terminal": terminal,
               "returned_to_caller": result is not None}
        write_json(root / "OBSERVED.json", row)
        journal("process_case_returned_before_assertion", **row)
        if name == "launch_failure":
            assert error["type"] == "FileNotFoundError"
            assert terminal["state"] == "launch_failed" and terminal["exit_code"] is None
            assert not terminal["termination_confirmed"] and not terminal["child_launched"]
        else:
            assert terminal["termination_confirmed"] and terminal["output_complete"]
            assert (root / "upstream_stdout.txt").read_bytes() == OUT
            assert (root / "upstream_stderr.txt").read_bytes() == ERR
            if name == "timeout":
                assert error["type"] == RetainedChildTimeout.__name__
                assert terminal["timed_out"] and terminal["exit_code"] == -signal.SIGKILL
                assert (root / "UPSTREAM_TIMEOUT_EXCEPTION.stdout.bin").read_bytes() == OUT
                assert (root / "UPSTREAM_TIMEOUT_EXCEPTION.stderr.bin").read_bytes() == ERR
                assert terminal["cleanup"]["owned_child_kill_sent"]
            else:
                assert error is None and not terminal["timed_out"]
                assert terminal["exit_code"] == (7 if name == "exited_seven" else 0)
        assert terminal["automatic_restarts"] == 0
        rows.append(row)
    return {"cases": rows, "Popen_attempts": 4, "returned_Popen_handles": 3,
            "upstream_script_runs": 0, "model_calls": 0,
            "scope": "One fixed timeout and three other process outcomes; no scheduling or hostile-process proof"}
