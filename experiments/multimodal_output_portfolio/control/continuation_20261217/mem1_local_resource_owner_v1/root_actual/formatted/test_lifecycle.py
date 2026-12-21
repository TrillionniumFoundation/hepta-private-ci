"""Ordinary MEM-1 ownership regressions; no worker, training, or model run."""

from contextlib import contextmanager
import hashlib
import io
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import native
import run


PAYLOAD = bytes.fromhex("01020304")
DIGEST = hashlib.sha256(PAYLOAD).hexdigest()
NEW = f"OK\t{DIGEST}\t4\n"
CHECKPOINT = f"OK\t{DIGEST}\t{PAYLOAD.hex()}\n"
RESTORE = f"OK\t{DIGEST}\n"


class Stream(io.StringIO):
    def __init__(self, value=""):
        super().__init__(value)
        self.writes = []
        self.close_calls = 0
        self.close_error = None

    def write(self, value):
        self.writes.append(value)
        return super().write(value)

    def close(self):
        self.close_calls += 1
        if self.close_error is not None:
            raise self.close_error
        super().close()


class Worker:
    def __init__(self, replies, stderr, pid):
        self.stdin, self.stdout, self.stderr = Stream(), Stream(replies), stderr
        self.pid, self.returncode = pid, None
        self.waits, self.wait_outcomes, self.signals = [], [], []

    def poll(self):
        return self.returncode

    def wait(self, timeout):
        self.waits.append(timeout)
        outcome = self.wait_outcomes.pop(0) if self.wait_outcomes else 0
        if isinstance(outcome, BaseException):
            raise outcome
        self.returncode = outcome
        return outcome

    def terminate(self):
        self.signals.append("terminate")

    def kill(self):
        self.signals.append("kill")


class Reader:
    def __init__(self, target, start_error):
        self.target, self.start_error = target, start_error
        self.ident, self.joins = None, []

    def start(self):
        if self.start_error is not None:
            raise self.start_error
        self.ident = 1
        # Execute the real reply pump against finite in-memory protocol records.
        self.target()

    def join(self, timeout):
        self.joins.append(timeout)


@contextmanager
def clients(scripts, spawn_error=None, start_error=None):
    state = SimpleNamespace(workers=[], readers=[], stderr=[])
    pending = iter(scripts)

    def temporary_file(**kwargs):
        stream = Stream()
        state.stderr.append(stream)
        return stream

    def popen(*args, **kwargs):
        if spawn_error is not None:
            raise spawn_error
        worker = Worker(next(pending), kwargs["stderr"], 100 + len(state.workers))
        state.workers.append(worker)
        return worker

    def thread(*, target, daemon):
        reader = Reader(target, start_error)
        state.readers.append(reader)
        return reader

    with (
        patch.object(native.tempfile, "TemporaryFile", side_effect=temporary_file),
        patch.object(native.subprocess, "Popen", side_effect=popen),
        patch.object(native.threading, "Thread", side_effect=thread),
    ):
        yield state


