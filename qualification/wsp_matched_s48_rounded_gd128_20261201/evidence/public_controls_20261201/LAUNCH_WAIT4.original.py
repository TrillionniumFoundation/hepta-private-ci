"""Independent terminal observation of the frozen public matched GD128 observer."""
import hashlib, json, os, resource, subprocess, sys, time
from pathlib import Path

base = Path("/workspace/scratch/4cbd279448f3/wsp_matched_s48_rounded_gd128_20261201")
source = base / "source"
plan_sha = "2f066e306517c698417167edee8ac3858bc1198b2a9c945a27c78055a531038a"
raw = (source / "CONTROL_PLAN.json").read_bytes()
if hashlib.sha256(raw).hexdigest() != plan_sha:
    raise ValueError("frozen plan identity")
out = base / "external_actual_v1"
out.mkdir(mode=0o700, exist_ok=False)
argv = [sys.executable, "-B", str(source / "observe_once.py"),
        str(source / "CONTROL_PLAN.json"), plan_sha, str(base / "public_controls_v1")]
def save(name, value):
    data = json.dumps(value, sort_keys=True, indent=2, allow_nan=False).encode() + b"\n"
    with (out / name).open("xb") as stream:
        stream.write(data); stream.flush(); os.fsync(stream.fileno())
started, self_cpu = time.monotonic(), time.process_time()
save("REQUEST.json", {"argv": argv, "request_id": "wsp-matched-s48-rounded-gd128-public-controls-20261201-4cbd-v1",
                      "start_utc_unix_seconds": time.time(), "plan_sha256": plan_sha,
                      "automatic_retry": False, "role": "independent wait4, no control arithmetic"})
result = {"schema": "hepta-matched-gd128-independent-wait4-v1", "spawn_attempted": False,
          "launch_acknowledgement": "NOT_SENT", "reaped": False,
          "wait4_cpu_seconds": None, "exit_code": None}
process = None
with (out / "STDOUT.log").open("xb") as stdout, (out / "STDERR.log").open("xb") as stderr:
    try:
        result.update(spawn_attempted=True, launch_acknowledgement="UNKNOWN")
        process = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                                   cwd=source, start_new_session=True)
        result.update(pid=process.pid, launch_acknowledgement="ACK")
        got, status, usage = os.wait4(process.pid, 0)
        if got != process.pid:
            raise RuntimeError("independent wait identity")
        result.update(reaped=True, wait_status=status,
                      wait4_cpu_seconds=usage.ru_utime + usage.ru_stime,
                      wait4_user_cpu_seconds=usage.ru_utime, wait4_system_cpu_seconds=usage.ru_stime,
                      wait4_max_rss_kib=usage.ru_maxrss,
                      exit_code=os.WEXITSTATUS(status) if os.WIFEXITED(status) else None,
                      signal=os.WTERMSIG(status) if os.WIFSIGNALED(status) else None)
        process.returncode = result["exit_code"] if result["signal"] is None else -result["signal"]
    except BaseException as exc:
        result["error"] = {"type": type(exc).__name__, "message": str(exc)[:1000]}
    stdout.flush(); os.fsync(stdout.fileno())
    stderr.flush(); os.fsync(stderr.fileno())
result["wall_seconds_to_terminal"] = time.monotonic() - started
result["independent_observer_self_cpu_before_final_write"] = time.process_time() - self_cpu
result["wait4_includes_executed_observer_tail"] = result["reaped"]
result["wait4_includes_only_descendants_already_waited_by_ancestors"] = True
result["do_not_add_overlapping_nested_cpu_totals"] = True
result["independent_observer_final_write_tail_excluded"] = True
result["log_pins"] = {}
for name in ("STDOUT.log", "STDERR.log"):
    data = (out / name).read_bytes()
    result["log_pins"][name] = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
save("RESULT.json", result)
fd = os.open(out, os.O_RDONLY | os.O_DIRECTORY); os.fsync(fd); os.close(fd)
print(json.dumps(result, sort_keys=True), flush=True)
raise SystemExit(0 if result["reaped"] and result["exit_code"] == 0 else 1)
