"""External waited-cost observation for one ordinary read-only screen.
This observer does not grant child-tree cleanup authority or retry permission.
"""
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import traceback

def write(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with Path(path).open("xb") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())

def main(source, request_path, request_sha, output):
    source, output = Path(source), Path(output)
    raw = Path(request_path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != request_sha:
        raise ValueError("exact unique request identity")
    output.mkdir(mode=0o700, exist_ok=False)
    argv = [sys.executable, "-B", str(source / "owned_screen.py"), request_path, request_sha]
    write(output / "EXTERNAL_CLAIM.json", {
        "schema": "hepta-b49-screen-external-claim-v1", "argv": argv,
        "request_sha256": request_sha, "source": str(source),
        "no_automatic_retry": True, "one_fresh_owner_child_only": True})
    stdout = (output / "STDOUT.log").open("xb")
    stderr = (output / "STDERR.log").open("xb")
    start = time.monotonic()
    pid = os.fork()
    if pid == 0:
        try:
            os.dup2(stdout.fileno(), 1); os.dup2(stderr.fileno(), 2)
            os.execv(sys.executable, argv)
        except BaseException:
            traceback.print_exc()
            os._exit(126)
    stdout.close(); stderr.close()
    got, status, usage = os.wait4(pid, 0)
    result = {
        "schema": "hepta-b49-screen-external-wait-v1",
        "request_sha256": request_sha, "owner_pid": pid, "waited_pid": got,
        "direct_owner_reaped": got == pid,
        "exit_code": os.WEXITSTATUS(status) if os.WIFEXITED(status) else None,
        "signal": os.WTERMSIG(status) if os.WIFSIGNALED(status) else None,
        "whole_waited_user_cpu_seconds": usage.ru_utime,
        "whole_waited_system_cpu_seconds": usage.ru_stime,
        "whole_waited_cpu_seconds": usage.ru_utime + usage.ru_stime,
        "whole_waited_wall_seconds": time.monotonic() - start,
        "whole_waited_maxrss_kib": usage.ru_maxrss,
        "observer_process_cpu_prefix_seconds": time.process_time(),
        "cost_scope": "wait4 on the ordinary owner, including its waited descendants; do not add nested science/owner prefixes. Observer and final record tail remain separate.",
        "process_cleanup_authority": False,
        "cleanup_note": "Require the qualified ordinary owner's complete P_ALL receipts; this direct wait is not that proof.",
        "models_or_scientific_operations_in_observer": 0,
        "no_automatic_retry": True}
    write(output / "EXTERNAL_WAIT.json", result)
    print(json.dumps(result, sort_keys=True))
    return 0 if result["exit_code"] == 0 and result["signal"] is None else 1

if __name__ == "__main__":
    if len(sys.argv) != 5:
        raise SystemExit("source_root request_path request_sha256 create_only_external_output")
    raise SystemExit(main(*sys.argv[1:]))