class NativeOwnershipTests(unittest.TestCase):
    def test_clone_transfers_after_restore_and_close_is_idempotent(self):
        with clients([NEW + CHECKPOINT, NEW + RESTORE]) as state:
            original = native.NativeMemory("fixture-worker", "cell:test", 1)
            clone = original.clone()
            self.assertEqual((clone.digest, clone.generation), (DIGEST, 1))
            self.assertIsNone(original.process.poll())
            self.assertIsNone(clone.process.poll())
            self.assertEqual(
                clone.process.stdin.writes,
                [
                    "new cell:test scope:mem1 1 16 8 0.5 1\n",
                    f"restore {DIGEST} {PAYLOAD.hex()}\n",
                ],
            )
            clone.close()
            clone.close()
            self.assertEqual(clone.process.waits, [2])
            self.assertEqual(state.readers[1].joins, [1])
            self.assertEqual(
                [
                    stream.close_calls
                    for stream in (
                        clone.process.stdin,
                        clone.process.stdout,
                        clone.stderr,
                    )
                ],
                [1, 1, 1],
            )
            original.close()

    def test_clone_restore_error_closes_only_the_new_client(self):
        with clients([NEW + CHECKPOINT, NEW + "ERR\trestore unavailable\n"]) as state:
            original = native.NativeMemory("fixture-worker", "cell:test", 1)
            with self.assertRaisesRegex(ValueError, "restore unavailable"):
                original.clone()
            self.assertIsNone(original.process.poll())
            self.assertFalse(original.stderr.closed)
            self.assertEqual(state.workers[1].waits, [2])
            self.assertTrue(state.workers[1].stdout.closed)
            self.assertTrue(state.stderr[1].closed)
            original.close()

    def test_restart_transfers_the_new_client_after_the_existing_checks(self):
        with tempfile.TemporaryDirectory() as directory:
            with clients([NEW + CHECKPOINT, NEW + RESTORE]) as state:
                original = native.NativeMemory("fixture-worker", "cell:test", 1)
                restored = original.restart(Path(directory) / "restart")
                self.assertEqual(original.process.waits, [2])
                self.assertNotEqual(restored.process.pid, original.process.pid)
                self.assertIsNone(restored.process.poll())
                self.assertEqual(restored.digest, DIGEST)
                self.assertEqual(
                    (Path(directory) / "restart/state.bin").read_bytes(), PAYLOAD
                )
                self.assertEqual(
                    (Path(directory) / "restart/owner-witness.txt").read_text(),
                    DIGEST + "\n",
                )
                self.assertEqual(len(state.workers), 2)
                restored.close()

    def test_restart_validation_error_closes_the_untransferred_client(self):
        with tempfile.TemporaryDirectory() as directory:
            with clients([NEW + CHECKPOINT, NEW + "OK\tother-digest\n"]) as state:
                original = native.NativeMemory("fixture-worker", "cell:test", 1)
                with self.assertRaisesRegex(ValueError, "independently witnessed"):
                    original.restart(Path(directory) / "restart")
                self.assertEqual([worker.waits for worker in state.workers], [[2], [2]])
                self.assertTrue(all(stream.closed for stream in state.stderr))

    def test_restart_read_error_keeps_the_original_error_and_closes_new_client(self):
        failure = OSError("checkpoint read unavailable")
        with tempfile.TemporaryDirectory() as directory:
            with clients([NEW + CHECKPOINT, NEW + RESTORE]) as state:
                original = native.NativeMemory("fixture-worker", "cell:test", 1)
                with patch.object(Path, "read_bytes", side_effect=failure):
                    with self.assertRaises(OSError) as caught:
                        original.restart(Path(directory) / "restart")
                self.assertIs(caught.exception, failure)
                self.assertEqual([worker.waits for worker in state.workers], [[2], [2]])
                self.assertTrue(state.stderr[1].closed)

    def test_spawn_error_closes_the_already_owned_stderr_file(self):
        failure = OSError("worker executable unavailable")
        with clients([], spawn_error=failure) as state:
            with self.assertRaises(OSError) as caught:
                native.NativeMemory("fixture-worker", "cell:test", 1)
            self.assertIs(caught.exception, failure)
            self.assertEqual(state.workers, [])
            self.assertEqual(state.readers, [])
            self.assertEqual(len(state.stderr), 1)
            self.assertTrue(state.stderr[0].closed)

    def test_reader_start_error_closes_process_and_files_without_joining_unstarted(
        self,
    ):
        failure = RuntimeError("reader unavailable")
        with clients([NEW], start_error=failure) as state:
            with self.assertRaises(RuntimeError) as caught:
                native.NativeMemory("fixture-worker", "cell:test", 1)
            self.assertIs(caught.exception, failure)
            self.assertEqual(state.workers[0].waits, [2])
            self.assertEqual(state.readers[0].joins, [])
            self.assertTrue(state.workers[0].stdin.closed)
            self.assertTrue(state.workers[0].stdout.closed)
            self.assertTrue(state.stderr[0].closed)

    def test_close_preserves_the_existing_bounded_escalation(self):
        with clients([NEW]) as state:
            memory = native.NativeMemory("fixture-worker", "cell:test", 1)
            memory.process.wait_outcomes = [
                subprocess.TimeoutExpired("fixture-worker", 2),
                subprocess.TimeoutExpired("fixture-worker", 2),
                0,
            ]
            memory.close()
            self.assertEqual(memory.process.waits, [2, 2, 2])
            self.assertEqual(memory.process.signals, ["terminate", "kill"])
            self.assertEqual(state.readers[0].joins, [1])
            self.assertTrue(memory.stderr.closed)

    def test_close_attempts_remaining_files_and_repeats_failure_without_retry(self):
        failure = OSError("stdout close unavailable")
        with clients([NEW]) as state:
            memory = native.NativeMemory("fixture-worker", "cell:test", 1)
            memory.process.stdout.close_error = failure
            with self.assertRaises(native.CleanupError) as first:
                memory.close()
            self.assertEqual(first.exception.errors, (failure,))
            self.assertTrue(memory.process.stdin.closed)
            self.assertTrue(memory.stderr.closed)
            with self.assertRaises(native.CleanupError) as repeated:
                memory.close()
            self.assertIs(repeated.exception, first.exception)
            self.assertEqual(memory.process.waits, [2])
            self.assertEqual(state.readers[0].joins, [1])
            self.assertEqual(memory.process.stdout.close_calls, 1)
            # Finish only this in-memory fixture; production failure remains observable.
            memory.process.stdout.close_error = None
            memory.process.stdout.close()


