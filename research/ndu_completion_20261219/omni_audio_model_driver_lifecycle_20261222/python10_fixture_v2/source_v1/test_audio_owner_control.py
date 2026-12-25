"""Filesystem/control fixtures only; zero model, Torch, actual Owner or kernel-limit edits."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from audio_mailbox import Mailbox, canonical
from audio_owner_control import AudioOwnerControl
from audio_endpoint import PROFILE
from audio_memory import PROFILE as MEMORY_PROFILE, completed_memory

class AudioOwnerControlCases(unittest.TestCase):
    def fixture(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name) / "audio_control"
        root.mkdir(mode=0o700)
        box = Mailbox(root)
        self.addCleanup(box.close)
        return root, box

    def control(self, root):
        value = AudioOwnerControl(root, "fixture", "1" * 64, "2" * 40)
        self.addCleanup(value.close)
        return value

    def test_closed_marker_after_complete_bytes(self):
        _, box = self.fixture()
        value = {"nested": {"z": [1, 2], "a": "audio"}, "a": 1}
        written = box.write("REQUEST.json", value)
        self.assertEqual(box.read("REQUEST.json"), (value, written))
        self.assertGreater(box.read_bytes, written["bytes"])

    def test_partial_body_is_not_committed_or_overwritten(self):
        root, box = self.fixture()
        (root / "REQUEST.json").write_bytes(b'{"partial":')
        self.assertIsNone(box.read("REQUEST.json"))
        with self.assertRaises(FileExistsError):
            box.write("REQUEST.json", {"complete": True})
        self.assertEqual((root / "REQUEST.json").read_bytes(), b'{"partial":')
        self.assertFalse((root / "REQUEST.json.closed").exists())

    def test_same_run_cancellation_only(self):
        root, box = self.fixture()
        box.write("CANCEL.json", {"schema": PROFILE + ".cancel", "run_id": "other",
                                  "reason": "host_cancelled"})
        control = self.control(root)
        with self.assertRaisesRegex(ValueError, "audio_cancellation_for_this_owner"):
            control.poll(7)

    def test_ready_pid_must_be_the_actual_owner_argument(self):
        root, box = self.fixture()
        box.write("READY.json", {"schema": PROFILE + ".ready", "run_id": "fixture", "pid": 8,
            "source_freeze_sha256": "1" * 64, "source_publication": "2" * 40})
        control = self.control(root)
        with self.assertRaisesRegex(ValueError, "ready_from_the_actual_owned_child"):
            control.poll(7)
        self.assertFalse((root / "OWNER_READY.json.closed").exists())

    def test_wait_exit_zero_without_echild_is_not_terminal(self):
        root, box = self.fixture()
        control = self.control(root)
        science = root.parent / "science"
        science.mkdir()
        row = {"started": True, "actual_wait_exit": 0, "terminal_unreaped": {"si_status": 0},
               "descendants": {"complete": False, "final_waitid": None},
               "errors": ["original primary error"], "passed": False}
        control.finish(row, None, science, False)
        terminal, _ = box.read("OWNER_TERMINAL.json")
        self.assertFalse(terminal["process_terminal_observed"])
        self.assertFalse(terminal["succeeded"])
        self.assertEqual(terminal["original_owned_run"]["errors"], ["original primary error"])

    def test_complete_wait_is_not_model_success(self):
        root, box = self.fixture()
        control = self.control(root)
        science = root.parent / "science"
        science.mkdir()
        row = {"started": True, "actual_wait_exit": -9, "terminal_unreaped": {"si_status": 9},
               "descendants": {"complete": True, "final_waitid": "ECHILD", "observed": []},
               "passed": False, "errors": ["timed out"], "timed_out": True}
        control.finish(row, None, science, False)
        terminal, _ = box.read("OWNER_TERMINAL.json")
        self.assertTrue(terminal["process_terminal_observed"])
        self.assertFalse(terminal["succeeded"])
        self.assertIsNone(terminal["consumed_token_slots"])

    def test_real_file_symlink_is_rejected(self):
        root, box = self.fixture()
        other = root.parent / "other"
        other.write_bytes(canonical({"value": "not a mailbox member"}))
        os.chmod(other, 0o600)
        os.symlink(other, root / "REQUEST.json")
        marker = root / "REQUEST.json.closed"
        marker.write_bytes(b"")
        os.chmod(marker, 0o600)
        with self.assertRaises(OSError):
            box.read("REQUEST.json")
        self.assertEqual(other.read_bytes(), canonical({"value": "not a mailbox member"}))

    def test_reaped_cumulative_peak_requires_original_wait(self):
        # Scalar fixtures check projection only, not a real model/kernel qualification.
        base = {"profile": MEMORY_PROFILE, "kind": "ready_observation",
                "device_total_bytes": 2048, "ready_process_peak_bytes": 4096}
        ready = {"memory": base}
        attached = {**base, "load_observed_host_charge_bytes": 5120}
        row = {"started": True, "actual_wait_exit": 0, "terminal_unreaped": {},
               "descendants": {"complete": False, "final_waitid": None},
               "reaped_children_cumulative_peak_rss_bytes": 16384}
        with self.assertRaisesRegex(ValueError, "memory_requires_original_wait_and_echild"):
            completed_memory(ready, attached, row)
        row["descendants"] = {"complete": True, "final_waitid": "ECHILD"}
        observed = completed_memory(ready, attached, row)
        self.assertEqual(observed["charged_memory_bytes"], 18432)
        self.assertTrue(observed["includes_prior_reaped_children"])
        self.assertFalse(observed["concurrent_process_tree_peak_claimed"])
        self.assertFalse(observed["future_bound_claimed"])
        self.assertIsNone(completed_memory(None, attached, row))

    def test_manifest_weights_digest_uses_the_same_checkpoint_projection(self):
        # Real file read, synthetic data. No real checkpoint or model qualification.
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        output = Path(temporary.name)
        closure = output / "loaded_closure"
        closure.mkdir()
        (closure / "ready.json").write_bytes(b'{"real_file_fixture":true}\n')
        from types import SimpleNamespace
        from audio_endpoint import manifest_for, digest
        checkpoint = {"all_shards_verified": True, "tensor_keys": 1260, "audio_keys": 921,
                      "original_shard_bytes": 16075690238, "shards": []}
        observed_gate = {**checkpoint, "extra_loader_diagnostic": "kept outside this projection"}
        fixed = {k: observed_gate[k] for k in
                 ("all_shards_verified", "tensor_keys", "audio_keys", "original_shard_bytes", "shards")}
        args = SimpleNamespace(output=output, freeze_sha256="a" * 64)
        pin = {"bytes": 1, "sha256": "b" * 64}
        result = {"identity_before": {"sources": {"audio_input.py": pin, "torch_overlay.py": pin},
                  "inputs": {"loader/install_candidate.py": pin, "loader/meta_candidate.py": pin}},
                  "environment_before": {"executable": pin},
                  "cuda_before": {"name": "fixture", "total": 2048, "capability": [7, 5]}}
        self.assertEqual(fixed, checkpoint)
        manifest = manifest_for(args, result, observed_gate)
        self.assertEqual(manifest["weights_digest"], digest(checkpoint))
        self.assertNotEqual(manifest["weights_digest"], digest(observed_gate))


    def test_remaining_budget_is_reserved_before_payload_read(self):
        root, box = self.fixture()
        path = root / "READY.json"
        path.write_bytes(b"x" * 64)
        os.chmod(path, 0o600)
        for remaining in (32, 64):
            box.read_bytes = (4 << 20) - remaining
            before = box.read_bytes
            with self.assertRaisesRegex(ValueError, "audio_mailbox_byte_reservation"):
                box._read("READY.json", 65536)
            self.assertEqual(box.read_bytes, before)
        box.read_bytes = (4 << 20) - 65
        self.assertEqual(box._read("READY.json", 65536), b"x" * 64)
        self.assertEqual(box.read_bytes, (4 << 20) - 1)
        self.assertEqual(box.read_calls, 3)
        self.assertEqual(path.read_bytes(), b"x" * 64)

if __name__ == "__main__":
    unittest.main()
