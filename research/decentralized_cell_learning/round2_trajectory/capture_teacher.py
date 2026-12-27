"""Run one task-owned CLI episode; retain only declared public observations."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import threading
import time

from task_domain import canonical
from visible_adapter import MAX_EVENT_BYTES, project


def capture(args):
    args.output.mkdir(parents=True, exist_ok=False)
    public = args.tasks.read_bytes()
    prompt = (
        "You are the observed teacher in an authorized, read-only tool-selection experiment. "
        "For each task choose exactly one action from sum, product, range, mean, median, "
        "count_positive, count_unique, sorted. Execute the supplied local task_tool.py; "
        "do not write any files. The mean result is an exact numerator/denominator pair. "
        "Use only this command shape, with a JSON array containing task_id, action, values "
        "for each task: /usr/bin/python3 task_tool.py '[{...},...]'. "
        "You may place all tasks in one command. Do not use heredocs, other programs, "
        "external tools or files. Do not request permissions or change configuration. "
        "Actually run the command, inspect the returned tool results, and end with a short "
        "count of completed tasks. Do not provide internal reasoning. The data are:\n"
        + public.decode()
    )
    (args.output / "prompt.txt").write_text(prompt)
    executable = str(args.codex.resolve())
    argv = [executable, "exec", "--json", "--ephemeral", "--sandbox", "read-only",
            "--skip-git-repo-check", "--color", "never", "-C", str(args.workspace), "-"]
    if args.state_directory is not None:
        args.state_directory.mkdir(parents=True, exist_ok=True)
        argv[2:2] = ["-c", "sqlite_home=" + json.dumps(str(args.state_directory / "state")),
                     "-c", "log_dir=" + json.dumps(str(args.state_directory / "logs"))]
    env = dict(os.environ)
    env["PATH"] = env.get("PATH", "") + ":/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin"
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    started = time.perf_counter_ns()
    child = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, env=env, start_new_session=True)
    stderr_state = {"bytes": 0, "sha256": hashlib.sha256()}

    def drain_stderr():
        for block in iter(lambda: child.stderr.read(8192), b""):
            stderr_state["bytes"] += len(block)
            stderr_state["sha256"].update(block)

    drain = threading.Thread(target=drain_stderr, daemon=True)
    drain.start()
    timed_out = threading.Event()

    def stop_owned_episode():
        timed_out.set()
        if child.poll() is None:
            os.killpg(child.pid, signal.SIGTERM)

    timer = threading.Timer(args.timeout, stop_owned_episode)
    timer.start()
    child.stdin.write(prompt.encode())
    child.stdin.close()
    raw_hash, raw_bytes, kept, excluded, invalid = hashlib.sha256(), 0, 0, 0, 0
    with (args.output / "visible_events.jsonl").open("wb") as stream:
        while True:
            raw = child.stdout.readline(MAX_EVENT_BYTES + 1)
            if not raw:
                break
            raw_hash.update(raw)
            raw_bytes += len(raw)
            if raw_bytes > 8388608 or len(raw) > MAX_EVENT_BYTES:
                stop_owned_episode()
                invalid += 1
                break
            try:
                event = project(raw)
            except (ValueError, TypeError, KeyError):
                invalid += 1
                continue
            if event is None:
                excluded += 1
            else:
                stream.write(canonical(event) + b"\n")
                stream.flush()
                kept += 1
    returncode = child.wait(timeout=30)
    timer.cancel()
    drain.join(timeout=5)
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    manifest = {"profile": "hepta.visible-cli.capture.v1", "argv": argv,
                "cli_executable_sha256": hashlib.sha256(args.codex.resolve().read_bytes()).hexdigest(),
                "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest(),
                "public_tasks_sha256": hashlib.sha256(public).hexdigest(),
                "tool_source_sha256": hashlib.sha256((args.workspace / "task_tool.py").read_bytes()).hexdigest(),
                "capture_sources": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in
                                    [Path(__file__), Path(__file__).with_name("visible_adapter.py"),
                                     Path(__file__).with_name("task_domain.py")]},
                "returncode": returncode, "timed_out": timed_out.is_set(),
                "wall_nanos": time.perf_counter_ns() - started,
                "child_user_seconds": after.ru_utime - before.ru_utime,
                "child_system_seconds": after.ru_stime - before.ru_stime,
                "raw_stdout_bytes": raw_bytes, "raw_stdout_sha256": raw_hash.hexdigest(),
                "raw_stdout_retained": False, "stderr_bytes": stderr_state["bytes"],
                "stderr_sha256": stderr_state["sha256"].hexdigest(), "stderr_retained": False,
                "kept_events": kept, "excluded_events": excluded, "invalid_events": invalid,
                "visible_events_sha256": hashlib.sha256((args.output / "visible_events.jsonl").read_bytes()).hexdigest(),
                "authority": "single-operator controlled research; no independent user claim"}
    (args.output / "CAPTURE.json").write_bytes(canonical(manifest) + b"\n")
    print(json.dumps(manifest), flush=True)
    return returncode


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--codex", type=Path, required=True)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--tasks", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--timeout", type=int, default=600)
    parser.add_argument("--state-directory", type=Path)
    raise SystemExit(capture(parser.parse_args()))
