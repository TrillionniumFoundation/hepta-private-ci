"""Capture real agent-selected subprocess calls, not fabricated Codex logs."""
import argparse
import hashlib
import json
from pathlib import Path
import resource
import shlex
import subprocess
import time

from task_domain import canonical
from visible_adapter import tool_requests


def collect(args):
    raw = args.requests.read_bytes()
    if len(raw) > 131072:
        raise ValueError("request file exceeds bound")
    requests = json.loads(raw)
    command = "/usr/bin/python3 task_tool.py " + shlex.quote(canonical(requests).decode())
    tool_requests(command)
    args.output.mkdir(parents=True, exist_ok=False)
    argv = ["/usr/bin/python3", "task_tool.py", canonical(requests).decode()]
    (args.output / "selected_requests.json").write_bytes(raw)
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    start = time.perf_counter_ns()
    child = subprocess.run(argv, cwd=args.workspace, capture_output=True, timeout=30)
    wall = time.perf_counter_ns() - start
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    if len(child.stdout) > 262144 or len(child.stderr) > 65536:
        raise ValueError("tool output exceeds bound")
    event = {"type": "item.completed", "item": {"id": args.episode_id,
             "type": "command_execution", "command": command,
             "aggregated_output": child.stdout.decode(), "exit_code": child.returncode,
             "status": "completed" if child.returncode == 0 else "failed"}}
    events = [event]
    if child.returncode == 0:
        events.append({"type": "turn.completed", "usage": {}})
    output = b"".join(canonical(e) + b"\n" for e in events)
    (args.output / "visible_events.jsonl").write_bytes(output)
    (args.output / "tool.stderr.txt").write_bytes(child.stderr)
    manifest = {"profile": "hepta.visible-tool-episode.capture.v1",
                "producer": "collaboration-agent-selected-owned-subprocess-v1",
                "episode_id": args.episode_id, "argv": argv,
                "working_directory": str(args.workspace.resolve()),
                "returncode": child.returncode, "wall_nanos": wall,
                "child_user_seconds": after.ru_utime - before.ru_utime,
                "child_system_seconds": after.ru_stime - before.ru_stime,
                "selected_requests_sha256": hashlib.sha256(raw).hexdigest(),
                "tool_source_sha256": hashlib.sha256((args.workspace / "task_tool.py").read_bytes()).hexdigest(),
                "collector_source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                "visible_events_sha256": hashlib.sha256(output).hexdigest(),
                "teacher_request_count": len(requests), "raw_tool_stdout_bytes": len(child.stdout),
                "private_reasoning_collected": False, "independent_user_evidence": False,
                "model_turn_completion_authenticated": False, "actual_tool_process_executed": True}
    (args.output / "CAPTURE.json").write_bytes(canonical(manifest) + b"\n")
    print(json.dumps(manifest))
    return child.returncode


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("requests", "workspace", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--episode-id", required=True)
    raise SystemExit(collect(parser.parse_args()))
