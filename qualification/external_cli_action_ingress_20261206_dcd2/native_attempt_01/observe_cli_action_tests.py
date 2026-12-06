import argparse
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

import observe_cli_action as module


FIXTURE = r'''#!/usr/bin/env python3
import json, os, pathlib, sys, time
prompt = sys.stdin.read()
counter = pathlib.Path(__file__).parent / "provider-calls"
with counter.open("ab") as f:f.write(b"called\n")
if prompt == "crash-prefix":
    (counter.parent / "provider-pid").write_text(str(os.getpid()))
    print(json.dumps({"type":"thread.started","thread_id":"durable-prefix"}), flush=True)
    time.sleep(10)
    raise SystemExit(0)
if prompt == "timeout":
    time.sleep(10)
    raise SystemExit(0)
answer = json.dumps({"action_id":"action-a"})
if prompt == "extra":answer = json.dumps({"action_id":"action-a","extra":1})
if prompt == "unknown":answer = json.dumps({"action_id":"action-c"})
events = [{"type":"thread.started","thread_id":"actual-fixture-thread"},
              {"type":"turn.started"},
              {"type":"item.completed","item":{"id":"m1","type":"agent_message","text":"commentary"}},
              {"type":"item.completed","item":{"id":"m2","type":"agent_message","text":answer}}]
if prompt == "old-message":events = [events[0], events[-1], events[1]]
for event in events:
    print(json.dumps(event), flush=True)
path = pathlib.Path(sys.argv[sys.argv.index("--output-last-message")+1])
path.write_text(answer if prompt != "mismatch" else '{"action_id":"action-b"}')
if prompt != "missing-terminal":print(json.dumps({"type":"turn.completed","usage":{}}),flush=True)
'''


class CaptureTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name).resolve()
        self.root.chmod(0o700)
        self.teacher = self.root / "fixture-teacher"
        self.teacher.write_text(FIXTURE)
        self.teacher.chmod(0o700)

    def tearDown(self):
        self.temp.cleanup()

    def args(self, prompt, name="attempt"):
        path = self.root / (name + ".task.json")
        module.durable_create(path, module.json_bytes({
            "schema": module.TASK_SCHEMA, "request_id": name, "prompt": prompt,
            "candidate_ids": ["action-a", "action-b"],
            "host_metadata": {"split": "retention", "not_a_source_grant": True},
        }))
        return argparse.Namespace(task=path, output=self.root / name,
                                  teacher=self.teacher, teacher_sha256=module.executable_digest(self.teacher)[0],
                                  workspace=self.root, model="synthetic-fixture", timeout=2)

    def test_actual_process_captures_whole_final_and_does_not_repeat_original_attempt(self):
        args = self.args("valid")
        result = module.capture(args)
        self.assertEqual(result["action_id"], "action-a")
        self.assertEqual(result["agent_message_count"], 2)
        self.assertEqual(result["authority"], "DENY_ALL")
        self.assertFalse(result["native_observed_turn"])
        receipt = json.loads((args.output / "STATUS.json").read_text())
        self.assertEqual(receipt["state"], "captured_descriptive_action")
        self.assertEqual(receipt["observation_sha256"], module.sha((args.output / "OBSERVATION.json").read_bytes()))
        self.assertEqual(receipt["stdout_sha256"], module.sha((args.output / "EVENTS.jsonl").read_bytes()))
        with self.assertRaises(FileExistsError):module.capture(args)
        self.assertEqual((self.root / "provider-calls").read_text(), "called\n")
        self.assertEqual((args.output / "ANSWER.json").stat().st_mode & 0o777, 0o600)

    def test_incomplete_or_different_cli_answer_refuses_capture(self):
        for i, prompt in enumerate(["missing-terminal", "mismatch", "extra", "unknown", "old-message"]):
            args = self.args(prompt, "attempt-" + str(i))
            with self.assertRaises(module.CaptureError):module.capture(args)
            self.assertFalse((args.output / "OBSERVATION.json").exists())
            receipt = json.loads((args.output / "STATUS.json").read_text())
            self.assertEqual(receipt["state"], "unknown")
            self.assertFalse(receipt["automatic_retry"])

    def test_timeout_retains_original_unknown_without_another_provider_call(self):
        args = self.args("timeout")
        args.timeout = 0.1
        with self.assertRaises(module.CaptureError):module.capture(args)
        receipt = json.loads((args.output / "STATUS.json").read_text())
        self.assertEqual(receipt["state"], "unknown")
        self.assertNotEqual(receipt["child_exit_code"], 0)
        with self.assertRaises(FileExistsError):module.capture(args)
        self.assertEqual((self.root / "provider-calls").read_text(), "called\n")

    def test_changed_binary_refuses_before_dispatch(self):
        args = self.args("valid")
        self.teacher.write_text(FIXTURE + "\n# modified\n")
        with self.assertRaises(module.CaptureError):module.capture(args)
        self.assertFalse((self.root / "provider-calls").exists())
        self.assertFalse(args.output.exists())

    def test_duplicate_task_keys_refuse_before_dispatch(self):
        args = self.args("valid")
        args.task.write_text('{"schema":"x","schema":"y"}')
        with self.assertRaises(module.CaptureError):module.capture(args)
        self.assertFalse((self.root / "provider-calls").exists())

    def test_parent_reservation_sync_failure_never_dispatches(self):
        args = self.args("valid")
        original_sync = module.sync_directory

        def fail_parent(path):
            if path == self.root:
                raise OSError("injected reservation fsync failure")
            return original_sync(path)

        with mock.patch.object(module, "sync_directory", side_effect=fail_parent):
            with self.assertRaises(OSError):module.capture(args)
        self.assertTrue(args.output.is_dir())
        self.assertFalse((self.root / "provider-calls").exists())
        with self.assertRaises(FileExistsError):module.capture(args)

    def test_child_exit_between_poll_and_kill_still_saves_unknown(self):
        args = self.args("timeout")
        args.timeout = 0.1
        original_kill = os.killpg

        def exit_race(pid, sig):
            original_kill(pid, sig)
            raise ProcessLookupError("injected child-exit race")

        with mock.patch.object(module.os, "killpg", side_effect=exit_race):
            with self.assertRaises(module.CaptureError):module.capture(args)
        receipt = json.loads((args.output / "STATUS.json").read_text())
        self.assertEqual(receipt["state"], "unknown")
        self.assertEqual(receipt["stdout_sha256"], module.sha((args.output / "EVENTS.jsonl").read_bytes()))
        self.assertFalse(receipt.get("cleanup_errors"))
        self.assertEqual((self.root / "provider-calls").read_text(), "called\n")

    def test_abrupt_recorder_death_preserves_received_prefix_without_success(self):
        args = self.args("crash-prefix")
        command = [sys.executable, str(Path(module.__file__).resolve()),
                   "--task", str(args.task), "--output", str(args.output),
                   "--teacher", str(args.teacher), "--teacher-sha256", args.teacher_sha256,
                   "--workspace", str(args.workspace), "--model", args.model, "--timeout", "5"]
        recorder = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                    start_new_session=True)
        try:
            log = args.output / "EVENTS.jsonl"
            deadline = time.monotonic() + 3
            while time.monotonic() < deadline:
                if log.exists() and b"durable-prefix" in log.read_bytes():
                    break
                if recorder.poll() is not None:
                    self.fail("recorder exited before a durable prefix")
                time.sleep(0.01)
            else:
                self.fail("original stream prefix was not persisted before process exit")
            recorder.kill()
            recorder.wait(timeout=2)
            self.assertEqual(json.loads(log.read_text())["thread_id"], "durable-prefix")
            self.assertTrue((args.output / "INTENT.json").exists())
            self.assertFalse((args.output / "STATUS.json").exists())
            self.assertFalse((args.output / "OBSERVATION.json").exists())
            with self.assertRaises(FileExistsError):module.capture(args)
            self.assertEqual((self.root / "provider-calls").read_text(), "called\n")
        finally:
            if recorder.poll() is None:
                recorder.kill()
                recorder.wait(timeout=2)
            recorder.communicate(timeout=2)
            pid_file = self.root / "provider-pid"
            if pid_file.exists():
                try:
                    os.killpg(int(pid_file.read_text()), signal.SIGKILL)
                except ProcessLookupError:
                    pass


if __name__ == "__main__":
    unittest.main()
