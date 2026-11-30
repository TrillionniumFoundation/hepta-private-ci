"""Manufactured synchronous CURRENT snapshots, including owned hard process exit."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import numpy as np
import exact_dag_certificate as E
import paired_world as P
import value_graph as VG
from test_paired_world import fixture


class CurrentSink:
    def __init__(self, directory, lose_ack=False):
        self.directory, self.lose_ack, self.calls = Path(directory), lose_ack, 0

    def __call__(self, prefix):
        self.calls += 1
        arrays = {"hidden": prefix["hidden"]}
        for arm, values in prefix["raw"].items():
            arrays.update({arm + "/" + key: value for key, value in values.items()})
        meta = {k: v for k, v in prefix.items() if k not in ("hidden", "raw")}
        meta["raw_keys"] = {a: sorted(values) for a, values in prefix["raw"].items()}
        arrays["metadata"] = np.frombuffer(P.canonical(meta), dtype=np.uint8)
        temporary = self.directory / ("pending_" + str(self.calls) + ".npz")
        with temporary.open("xb") as stream:
            np.savez(stream, **arrays)
            stream.flush(); os.fsync(stream.fileno())
        os.replace(temporary, self.directory / "CURRENT.npz")
        fd = os.open(self.directory, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
        checkpoint = prefix["checkpoint"]
        if (self.lose_ack and checkpoint["arm"] == P.ARMS[2]
                and checkpoint["stage"] == "HEAD_COMPLETED"):
            raise OSError("manufactured committed-write acknowledgement lost")


def current(directory):
    with np.load(Path(directory) / "CURRENT.npz", allow_pickle=False) as loaded:
        arrays = {key: loaded[key] for key in loaded.files if key != "metadata"}
        meta = json.loads(loaded["metadata"].tobytes())
    return meta, arrays


def invoke(directory, *, hard_exit=False, fail_policy=False, lose_ack=False):
    graph, hidden, heads, pins = fixture()
    work, prefix, sink = {}, {}, CurrentSink(directory, lose_ack)
    original, calls = VG.evaluate, []
    def evaluate(*args):
        calls.append(1)
        if len(calls) == 3 and hard_exit:
            os._exit(23)
        if len(calls) == 3 and fail_policy:
            raise ArithmeticError("manufactured third policy failure")
        return original(*args)
    with patch.object(VG, "evaluate", evaluate):
        try:
            result, raw = P.evaluate_world(graph, hidden, heads, pins, "IID", VG, E,
                work, prefix=prefix, sink=sink)
        except (ArithmeticError, OSError) as error:
            return None, prefix, work, sink.calls, error
    return (result, raw), prefix, work, sink.calls, None


class RetentionTests(unittest.TestCase):
    def setUp(self):
        self.prior = dict(VG.WORK)
        VG.WORK.update({k: 0 for k in VG.WORK})

    def tearDown(self):
        VG.WORK.clear(); VG.WORK.update(self.prior)

    def assert_prefix(self, meta, arrays, third_scores):
        self.assertEqual(set(meta["reports"]), set(P.ARMS[:2]))
        self.assertEqual(set(meta["exact_certificates"]), {P.ARMS[1]})
        self.assertEqual(meta["original_work_delta"]["readout_forward_calls"], 3)
        self.assertEqual(meta["original_work_delta"]["complete_policy_DPs"], 2)
        self.assertEqual(meta["work"]["exact_certificates_completed"], 1)
        for arm in P.ARMS[:2]:
            self.assertEqual(meta["raw_keys"][arm], ["actions", "occupancy", "raw_gap", "scores", "values"])
            self.assertEqual(arrays[arm + "/scores"].shape, (3, 6))
            self.assertEqual(arrays[arm + "/actions"].shape, (3,))
        self.assertEqual(meta["raw_keys"].get(P.ARMS[2]), ["scores"] if third_scores else None)
        self.assertIsNone(meta["result"])
        self.assertNotIn("paired_kernel_completed", meta["work"])

    def test_third_policy_failure_preserves_two_full_arms_and_third_scores(self):
        with tempfile.TemporaryDirectory() as directory:
            result, prefix, work, _, error = invoke(directory, fail_policy=True)
            meta, arrays = current(directory)
        self.assertIsNone(result)
        self.assertIsInstance(error, ArithmeticError)
        self.assert_prefix(meta, arrays, True)
        self.assertEqual(meta["checkpoint"]["stage"], "WORLD_FAILED")
        self.assertEqual(meta["error"]["at_checkpoint"]["stage"], "POLICY_STARTED")
        self.assertEqual((work["head_calls_completed"], work["hard_policy_DPs_completed"]), (3, 2))
        self.assertEqual(set(prefix["raw"]), set(P.ARMS))

    def test_hard_exit_keeps_prefix_without_return_or_exception_handler(self):
        with tempfile.TemporaryDirectory() as directory:
            child = subprocess.run([sys.executable, "-B", __file__, "--hard-exit", directory],
                capture_output=True, timeout=20, check=False)
            meta, arrays = current(directory)
        self.assertEqual((child.returncode, child.stdout, child.stderr), (23, b"", b""))
        self.assert_prefix(meta, arrays, True)
        self.assertEqual(meta["checkpoint"]["stage"], "POLICY_STARTED")
        self.assertIsNone(meta["error"])
        self.assertEqual(meta["work"]["hard_policy_DPs_attempted"], 3)

    def test_sink_lost_ack_is_not_retried_or_overwritten_as_scientific_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            result, prefix, work, calls, error = invoke(directory, lose_ack=True)
            meta, arrays = current(directory)
        self.assertIsNone(result)
        self.assertIsInstance(error, OSError)
        self.assert_prefix(meta, arrays, True)
        self.assertEqual(meta["checkpoint"]["stage"], "HEAD_COMPLETED")
        self.assertEqual(calls, work["retention_checkpoints_attempted"])
        self.assertEqual(work["retention_checkpoints_returned"], calls - 1)
        self.assertEqual(work["retention_callback_errors"], 1)
        self.assertTrue(prefix["error"]["sink_acknowledgement_unknown"])
        self.assertEqual(work["hard_policy_DPs_attempted"], 2)

    def test_success_preserves_exact_arrays_with_original_three_head_cost(self):
        with tempfile.TemporaryDirectory() as directory:
            returned, _, work, calls, error = invoke(directory)
            meta, arrays = current(directory)
        self.assertIsNone(error)
        result, raw = returned
        self.assertEqual(meta["result"], result)
        self.assertEqual(meta["checkpoint"]["stage"], "WORLD_COMPLETED")
        self.assertEqual((work["head_calls_completed"], work["hard_policy_DPs_completed"],
            work["exact_certificates_completed"]), (3, 3, 2))
        self.assertEqual((VG.WORK["readout_forward_calls"], VG.WORK["hidden_forward_calls"]), (3, 0))
        self.assertEqual(calls, work["retention_checkpoints_returned"])
        for arm in P.ARMS:
            for key, values in raw[arm].items():
                self.assertEqual(arrays[arm + "/" + key].tobytes(), values.tobytes())
        self.assertFalse(result["raw_arrays_durably_retained"])


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--hard-exit":
        invoke(sys.argv[2], hard_exit=True)
        raise AssertionError("hard exit did not occur")
    unittest.main()
