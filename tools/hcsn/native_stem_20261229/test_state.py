"""Native checkpoint admission, state commit and actual process recovery."""

import copy
import json
import os
from pathlib import Path
import platform
import signal
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from tools.hcsn.native_stem_20261229 import state
from tools.hcsn.native_stem_20261229.cli import REQUEST_SCHEMA


ROOT = Path(__file__).resolve().parents[3]


@unittest.skipUnless(platform.system() == "Linux" and platform.machine() in ("x86_64", "AMD64"),
                     "retained HIA phase requires Linux x86-64")
class NativeStateTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="hcsn-native-state-test-")
        self.addCleanup(self.temporary.cleanup)
        self.directory = Path(self.temporary.name)
        self.session = state.NativeSession(session_id="test-session", branch_id="main")
        self.addCleanup(self.session.close)
        self.boundary = self.session.inspect()["state_words"][2]

    def save(self, name="checkpoint.json"):
        path = self.directory / name
        reference = self.session.checkpoint(path, expected_next_event_index=
                                             self.session.inspect()["next_event_index"])
        return path, reference

    def test_restore_fork_and_detached_views(self):
        controls = [[i * 1000, self.boundary] for i in range(32)]
        self.session.advance(controls[:7], expected_next_event_index=0)
        path, reference = self.save()
        baseline = self.session.advance(controls[7:], expected_next_event_index=7)
        with state.NativeSession.restore(path, expected=reference) as restored:
            self.assertEqual(restored.advance(controls[7:], expected_next_event_index=7), baseline)
            self.assertEqual(restored.inspect(), self.session.inspect())
            self.assertEqual(restored.native_calls, 25)
        with state.NativeSession.fork(path, expected=reference, branch_id="alternative") as fork:
            self.assertEqual(fork.advance(controls[7:], expected_next_event_index=7), baseline)
            before = fork.inspect()
            self.assertEqual((before["generation"], before["forked_from"]), (1, reference))
            before["state_words"][0] += 1
            self.assertNotEqual(before, fork.inspect())
            fork_path = self.directory / "fork.json"
            fork_ref = fork.checkpoint(fork_path, expected_next_event_index=32)
        with state.NativeSession.restore(fork_path, expected=fork_ref) as restored_fork:
            self.assertEqual(restored_fork.inspect()["forked_from"], reference)
        self.assertEqual(self.session.native_calls, 32)

    def test_invalid_batch_and_stale_cursor_do_not_mutate_state(self):
        original = self.session.inspect()
        bad_batches = [[[0, self.boundary], [True, self.boundary]],
                       [[0, self.boundary], [9 * state.native.Q24, self.boundary]],
                       [[0, self.boundary - 100 * state.native.Q24]],
                       [[0, self.boundary, 0]], [[0.0, self.boundary]]]
        for controls in bad_batches:
            with self.subTest(controls=controls):
                with self.assertRaises(ValueError):
                    self.session.advance(controls, expected_next_event_index=0)
        with self.assertRaisesRegex(ValueError, "stale event cursor"):
            self.session.advance([[0, self.boundary]], expected_next_event_index=1)
        self.assertEqual(self.session.inspect(), original)
        self.assertEqual(self.session.native_calls, 0)

    def test_native_failure_discards_completed_batch_prefix(self):
        original = self.session.inspect()
        real_step = self.session._phase.step_words
        def interrupt_second(words, drive, target):
            if self.session.native_calls == 1:
                raise ArithmeticError("injected failure after one actual native call")
            return real_step(words, drive, target)
        with patch.object(self.session._phase, "step_words", side_effect=interrupt_second):
            with self.assertRaisesRegex(ArithmeticError, "injected failure"):
                self.session.advance([[0, self.boundary]] * 3, expected_next_event_index=0)
        self.assertEqual(self.session.inspect(), original)
        self.assertEqual(self.session.native_calls, 1)
        self.assertEqual(len(self.session.advance([[0, self.boundary]], expected_next_event_index=0)), 1)
        self.assertEqual(self.session.native_calls, 2)

    def test_damaged_table_rejected_before_ffi_and_session_closed(self):
        original = self.session.inspect()
        raw = self.session._phase._table.raw
        self.session._phase._table[0] = bytes([raw[0] ^ 1])
        with patch.object(self.session._phase, "_native", side_effect=AssertionError("FFI forbidden")):
            with self.assertRaisesRegex(ValueError, "table changed; session closed"):
                self.session.advance([[0, self.boundary]], expected_next_event_index=0)
        self.assertEqual(self.session.inspect(), original)
        self.assertEqual(self.session.native_calls, 0)
        with self.assertRaisesRegex(ValueError, "session closed"):
            self.session.advance([[0, self.boundary]], expected_next_event_index=0)

    def test_table_change_after_one_actual_step_stops_batch(self):
        original = self.session.inspect()
        real_step = self.session._phase.step_words
        def change_after_native(words, drive, target):
            result = real_step(words, drive, target)
            raw = self.session._phase._table.raw
            self.session._phase._table[0] = bytes([raw[0] ^ 1])
            return result
        with patch.object(self.session._phase, "step_words", side_effect=change_after_native):
            with self.assertRaisesRegex(ValueError, "table changed; session closed"):
                self.session.advance([[0, self.boundary]] * 3, expected_next_event_index=0)
        self.assertEqual(self.session.inspect(), original)
        self.assertEqual(self.session.native_calls, 1)
        with self.assertRaisesRegex(ValueError, "session closed"):
            self.session.checkpoint(self.directory / "damaged.json", expected_next_event_index=0)

    def test_conservative_domain_failure_and_closed_session(self):
        with state.NativeSession(session_id="edge", branch_id="main",
                                  initial_words=[31 * state.native.Q24,
                                                 16 * state.native.Q24, self.boundary]) as edge:
            before = edge.inspect()
            with self.assertRaisesRegex(ValueError, "conservative next-state room"):
                edge.advance([[8 * state.native.Q24, self.boundary]], expected_next_event_index=0)
            self.assertEqual(edge.inspect(), before)
            self.assertEqual(edge.native_calls, 0)
        with self.assertRaisesRegex(ValueError, "session closed"):
            edge.advance([[0, self.boundary]], expected_next_event_index=0)
        with self.assertRaisesRegex(ValueError, "session closed"):
            edge.checkpoint(self.directory / "closed.json", expected_next_event_index=0)

    def test_checkpoint_mutations_rejected_before_native_load(self):
        self.session.advance([[0, self.boundary]], expected_next_event_index=0)
        path, reference = self.save()
        original = json.loads(path.read_bytes())
        cases = []
        for key, value in (("schema", "v99"), ("extra", 1), ("next_event_index", True),
                           ("next_event_index", -1), ("generation", 1),
                           ("branch_id", "../outside"), ("last_output_words", None)):
            mutated = copy.deepcopy(original)
            mutated[key] = value
            cases.append(mutated)
        for field in ("native_sha256", "profile_sha256", "table_sha256", "driver_source_sha256"):
            mutated = copy.deepcopy(original)
            mutated["kernel_binding"][field] = "0" * 64
            cases.append(mutated)
        for index, value in ((0, 2**63), (1, True), (2, 0), (3, 0),
                             (4, state.native.Q24 + 1), (6, 33), (7, 31)):
            mutated = copy.deepcopy(original)
            mutated["last_output_words"][index] = value
            cases.append(mutated)
        mutated = copy.deepcopy(original)
        mutated["state_words"][0] += 1
        cases.append(mutated)
        for index, mutated in enumerate(cases):
            with self.subTest(index=index):
                raw = state.encoded(mutated)
                bad_path = self.directory / ("bad-" + str(index) + ".json")
                bad_path.write_bytes(raw)
                expected = dict(reference, checkpoint_sha256=state.digest(raw))
                with patch.object(state.native, "HIAQ24Phase", side_effect=AssertionError("native load forbidden")):
                    with self.assertRaises(ValueError):
                        state.NativeSession.restore(bad_path, expected=expected)

    def test_reference_digest_duplicate_keys_and_bounded_regular_files(self):
        path, reference = self.save()
        for field, value in (("checkpoint_sha256", "0" * 64), ("session_id", "other"),
                             ("branch_id", "other"), ("generation", 1), ("next_event_index", 1)):
            with self.subTest(field=field):
                with patch.object(state.native, "HIAQ24Phase", side_effect=AssertionError("native load forbidden")):
                    with self.assertRaises(ValueError):
                        state.NativeSession.restore(path, expected=dict(reference, **{field: value}))
        duplicate = self.directory / "duplicate.json"
        raw = path.read_bytes().replace(b'"generation":0', b'"generation":0,"generation":0')
        duplicate.write_bytes(raw)
        with self.assertRaisesRegex(ValueError, "duplicate JSON key"):
            state.NativeSession.restore(duplicate, expected=dict(reference, checkpoint_sha256=state.digest(raw)))
        linked = self.directory / "symlink.json"
        linked.symlink_to(path)
        with self.assertRaises(OSError):
            state.NativeSession.restore(linked, expected=reference)
        hardlink = self.directory / "hardlink.json"
        os.link(path, hardlink)
        with self.assertRaisesRegex(ValueError, "single-link regular"):
            state.NativeSession.restore(path, expected=reference)
        hardlink.unlink()
        large = self.directory / "large.json"
        large.write_bytes(b" " * (state.MAX_CHECKPOINT_BYTES + 1))
        with self.assertRaisesRegex(ValueError, "single-link regular"):
            state.NativeSession.restore(large, expected=reference)

    def test_publication_preserves_existing_bytes_and_recovery(self):
        path, reference = self.save()
        original = path.read_bytes()
        self.session.advance([[0, self.boundary]], expected_next_event_index=0)
        with self.assertRaises(FileExistsError):
            self.session.checkpoint(path, expected_next_event_index=1)
        self.assertEqual(path.read_bytes(), original)
        with state.NativeSession.restore(path, expected=reference) as recovered:
            self.assertEqual(recovered.inspect()["next_event_index"], 0)
        self.assertFalse(list(self.directory.glob(".hia-state-*")))
        with self.assertRaisesRegex(ValueError, "stale event cursor"):
            self.session.checkpoint(self.directory / "stale.json", expected_next_event_index=0)

    def test_independent_process_restores_exact_native_words(self):
        prefix = [[i * 210000, self.boundary] for i in range(17)]
        suffix = [[-i * 170000, self.boundary] for i in range(47)]
        self.session.advance(prefix, expected_next_event_index=0)
        path, reference = self.save()
        expected = self.session.advance(suffix, expected_next_event_index=17)
        request = self.directory / "request.json"
        request.write_bytes(state.encoded(dict(schema=REQUEST_SCHEMA, operation="resume",
                                               checkpoint=str(path), reference=reference, controls=suffix)))
        output = self.directory / "worker"
        completed = subprocess.run([sys.executable, "-B", "-m", "tools.hcsn.native_stem_20261229.cli",
                                    "--request", str(request), "--output", str(output)],
                                   cwd=ROOT, capture_output=True, text=True, timeout=30)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        trace = json.loads((output / "TRACE.json").read_bytes())
        receipt = json.loads((output / "RECEIPT.json").read_bytes())
        self.assertEqual(trace["outputs"], expected)
        self.assertEqual(receipt["native_calls"], len(suffix))
        self.assertEqual(receipt["committed_steps"], len(suffix))
        self.assertFalse(receipt["independent_native_refinement_proved"])
        self.assertEqual(json.loads((output / "CHECKPOINT.json").read_bytes()), self.session.inspect())

    def test_process_killed_after_native_work_recovers_published_checkpoint(self):
        self.session.advance([[0, self.boundary]] * 3, expected_next_event_index=0)
        path, reference = self.save()
        original = path.read_bytes()
        request_path = self.directory / "crash-request.json"
        controls = [[i * 330000, self.boundary] for i in range(23)]
        request_path.write_bytes(state.encoded(dict(checkpoint=str(path), reference=reference,
                                                    controls=controls)))
        marker = self.directory / "native-before-kill.json"
        program = """
import json, os, signal, sys, tempfile
from pathlib import Path
from tools.hcsn.native_stem_20261229.state import NativeSession, encoded, publish_new
tempfile.tempdir=str(Path(sys.argv[1]).parent)
request=json.loads(Path(sys.argv[1]).read_bytes())
with NativeSession.restore(request['checkpoint'], expected=request['reference']) as session:
    outputs=session.advance(request['controls'][:5], expected_next_event_index=3)
    publish_new(sys.argv[2], encoded(dict(native_calls=session.native_calls, outputs=outputs)))
    os.kill(os.getpid(), signal.SIGKILL)
"""
        completed = subprocess.run([sys.executable, "-B", "-c", program,
                                    str(request_path), str(marker)], cwd=ROOT,
                                   capture_output=True, timeout=30)
        self.assertEqual(completed.returncode, -signal.SIGKILL, completed.stderr)
        observed = json.loads(marker.read_bytes())
        self.assertEqual(observed["native_calls"], 5)
        self.assertEqual(path.read_bytes(), original)
        expected = self.session.advance(controls, expected_next_event_index=3)
        self.assertEqual(observed["outputs"], expected[:5])
        with state.NativeSession.restore(path, expected=reference) as recovered:
            self.assertEqual(recovered.advance(controls, expected_next_event_index=3), expected)
            self.assertEqual(recovered.inspect(), self.session.inspect())

    def test_real_partial_write_never_publishes_truncated_checkpoint(self):
        target = self.directory / "write-failure.json"
        program = """
import errno, resource, signal, sys
from tools.hcsn.native_stem_20261229.state import NativeSession
with NativeSession(session_id='write-failure', branch_id='main') as session:
    signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
    resource.setrlimit(resource.RLIMIT_FSIZE, (128,128))
    try:
        session.checkpoint(sys.argv[1], expected_next_event_index=0)
    except OSError as error:
        print(error.errno, flush=True)
        raise SystemExit(73 if error.errno == errno.EFBIG else 74)
raise SystemExit(75)
"""
        completed = subprocess.run([sys.executable, "-B", "-c", program, str(target)],
                                   cwd=ROOT, capture_output=True, text=True, timeout=30)
        self.assertEqual(completed.returncode, 73, completed.stderr)
        self.assertEqual(completed.stdout.strip(), "27")
        self.assertFalse(target.exists())
        self.assertFalse(list(self.directory.glob(".hia-state-*")))


if __name__ == "__main__":
    unittest.main(verbosity=2)
