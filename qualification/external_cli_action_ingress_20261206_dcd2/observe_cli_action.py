#!/usr/bin/env python3
"""Capture one actual operator-owned CLI teacher call without moving credentials.

This is a descriptive external-CLI ingress, not NativeObservedTurn, an
independent usefulness attestation, a Memory grant, or ModelUpdate authority.
The original output directory is an immutable attempt identity: never rerun it.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import selectors
import signal
import stat
import subprocess
import time

TASK_SCHEMA = "hepta.external-cli-action-task.v1"
MAX_TASK = 1024 * 1024
MAX_STDOUT = 4 * 1024 * 1024
MAX_STDERR = 512 * 1024
MAX_ANSWER = 64 * 1024


class CaptureError(RuntimeError):
    pass


def decode(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise CaptureError("duplicate JSON key")
            result[key] = value
        return result

    def reject_constant(_):
        raise CaptureError("non-finite JSON value")

    return json.loads(raw, object_pairs_hook=unique, parse_constant=reject_constant)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def private_read(path, limit):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        before = os.fstat(fd)
        if (not stat.S_ISREG(before.st_mode) or before.st_uid != os.getuid()
                or before.st_nlink != 1 or before.st_mode & 0o077
                or before.st_size > limit):
            raise CaptureError("source is not a bounded private owned regular file")
        data = bytearray()
        while len(data) <= limit:
            block = os.read(fd, min(65536, limit + 1 - len(data)))
            if not block:
                break
            data.extend(block)
        after = os.fstat(fd)
        if len(data) > limit or (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) != (
                after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns):
            raise CaptureError("source changed or exceeded its byte bound")
        return bytes(data)
    finally:
        os.close(fd)


def durable_create(path, data):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, "wb", closefd=False) as stream:
            stream.write(data)
            stream.flush()
            os.fsync(fd)
    finally:
        os.close(fd)
    sync_directory(path.parent)


def sync_directory(path):
    directory = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


def open_durable_stream(path):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        os.fsync(fd)
        sync_directory(path.parent)
        return fd
    except BaseException:
        os.close(fd)
        raise


def append_durable(fd, chunk):
    remaining = memoryview(chunk)
    while remaining:
        written = os.write(fd, remaining)
        if written <= 0:
            raise CaptureError("original stream persistence made no progress")
        remaining = remaining[written:]
    os.fsync(fd)


def cleanup_process(process):
    errors = []
    if process is None:
        return errors
    if process.poll() is None:
        for sig in (signal.SIGTERM, signal.SIGKILL):
            try:
                os.killpg(process.pid, sig)
            except ProcessLookupError:
                pass  # The original child can exit between poll and killpg.
            except OSError as error:
                errors.append("killpg:" + type(error).__name__)
            try:
                process.wait(timeout=2)
                break
            except subprocess.TimeoutExpired:
                if sig == signal.SIGKILL:
                    errors.append("child_exit_unconfirmed")
    for pipe in (process.stdin, process.stdout, process.stderr):
        try:
            if pipe is not None and not pipe.closed:
                pipe.close()
        except OSError as error:
            errors.append("pipe_close:" + type(error).__name__)
    return errors


def json_bytes(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def executable_digest(path):
    before = path.stat()
    if not stat.S_ISREG(before.st_mode) or before.st_mode & 0o022 or not os.access(path, os.X_OK):
        raise CaptureError("teacher executable is not an approved regular executable")
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    after = path.stat()
    identity = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns)
    if identity(before) != identity(after):
        raise CaptureError("teacher executable changed while hashing")
    return digest.hexdigest(), identity(after)


def capture(args):
    task_bytes = private_read(args.task, MAX_TASK)
    task = decode(task_bytes)
    if not isinstance(task, dict) or set(task) != {
            "schema", "request_id", "prompt", "candidate_ids", "host_metadata"}:
        raise CaptureError("task fields differ")
    if task["schema"] != TASK_SCHEMA or not isinstance(task["host_metadata"], dict):
        raise CaptureError("task schema differs")
    if not isinstance(task["request_id"], str) or not 1 <= len(task["request_id"]) <= 256:
        raise CaptureError("invalid original request id")
    prompt = task["prompt"]
    candidates = task["candidate_ids"]
    if not isinstance(prompt, str) or not 1 <= len(prompt.encode()) <= MAX_TASK // 2:
        raise CaptureError("invalid or oversized original prompt")
    if (not isinstance(candidates, list) or len(candidates) != 2
            or any(not isinstance(v, str) or not 1 <= len(v) <= 256 for v in candidates)
            or candidates[0] == candidates[1]):
        raise CaptureError("exactly two distinct ordered candidate ids are required")
    teacher = args.teacher.resolve(strict=True)
    digest, identity = executable_digest(teacher)
    if digest != args.teacher_sha256:
        raise CaptureError("teacher executable digest differs")
    workspace = args.workspace.resolve(strict=True)
    if not workspace.is_dir() or not 0 < args.timeout <= 300:
        raise CaptureError("invalid workspace or deadline")
    output = args.output
    if not output.is_absolute() or output.parent.resolve(strict=True) != output.parent:
        raise CaptureError("output parent must be an existing canonical directory")
    parent = output.parent.stat()
    if parent.st_uid != os.getuid() or parent.st_mode & 0o077:
        raise CaptureError("output parent must be privately owned")
    # This original attempt is reserved before the model can be started.
    output.mkdir(mode=0o700, exist_ok=False)
    sync_directory(output.parent)
    schema = {"type": "object", "properties": {"action_id": {"type": "string", "enum": candidates}},
              "required": ["action_id"], "additionalProperties": False}
    durable_create(output / "TASK.json", task_bytes)
    durable_create(output / "OUTPUT_SCHEMA.json", json_bytes(schema))
    answer_path = output / "ANSWER.json"
    argv = [str(teacher), "--no-daemon", "--ask-for-approval", "never", "exec",
            "--json", "--ephemeral", "--skip-git-repo-check", "--sandbox", "read-only",
            "--model", args.model, "--cd", str(workspace), "--output-schema",
            str(output / "OUTPUT_SCHEMA.json"), "--output-last-message", str(answer_path), "-"]
    intent = {"schema": "hepta.external-cli-action-intent.v1", "request_id": task["request_id"],
              "task_sha256": sha(task_bytes), "prompt_sha256": sha(prompt.encode()),
              "teacher_sha256": digest, "model": args.model, "argv": argv,
              "host_metadata_passed_to_teacher": False, "timeout_seconds": args.timeout,
              "cli_retry_policy": "original CLI defaults; this relay starts one process",
              "raw_log_durability": "private files created before dispatch; fsync each received chunk",
              "crash_semantics": "only fsync-acknowledged prefixes durable; missing STATUS remains unknown",
              "authority": "DENY_ALL", "source_class": "operator-owned-external-cli-record"}
    intent_bytes = json_bytes(intent)
    durable_create(output / "INTENT.json", intent_bytes)
    process = None
    observation = None
    streams = selectors.DefaultSelector()
    buffers = {"stdout": bytearray(), "stderr": bytearray()}
    raw_paths = {"stdout": output / "EVENTS.jsonl", "stderr": output / "STDERR.txt"}
    raw_fds = {}
    started = time.monotonic()
    receipt = {"schema": "hepta.external-cli-action-status.v1", "request_id": task["request_id"],
               "intent_sha256": sha(intent_bytes), "state": "unknown", "automatic_retry": False}
    try:
        for name, path in raw_paths.items():
            raw_fds[name] = open_durable_stream(path)
        process = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, start_new_session=True, umask=0o077)
        for pipe, name in [(process.stdout, "stdout"), (process.stderr, "stderr")]:
            os.set_blocking(pipe.fileno(), False)
            streams.register(pipe, selectors.EVENT_READ, name)
        os.set_blocking(process.stdin.fileno(), False)
        streams.register(process.stdin, selectors.EVENT_WRITE, "stdin")
        payload, sent = prompt.encode(), 0
        while process.poll() is None or streams.get_map():
            if time.monotonic() - started >= args.timeout:
                raise CaptureError("original model deadline expired; outcome remains unknown")
            for key, _ in streams.select(0.025):
                pipe, name = key.fileobj, key.data
                if name == "stdin":
                    sent += os.write(pipe.fileno(), payload[sent:sent + 65536])
                    if sent == len(payload):
                        streams.unregister(pipe)
                        pipe.close()
                else:
                    chunk = os.read(pipe.fileno(), 65536)
                    if not chunk:
                        streams.unregister(pipe)
                        pipe.close()
                    else:
                        limit = MAX_STDOUT if name == "stdout" else MAX_STDERR
                        if len(buffers[name]) + len(chunk) > limit:
                            raise CaptureError("original CLI stream exceeded its byte bound")
                        append_durable(raw_fds[name], chunk)
                        buffers[name].extend(chunk)
            if answer_path.exists() and answer_path.stat().st_size > MAX_ANSWER:
                raise CaptureError("original answer exceeded its byte bound")
        receipt["child_exit_code"] = process.returncode
        if process.returncode:
            raise CaptureError("original CLI returned a nonzero exit")
        if executable_digest(teacher) != (digest, identity):
            raise CaptureError("teacher executable changed during the original call")
        events = [decode(line) for line in buffers["stdout"].splitlines() if line.strip()]
        if len(events) > 4096 or any(not isinstance(e, dict) for e in events):
            raise CaptureError("CLI event envelope count or shape differs")
        types = [e.get("type") for e in events]
        if (types.count("thread.started") != 1 or types.count("turn.started") != 1
                or types.count("turn.completed") != 1
                or types[-1] != "turn.completed" or "turn.failed" in types or "error" in types):
            raise CaptureError("one completed original CLI turn was not observed")
        if not types.index("thread.started") < types.index("turn.started") < types.index("turn.completed"):
            raise CaptureError("original CLI lifecycle order differs")
        thread_id = events[types.index("thread.started")].get("thread_id")
        if not isinstance(thread_id, str) or not thread_id:
            raise CaptureError("original CLI thread identity is missing")
        turn_start, turn_end = types.index("turn.started"), types.index("turn.completed")
        messages = []
        for index, event in enumerate(events):
            item = event.get("item")
            if isinstance(item, dict) and item.get("type") == "agent_message":
                if not turn_start < index < turn_end:
                    raise CaptureError("agent message lies outside the original CLI turn")
                if event.get("type") == "item.completed":
                    messages.append(item)
        if not messages or not isinstance(messages[-1].get("text"), str):
            raise CaptureError("original CLI last agent message is missing")
        answer = private_read(answer_path, MAX_ANSWER)
        message_bytes = messages[-1]["text"].encode()
        # The CLI last-message file may append one newline. Both raw forms
        # remain independently hashed; no substring/JSON extraction is used.
        if answer not in (message_bytes, message_bytes + b"\n"):
            raise CaptureError("original answer file does not match its observed CLI message")
        selected = decode(answer)
        if (not isinstance(selected, dict) or set(selected) != {"action_id"}
                or selected["action_id"] not in candidates):
            raise CaptureError("whole original answer is not one allowed typed action")
        observation = {**intent,
                       "schema": "hepta.external-cli-action-observation.v1",
                       "thread_id": thread_id, "action_id": selected["action_id"],
                       "answer_sha256": sha(answer), "events_sha256": sha(buffers["stdout"]),
                       "stderr_sha256": sha(buffers["stderr"]), "agent_message_count": len(messages),
                       "final_semantics": "CLI output-last-message; not native explicit-phase capability",
                       "native_observed_turn": False, "independent_utility": False}
        receipt["state"] = "captured_descriptive_action"
        receipt["observation_sha256"] = sha(json_bytes(observation))
        return observation
    except BaseException as error:
        receipt["reason"] = type(error).__name__ + ": " + str(error)[:600]
        raise
    finally:
        streams.close()
        cleanup_errors = cleanup_process(process)
        if cleanup_errors:
            receipt["cleanup_errors"] = cleanup_errors
        if process is not None:
            receipt["child_exit_code"] = process.returncode
        receipt["wall_seconds"] = time.monotonic() - started
        persistence_errors = []
        for name, fd in raw_fds.items():
            try:
                os.fsync(fd)
            except OSError as error:
                persistence_errors.append(name + ":fsync:" + type(error).__name__)
            finally:
                try:
                    os.close(fd)
                except OSError as error:
                    persistence_errors.append(name + ":close:" + type(error).__name__)
            try:
                data = private_read(raw_paths[name], MAX_STDOUT if name == "stdout" else MAX_STDERR)
                receipt[name + "_bytes"] = len(data)
                receipt[name + "_sha256"] = sha(data)
                if data != buffers[name]:
                    persistence_errors.append(name + ":persisted_prefix_differs")
            except (OSError, CaptureError) as error:
                persistence_errors.append(name + ":readback:" + type(error).__name__)
        if persistence_errors:
            receipt.update(state="unknown", persistence_errors=persistence_errors)
            receipt.pop("observation_sha256", None)
            observation = None
        if observation is not None:
            durable_create(output / "OBSERVATION.json", json_bytes(observation))
        durable_create(output / "STATUS.json", json_bytes(receipt))
        if persistence_errors:
            raise CaptureError("original raw-log persistence is uncertain; no automatic retry")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ["task", "output", "teacher", "workspace"]:
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--teacher-sha256", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--timeout", type=float, default=120)
    args = parser.parse_args()
    os.umask(0o077)

    def interrupted(_number, _frame):
        raise CaptureError("original capture was interrupted; no automatic retry")

    signal.signal(signal.SIGTERM, interrupted)
    signal.signal(signal.SIGINT, interrupted)
    try:
        result = capture(args)
        print(json.dumps({"state": "captured_descriptive_action", "request_id": result["request_id"],
                          "action_id": result["action_id"], "authority": "DENY_ALL"}))
        return 0
    except Exception as error:
        print(json.dumps({"state": "refused_or_unknown", "error_type": type(error).__name__,
                          "automatic_retry": False}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
