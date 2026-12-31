#!/usr/bin/env python3
"""Fast refusal and CLI-routing tests; these fixtures do not claim a cold build."""
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "hia"))
import native_source_preparation as preparation
import validate
from native_producer_entry_packing import PreparationReceiptSchema


class PreparationTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.compiler = self.root / "compiler"
        self.compiler.mkdir()
        self.pin = {"revision": "a" * 40, "tree": "b" * 40, "status": ""}

    def test_ambiguous_or_nonfinite_receipt_json_is_refused(self):
        for raw in (b'{"status":"passed","status":"failed"}',
                    b'{"seconds":NaN}', b'{"seconds":Infinity}', b'{"seconds":-Infinity}'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                preparation.decode(raw)

    def test_failed_original_cold_gate_never_invokes_builder_or_publishes_selection(self):
        output = self.root / "fresh"
        cold = SimpleNamespace(cold_replay=lambda _: {"status": "FAIL"})
        with patch.object(preparation, "pinned", return_value=(self.compiler, {}, self.pin)), \
             patch.object(preparation, "official", return_value=cold) as official, \
             self.assertRaisesRegex(ValueError, "official cold replay did not pass"):
            preparation.prepare(self.compiler, output)
        self.assertEqual(official.call_args_list[0].args[1], "tools.replay_hia_selfhost_cold")
        self.assertEqual(official.call_count, 1)
        record = json.loads((output / "preparation.json").read_text())
        self.assertEqual((record["status"], record["steps"]), ("failed", []))
        self.assertEqual(record["limits"]["cold_qualification_seconds"], 180)
        self.assertEqual(record["limits"]["cold_cleanup_seconds"], 3)
        self.assertFalse((output / "selection.json").exists())
        self.assertFalse((output / "producer").exists())

    def test_preparation_refuses_reuse_and_symbolic_output_before_cold_execution(self):
        existing = self.root / "existing"
        existing.mkdir()
        linked = self.root / "linked"
        linked.symlink_to(existing, target_is_directory=True)
        for output in (existing, linked / "new"):
            with self.subTest(output=output), \
                 patch.object(preparation, "pinned", return_value=(self.compiler, {}, self.pin)), \
                 patch.object(preparation, "official") as official, \
                 self.assertRaises((ValueError, FileExistsError)):
                preparation.prepare(self.compiler, output)
            official.assert_not_called()

    def test_transport_does_not_admit_changed_evidence_inventory_or_bytes(self):
        directory = self.root / "transport"
        directory.mkdir()
        (directory / "input.bin").write_bytes(b"captured")
        report = {"evidence": {"input.bin": {"sha256": preparation.sha(b"captured"), "bytes": 8}}}
        with patch.object(preparation, "admit", side_effect=AssertionError("must reject before official replay")):
            (directory / "extra.bin").write_bytes(b"extra")
            with self.assertRaisesRegex(ValueError, "inventory"):
                preparation.replay(directory, self.compiler, report)
            (directory / "extra.bin").unlink()
            (directory / "input.bin").write_bytes(b"modified")
            with self.assertRaisesRegex(ValueError, "changed"):
                preparation.replay(directory, self.compiler, report)

    def test_validate_cli_routes_fresh_preparation_and_rejects_missing_selection(self):
        source = self.root / "source"
        source.mkdir()
        prepared = self.root / "prepared"
        prepared.mkdir()
        selection = prepared / "selection.json"
        selection.write_text("{}\n")
        argv = ["validate.py", "--repo", str(source), "--output", str(self.root / "validation"),
                "--native-source-preparation", str(prepared), "--native-source-producer", str(selection)]
        with patch.object(sys, "argv", argv), patch.object(validate, "validate", return_value=0) as gate:
            self.assertEqual(validate.main(), 0)
        self.assertEqual(gate.call_args.kwargs["native_source_preparation"], prepared)
        self.assertEqual(gate.call_args.kwargs["native_source_producer"], selection)
        without_producer = argv[:-2]
        with patch.object(sys, "argv", without_producer), patch.object(validate, "validate") as gate, \
             self.assertRaises(SystemExit):
            validate.main()
        gate.assert_not_called()


if __name__ == "__main__":
    unittest.main()
