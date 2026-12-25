"""Real HIA memory tests with an independent deque oracle and fresh-process replay."""
import argparse
import base64
import ctypes as ct
from hashlib import sha256
import json
import os
from pathlib import Path
import random
import struct
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

from adapter import GUARD, _guarded, pack_words
from mem_phase_adapter import PhaseKernel, PhaseRing
from mem_phase_reference import CAPACITY, MAGIC, MAX_WORD, Q, PhaseMemoryReference

IMAGE = Path("/tmp/c484-vector/mem_phase_native_v1/mem_phase.so")
PIN = "11478bb4b93ea8f4632d94e9fa96fc4a4f69c9e583c72f6f78a2235d30f797ae"
PROCESS_PIN = sha256(Path("/proc/self/exe").read_bytes()).hexdigest()


def words(raw):
    return list(struct.unpack("<" + "Q" * (len(raw) // 8), raw))


def set_word(raw, index, value):
    out = bytearray(raw)
    struct.pack_into("<Q", out, 8 * index, value)
    return bytes(out)


class MemoryCases(unittest.TestCase):
    direct_abi_calls = 0
    recovery_native_calls = 0
    @classmethod
    def setUpClass(cls):
        cls.kernel = PhaseKernel(IMAGE, selected_image_sha256=PIN,
                                 selected_process_image_sha256=PROCESS_PIN)

    def test_exact_deque_random_timeline_full_width_and_gaps(self):
        randomizer = random.Random(207168)
        for width in (1, 4, 64):
            actual = PhaseRing(self.kernel, width, 3600)
            expected = PhaseMemoryReference(width, 3600)
            tick = 0
            for index in range(800):
                tick += 7201 if index in (169, 503) else 3600
                row = [randomizer.randrange(2 * Q + 1) for _ in range(width)]
                if index % 31 == 0:
                    row[0] = 0
                if index % 37 == 0:
                    row[-1] = 2 * Q
                self.assertEqual(actual.step(tick, row), expected.step(tick, row), (width, index))
            header = words(actual._state)[:8]
            self.assertEqual(header[:4], [MAGIC, width, 3600, tick])
            self.assertEqual(header[6:], [2, 0])

    def test_warmup_exact_target_phase_and_multiple_wraps(self):
        ring = PhaseRing(self.kernel, 1, 1)
        for index in range(505):
            value = ring.step(index, [index])
            if index < 167:
                self.assertEqual(value, [0, index + 1, index + 1, 0, Q, Q])
            else:
                self.assertEqual(value, [1, 168, (index + 1) % 168, 0, index - 167, index - 162])
        self.assertEqual(ring.step(999, [1000]), [0, 1, 1, 1, Q, Q])
        for index in range(1, 168):
            value = ring.step(999 + index, [1000 + index])
        self.assertEqual(value, [1, 168, 0, 1, 1000, 1005])

    def test_all_core_rejections_preserve_both_writable_buffers(self):
        empty = bytes(8 * (8 + 168))
        current = pack_words([Q])
        output = b"\xa5" * 48 + b"tail!"
        initial = self.kernel.call_raw(10, 1, 3, empty, current, output)
        self.assertTrue(initial.ok)
        valid = initial.state
        invalid_states = [set_word(valid, 0, MAGIC + 1), set_word(valid, 1, 2),
                          set_word(valid, 2, 4), set_word(valid, 4, 0), set_word(valid, 4, 169),
                          set_word(valid, 5, 2), set_word(valid, 5, 168), set_word(valid, 7, 1),
                          set_word(valid, len(valid) // 8 - 1, 2 * Q + 1),
                          set_word(empty, 8, 1)]
        cases = [(13, 0, 3, valid, current, output, 1), (13, 65, 3, valid, current, output, 1),
                 (13, 1, 0, valid, current, output, 1), (13, 1, 3, valid[:-1], current, output, 1),
                 (13, 1, 3, valid, current[:-1], output, 1), (13, 1, 3, valid, current, output[:47], 2),
                 (13, 1, 3, valid, pack_words([2 * Q + 1]), output, 4),
                 (13, 1, 3, valid, pack_words([MAX_WORD]), output, 4),
                 (10, 1, 3, valid, current, output, 5), (9, 1, 3, valid, current, output, 5),
                 (14, 1, 3, set_word(valid, 6, MAX_WORD), current, output, 6)]
        cases += [(13, 1, 3, state, current, output, 3) for state in invalid_states]
        for index, (tick, width, period, state, row, out, code) in enumerate(cases):
            with self.subTest(index=index):
                answer = self.kernel.call_raw(tick, width, period, state, row, out)
                self.assertEqual((answer.wrapper_status, answer.core_status), (0, code))
                self.assertEqual((answer.state, answer.output), (state, out))
        accepted = self.kernel.call_raw(13, 1, 3, valid, current, output)
        self.assertTrue(accepted.ok)
        self.assertEqual(accepted.output[-5:], b"tail!")

    def test_u64_clock_and_gap_counter_boundaries(self):
        owner = PhaseRing(self.kernel, 1, MAX_WORD)
        self.assertEqual(owner.step(0, [0])[:4], [0, 1, 1, 0])
        self.assertEqual(owner.step(MAX_WORD, [2 * Q])[:4], [0, 2, 2, 0])
        with self.assertRaisesRegex(ValueError, "Core=5"):
            owner.step(MAX_WORD, [Q])
        near = PhaseRing(self.kernel, 1, 1)
        near.step(MAX_WORD - 1, [Q])
        self.assertEqual(near.step(MAX_WORD, [Q])[:4], [0, 2, 2, 0])
        state = PhaseRing(self.kernel, 1, 3)
        state.step(10, [Q])
        saturated = set_word(state._state, 6, MAX_WORD)
        accepted = self.kernel.call_raw(13, 1, 3, saturated, pack_words([Q]), bytes(48))
        self.assertTrue(accepted.ok)
        self.assertEqual(words(accepted.output)[3], MAX_WORD)

    def test_foreign_wrapper_alias_null_and_extent_rejections(self):
        raw = bytes(8 * (8 + 168))
        state, current, output = [_guarded(value) for value in (raw, pack_words([Q]) + bytes(40), bytes(48))]
        before = tuple(bytes(b) for b in (state, current, output))
        s, x, y = (ct.byref(b, GUARD) for b in (state, current, output))
        cases = [(s, len(raw), x, 8, s, 48),
                 (s, len(raw), s, 8, y, 48),
                 (s, len(raw), x, 8, x, 48),
                 (None, len(raw), x, 8, y, 48),
                 (s, len(raw), None, 8, y, 48),
                 (s, len(raw), x, 8, None, 48),
                 (s, (1 << 20) + 1, x, 8, y, 48),
                 (s, len(raw), x, (1 << 20) + 1, y, 48),
                 (s, len(raw), x, 8, y, (1 << 20) + 1)]
        for arguments in cases:
            status = self.kernel._call(0, 1, 1, *arguments)
            type(self).direct_abi_calls += 1
            self.assertNotEqual(status >> 32, 0)
            self.assertEqual(tuple(bytes(b) for b in (state, current, output)), before)

    def test_snapshot_replay_in_fresh_process(self):
        ring = PhaseRing(self.kernel, 4, 3600)
        for index in range(231):
            ring.step(index * 3600, [index, Q, 2 * Q - index, index * 7])
        snapshot = ring.snapshot()
        inputs = [(index * 3600 + (1 if index >= 351 else 0), [index, Q, 2 * Q - index, index * 7])
                  for index in range(231, 569)]
        restored = PhaseRing.restore(self.kernel, json.loads(json.dumps(snapshot)))
        expected = [ring.step(tick, row) for tick, row in inputs]
        self.assertEqual([restored.step(tick, row) for tick, row in inputs], expected)
        self.assertEqual(restored.snapshot(), ring.snapshot())
        with tempfile.TemporaryDirectory(prefix="mem-phase-recovery-") as directory:
            job = Path(directory) / "job.json"
            job.write_text(json.dumps({"snapshot": snapshot, "inputs": inputs, "image": str(IMAGE),
                                       "image_pin": PIN, "process_pin": PROCESS_PIN}))
            run = subprocess.run([sys.executable, "-B", str(Path(__file__).resolve()), "--replay", str(job)],
                                 text=True, capture_output=True, timeout=15)
        self.assertEqual(run.returncode, 0, run.stderr)
        actual = json.loads(run.stdout)
        self.assertNotEqual(actual["pid"], os.getpid())
        type(self).recovery_native_calls += actual["native_calls"]
        self.assertEqual(actual["outputs"], expected)
        self.assertEqual(actual["snapshot"], ring.snapshot())
        self.assertTrue(actual["image_observation"]["selected_export_mapping_matches_owned_image"])

    def test_snapshot_bounds_schema_integrity_and_state_validation(self):
        owner = PhaseRing(self.kernel, 1, 1)
        owner.step(5, [Q])
        valid = owner.snapshot()
        cases = [dict(valid, schema="unknown"), dict(valid, extra=True), dict(valid, features=True),
                 dict(valid, features=65), dict(valid, period=0), dict(valid, primary_image_sha256="0" * 64),
                 dict(valid, state_sha256="0" * 64), dict(valid, state_base64="x" * (1 << 20))]
        bad_state = set_word(owner._state, 7, 1)
        cases.append(dict(valid, state_base64=base64.b64encode(bad_state).decode(), state_sha256=sha256(bad_state).hexdigest()))
        for case in cases:
            with self.assertRaises(ValueError):
                PhaseRing.restore(self.kernel, case)
        self.assertEqual(owner.snapshot(), valid)
        empty = PhaseRing(self.kernel, 64, 1)
        self.assertEqual(PhaseRing.restore(self.kernel, empty.snapshot()).snapshot(), empty.snapshot())

    def test_owner_busy_and_uncertain_call_cannot_reuse_state(self):
        ring = PhaseRing(self.kernel, 1, 1)
        entered, release = threading.Event(), threading.Event()
        original = self.kernel.call_raw
        observed, failures = [], []

        def held(*args):
            entered.set()
            if not release.wait(3):
                raise RuntimeError("test synchronization timed out")
            return original(*args)

        def run():
            try:
                observed.append(ring.step(0, [Q]))
            except BaseException as error:
                failures.append(repr(error))

        with patch.object(self.kernel, "call_raw", side_effect=held):
            worker = threading.Thread(target=run)
            worker.start()
            try:
                self.assertTrue(entered.wait(3))
                with self.assertRaisesRegex(RuntimeError, "already in use"):
                    ring.step(1, [Q])
                with self.assertRaisesRegex(RuntimeError, "already in use"):
                    ring.snapshot()
            finally:
                release.set()
                worker.join(timeout=3)
        self.assertFalse(worker.is_alive())
        self.assertEqual(failures, [])
        self.assertEqual(observed, [[0, 1, 1, 0, Q, Q]])
        with patch.object(self.kernel, "call_raw", side_effect=OSError("injected unknown transport failure")):
            with self.assertRaises(OSError):
                ring.step(1, [Q])
        with self.assertRaisesRegex(RuntimeError, "uncertain"):
            ring.step(1, [Q])
        with self.assertRaisesRegex(RuntimeError, "uncertain"):
            ring.snapshot()

    def test_invalid_scalar_before_use_and_known_rejection_remain_distinct(self):
        owner = PhaseRing(self.kernel, 1, 1)
        before = owner.snapshot()
        for value in (-1, True, 1.5, MAX_WORD + 1):
            with self.assertRaises(ValueError):
                owner.step(value, [Q])
        self.assertEqual(owner.snapshot(), before)
        owner.step(7, [Q])
        current = owner.snapshot()
        with self.assertRaisesRegex(ValueError, "Core=5"):
            owner.step(6, [Q])
        self.assertEqual(owner.snapshot(), current)
        self.assertEqual(owner.step(8, [Q])[:4], [0, 2, 2, 0])

    def test_post_native_decode_failure_poisoned_before_state_publication(self):
        owner = PhaseRing(self.kernel, 1, 1)
        before, calls = owner._state, self.kernel.calls
        with patch("mem_phase_adapter.struct.unpack", side_effect=MemoryError("injected post-native decode failure")):
            with self.assertRaisesRegex(MemoryError, "post-native"):
                owner.step(0, [Q])
        self.assertEqual(self.kernel.calls, calls + 1)
        self.assertEqual(owner._state, before)
        self.assertTrue(owner._poisoned)
        with self.assertRaisesRegex(RuntimeError, "uncertain"):
            owner.step(1, [Q])
        with self.assertRaisesRegex(RuntimeError, "uncertain"):
            owner.snapshot()
        self.assertEqual(self.kernel.calls, calls + 1)

    def test_primary_image_owner_and_wrong_host_pins(self):
        observation = self.kernel.image_observation
        self.assertEqual(observation["primary_image_sha256"], PIN)
        self.assertEqual(observation["export"], "mem_phase_step")
        self.assertFalse(observation["whole_runtime_attested"])
        self.assertFalse(observation["ordinary_source_or_final_use_granted"])
        with self.assertRaises(ValueError):
            PhaseKernel(IMAGE, selected_image_sha256="1" * 64, selected_process_image_sha256=PROCESS_PIN)
        with self.assertRaises(ValueError):
            PhaseKernel(IMAGE, selected_image_sha256=PIN, selected_process_image_sha256="2" * 64)
        with tempfile.TemporaryDirectory(prefix="mem-phase-path-") as directory:
            path = Path(directory) / "memory.so"
            path.write_bytes(IMAGE.read_bytes())
            held = PhaseKernel(path, selected_image_sha256=PIN, selected_process_image_sha256=PROCESS_PIN)
            self.assertIs(held._owner, self.kernel._owner)
            path.write_bytes(b"replaced")
            path.unlink()
            self.assertEqual(PhaseRing(held, 1, 1).step(0, [Q]), [0, 1, 1, 0, Q, Q])


def replay(path):
    job = json.loads(path.read_text())
    kernel = PhaseKernel(job["image"], selected_image_sha256=job["image_pin"],
                         selected_process_image_sha256=job["process_pin"])
    state = PhaseRing.restore(kernel, job["snapshot"])
    outputs = [state.step(tick, row) for tick, row in job["inputs"]]
    print(json.dumps({"pid": os.getpid(), "outputs": outputs, "snapshot": state.snapshot(),
                      "image_observation": kernel.image_observation, "native_calls": kernel.calls}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--replay", type=Path)
    parser.add_argument("--image", type=Path, default=IMAGE)
    args, remaining = parser.parse_known_args()
    IMAGE = args.image
    if args.replay:
        replay(args.replay)
    else:
        run = unittest.main(argv=[sys.argv[0], *remaining], exit=False).result
        print(json.dumps({"tests_run": run.testsRun, "failures": len(run.failures), "errors": len(run.errors),
                          "passed": run.wasSuccessful(), "parent_guarded_native_calls": getattr(getattr(MemoryCases, "kernel", None), "calls", 0),
                          "direct_abi_rejection_calls": MemoryCases.direct_abi_calls,
                          "recovery_native_calls": MemoryCases.recovery_native_calls,
                          "real_task_data_used": False}))
        sys.exit(0 if run.wasSuccessful() else 1)
