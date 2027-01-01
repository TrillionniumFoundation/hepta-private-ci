"""Five deterministic cleanup controls; OS process calls are replaced before use."""
import errno
import hashlib
import json
import os
from pathlib import Path
import types

EXPECTED = "3b522b35681a4c2e521b5277dface6bdac3d3f4e3b812844299deb2fb423a791"


def run(path):
    raw = Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != EXPECTED:
        raise ValueError("CLEANUP_SOURCE_PIN")
    module = types.ModuleType("pft_cleanup_fake_controls")
    exec(compile(raw, str(path), "exec"), module.__dict__)
    usage = types.SimpleNamespace(ru_utime=0.125, ru_stime=0.03125, ru_maxrss=8192)
    zero_usage = types.SimpleNamespace(ru_utime=0, ru_stime=0, ru_maxrss=0)
    cases = [
        ("already_terminal", [], True, True, 0),
        ("initial_terminal", [(73129, 0, usage)], False, True, 0),
        ("ECHILD_never_signal", [ChildProcessError(errno.ECHILD, "synthetic")], False, False, 0),
        ("other_initial_error_never_signal", [OSError(errno.EPERM, "synthetic")], False, False, 0),
        ("running_kill_and_reap", [(0, 0, None), (73129, 9, usage)], False, True, 1),
    ]
    results = []
    for name, initial_replies, initially_terminal, known, expected_kills in cases:
        replies = list(initial_replies)
        calls = {"fake_wait4": 0, "fake_killpg": 0, "fake_sleep": 0}
        ticks = [0.0]
        def wait4(pid, options):
            assert pid == 73129 and options == os.WNOHANG and replies
            calls["fake_wait4"] += 1
            reply = replies.pop(0)
            if isinstance(reply, BaseException):
                raise reply
            return reply
        def killpg(pid, number):
            assert pid == 73129 and number == 9
            calls["fake_killpg"] += 1
        def monotonic():
            ticks[0] += 0.001
            return ticks[0]
        def sleep(seconds):
            assert 0 <= seconds <= 0.02
            calls["fake_sleep"] += 1
        module.os = types.SimpleNamespace(
            wait4=wait4, killpg=killpg, WNOHANG=os.WNOHANG,
            WIFEXITED=os.WIFEXITED, WIFSIGNALED=os.WIFSIGNALED,
            waitstatus_to_exitcode=os.waitstatus_to_exitcode)
        module.time = types.SimpleNamespace(monotonic=monotonic, sleep=sleep)
        process = types.SimpleNamespace(pid=73129, returncode=None)
        result = {"child_terminal_received": initially_terminal}
        if initially_terminal:
            result.update(child_exit_code=0, observed_wait4_usage={
                "cpu_user_seconds": 0.125, "cpu_system_seconds": 0.03125, "peak_rss_kib": 8192})
        module.cleanup_child(process, result)
        module.finalize_cost(process, result, zero_usage, usage, 0.01)
        assert not replies and result["child_terminal_received"] is known
        assert result["terminal_unknown"] is (not known)
        assert result["complete_child_cost_available"] is known
        assert calls["fake_killpg"] == expected_kills
        if not known:
            assert result["whole_child_tree_cpu_seconds"] is None
            assert result["waited_process_peak_rss_kib"] is None
            assert result["cleanup_signal_skipped"] is True
        if name == "ECHILD_never_signal":
            assert result["cleanup_signal_skip_reason"] == "ECHILD_UNREAPED_OWNERSHIP_LOST"
        if name == "running_kill_and_reap":
            assert result["hard_termination_confirmed"] is True
        results.append({"name": name, "status": "PASS", "calls": calls,
                        "terminal_known": known, "synthetic_result": result})
    return {"schema": "pft.cleanup-v3-five-fake-controls.v1", "status": "PASS",
            "source_sha256": EXPECTED, "cases": results, "case_count": 5,
            "real_wait4_calls": 0, "real_killpg_calls": 0, "real_process_launches": 0,
            "synthetic_usage_is_not_measured_cost": True,
            "signals_and_OS_process_calls_replaced_before_any_cleanup_call": True}


if __name__ == "__main__":
    root = Path(__file__).resolve().parent
    result = run(root / "wire_process_cleanup_v3.py")
    raw = (json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n").encode()
    with (root / "CLEANUP_FAKE_CONTROLS.json").open("xb") as output:
        output.write(raw)
        output.flush()
        os.fsync(output.fileno())
    print(json.dumps({"status": result["status"], "case_count": 5,
                      "real_wait4_calls": 0, "real_killpg_calls": 0,
                      "result_sha256": hashlib.sha256(raw).hexdigest()}, sort_keys=True))