class TrialOwnershipTests(unittest.TestCase):
    def test_native_construction_error_closes_events(self):
        failure = OSError("native construction unavailable")
        opened = []
        original_open = Path.open

        def open_events(path, *args, **kwargs):
            stream = original_open(path, *args, **kwargs)
            opened.append(stream)
            return stream

        with tempfile.TemporaryDirectory() as directory:
            with (
                patch.object(Path, "open", open_events),
                patch.object(run, "NativeMemory", side_effect=failure),
            ):
                with self.assertRaises(OSError) as caught:
                    run.Trial("fixture-worker", Path(directory) / "trial", "fast", 0)
        self.assertIs(caught.exception, failure)
        self.assertEqual(len(opened), 1)
        self.assertTrue(opened[0].closed)

    def test_body_and_all_cleanup_errors_are_retained(self):
        body = ValueError("ordinary trial setup failure")
        memory_error, anchor_error = OSError("memory close"), OSError("anchor close")
        memory, anchor = Mock(), Mock()
        memory.close.side_effect, anchor.close.side_effect = memory_error, anchor_error
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(run, "NativeMemory", return_value=memory):
                trial = run.Trial(
                    "fixture-worker", Path(directory) / "trial", "fast", 0
                )
            trial.anchor = anchor
            with patch.object(run, "schedule", side_effect=body):
                with self.assertRaises(native.CleanupError) as caught:
                    trial.run()
            self.assertIs(caught.exception.primary, body)
            self.assertIs(caught.exception.__cause__, body)
            self.assertEqual(caught.exception.errors, (memory_error, anchor_error))
            memory.close.assert_called_once_with()
            anchor.close.assert_called_once_with()
            self.assertTrue(trial.raw.closed)
            self.assertIn(repr(body), str(caught.exception))
            self.assertIn(repr(memory_error), str(caught.exception))
            self.assertIn(repr(anchor_error), str(caught.exception))

    def test_cancellation_stays_cancellation_after_all_cleanup_attempts(self):
        interruption = KeyboardInterrupt("controlled caller interruption")
        failure = OSError("memory close")
        memory, anchor = Mock(), Mock()
        memory.close.side_effect = failure
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(run, "NativeMemory", return_value=memory):
                trial = run.Trial(
                    "fixture-worker", Path(directory) / "trial", "fast", 0
                )
            trial.anchor = anchor
            with patch.object(run, "schedule", side_effect=interruption):
                with self.assertRaises(KeyboardInterrupt) as caught:
                    trial.run()
            self.assertIs(caught.exception, interruption)
            self.assertIsInstance(caught.exception.__cause__, native.CleanupError)
            self.assertEqual(caught.exception.__cause__.errors, (failure,))
            memory.close.assert_called_once_with()
            anchor.close.assert_called_once_with()
            self.assertTrue(trial.raw.closed)

    def test_successful_construction_transfers_resources_to_trial_cleanup(self):
        with tempfile.TemporaryDirectory() as directory:
            with clients([NEW, NEW]) as state:
                trial = run.Trial(
                    "fixture-worker", Path(directory) / "trial", "fast", 0
                )
                trial.anchor = native.NativeMemory("fixture-worker", "cell:anchor", 1)
                self.assertFalse(trial.raw.closed)
                self.assertEqual([worker.waits for worker in state.workers], [[], []])
                trial.close()
                trial.close()
                self.assertEqual([worker.waits for worker in state.workers], [[2], [2]])
                self.assertTrue(all(stream.closed for stream in state.stderr))
                self.assertTrue(trial.raw.closed)


if __name__ == "__main__":
    unittest.main()
