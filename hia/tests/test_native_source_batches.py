#!/usr/bin/env python3
"""Batch custody tests with labelled transport fixtures, never native qualification."""
import fcntl
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

HIA = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HIA))
import native_source_batches as batches
import native_source_producer as producer


def inventory(count):
    return {f"module_{index:03d}": f"labelled source {index}\n".encode() for index in range(count)}


def result_package(rows):
    raw = bytearray(b"HIAREL01" + struct.pack("<QQ", len(rows), 0))
    for name, data in rows.items():
        label = name.encode("ascii")
        raw += struct.pack("<QQQ", len(label), 0o400, len(data)) + label + data
    return bytes(raw)


def object_fixture(source):
    raw = bytearray(64)
    raw[:7] = b"\x7fELF\x02\x01\x01"
    struct.pack_into("<HH", raw, 16, 1, 62)
    raw[32:] = bytes.fromhex(producer.sha(source))
    return bytes(raw)


class NativeSourceBatches(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.compiler = self.root / "compiler.image"
        self.compiler.write_bytes(b"labelled compiler fixture")
        self.selection = self.root / "selection.fixture"
        self.selection.write_bytes(b"labelled selection fixture")
        self.image = b"labelled execution image fixture"
        self.values = {key: ("labelled " + key).encode()
                       for key in ("config", "producer", "manifest", "cold_report")}

    def compile(self, sources, output, callback=None):
        calls = []
        def execute(argv, **kwargs):
            calls.append(kwargs)
            self.assertEqual(kwargs["env"], {"PATH": ""})
            self.assertEqual(kwargs["timeout"], producer.budget.LIMITS["wall_seconds"])
            fd, = kwargs["pass_fds"]
            self.assertEqual(argv, ["/proc/self/fd/" + str(fd), "build"])
            self.assertEqual(fcntl.fcntl(fd, fcntl.F_GET_SEALS), 15)
            self.assertEqual(os.pread(fd, len(self.image) + 1, 0), self.image)
            requests = producer.unpack(kwargs["input"])
            rows = {}
            for name, source in requests.items():
                rows[name] = source
                rows[name + ".bin"] = object_fixture(source)
            if callback is not None:
                override = callback(len(calls), kwargs, rows)
                if override is not None:
                    return override
            return SimpleNamespace(returncode=0, stdout=result_package(rows), stderr=b"")
        captured = {self.selection: self.selection.read_bytes()}
        with patch.object(producer, "select", return_value=(self.values, captured)), \
             patch.object(producer.budget, "wrap", return_value=(self.image, [["labelled wrapper fixture"]])), \
             patch.object(producer.subprocess, "run", side_effect=execute):
            value = producer.compile_components(self.selection, self.compiler, sources, output)
        return value, calls

    def test_original_count_ceiling_and_bounded_complete_partition(self):
        for count, sizes in ((1, [1]), (128, [128]), (129, [128, 1]), (135, [128, 7])):
            with self.subTest(count=count):
                sources = inventory(count)
                parts = batches.plan(sources, producer.package)
                self.assertEqual([len(part) for part in parts], sizes)
                self.assertEqual([(name, raw) for part in parts for name, raw in part.items()],
                                 list(sources.items()))
                for part in parts:
                    self.assertEqual(len(producer.unpack(producer.package(part))), len(part))
        for count in (0, 129):
            with self.subTest(original_count=count), self.assertRaisesRegex(ValueError, "1..128"):
                producer.package(inventory(count))
        with self.assertRaisesRegex(ValueError, "1..128"):
            batches.plan({}, producer.package)

    def test_original_packet_and_member_byte_ceilings_are_preserved(self):
        sources = {f"module_{i:03d}": bytes(1 << 20) for i in range(64)}
        self.assertEqual([len(part) for part in batches.plan(sources, producer.package)], [63, 1])
        overhead = 24 + sum(24 + len((name + ".hepta").encode()) for name in sources)
        sources["module_063"] = bytes((1 << 20) - overhead)
        parts = batches.plan(sources, producer.package)
        self.assertEqual([len(part) for part in parts], [64])
        self.assertEqual(len(producer.package(parts[0])), 64 << 20)
        sources["module_063"] += b"x"
        self.assertEqual([len(part) for part in batches.plan(sources, producer.package)], [63, 1])
        with self.assertRaisesRegex(ValueError, "1 MiB"):
            batches.plan({"module": bytes((1 << 20) + 1)}, producer.package)

    def test_late_invalid_source_is_rejected_before_wrapping_or_running(self):
        sources = inventory(135)
        sources["INVALID"] = b"invalid final name"
        output = self.root / "late-invalid"
        output.mkdir()
        with patch.object(producer, "select", return_value=(self.values, {})), \
             patch.object(producer.budget, "wrap") as wrap, \
             patch.object(producer.subprocess, "run") as run, \
             self.assertRaisesRegex(ValueError, "invalid module name"):
            producer.compile_components(self.selection, self.compiler, sources, output)
        wrap.assert_not_called()
        run.assert_not_called()
        self.assertEqual(list(output.iterdir()), [])

    def test_duplicate_global_mapping_cannot_be_silently_overwritten(self):
        class Duplicate:
            def __len__(self):
                return 2
            def items(self):
                return [("module", b"first"), ("module", b"second")]
        with self.assertRaisesRegex(ValueError, "duplicate global"):
            batches.plan(Duplicate(), producer.package)

    def test_invalid_complete_plan_never_starts_a_leaf(self):
        sources = {"alpha": b"a", "beta": b"b"}
        plans = [[{"alpha": b"a"}, {"alpha": b"a"}],
                 [{"alpha": b"a"}, {"gamma": b"c"}],
                 [{"alpha": b"a"}, {"beta": b"changed"}],
                 [{"alpha": b"a"}, {}],
                 [inventory(129), {"beta": b"b"}]]
        for parts in plans:
            with self.subTest(parts=[len(part) for part in parts]), \
                 self.assertRaises(ValueError):
                batches.execute(parts, sources, self.root, {},
                                lambda *_: self.fail("invalid plan invoked native leaf"),
                                {}, lambda: None, producer.EVIDENCE, producer.package)
        self.assertFalse((self.root / "producer-receipt.json").exists())
        self.assertFalse((self.root / "batches").exists())

    def test_complete_batches_release_one_global_stage_after_all_children(self):
        sources = inventory(135)
        output = self.root / "complete"
        output.mkdir()
        (stage, digest, captured), calls = self.compile(sources, output)
        self.assertEqual([len(producer.unpack(call["input"])) for call in calls], [128, 7])
        self.assertEqual(list(output.glob("*.o")), [])
        receipt = json.loads((output / "native-producer/producer-receipt.json").read_bytes())
        self.assertEqual((receipt["schema"], receipt["status"], receipt["module_count"], receipt["batch_count"]),
                         (batches.SCHEMA, "built", 135, 2))
        self.assertEqual(set(receipt["sources"]), set(sources))
        self.assertEqual(set(receipt["objects"]), set(sources))
        self.assertEqual(set(receipt["batches"]), {"0000", "0001"})
        for key in ("returncode", "seals", "stderr_bytes", "source_package_sha256", "result_sha256"):
            self.assertNotIn(key, receipt)
        self.assertFalse((output / "native-producer/sources.hiapack").exists())
        self.assertFalse((output / "native-producer/result.hiapack").exists())
        self.assertEqual(digest, producer.sha((output / "native-producer/producer-receipt.json").read_bytes()))
        self.assertIn(output / "native-producer/batches/0000/result.hiapack", captured)
        self.assertIn(output / "native-producer/batches/0001/result.hiapack", captured)
        name = "module_134"
        path, row = stage(output, name, self.compiler, sources[name], output_extension=".o")
        self.assertEqual(path.read_bytes(), object_fixture(sources[name]))
        self.assertEqual(row["producer_receipt_sha256"], digest)
        self.assertEqual(row["schema"], "codex.hia.native-source-compilation.v1")

    def test_single_batch_retains_original_leaf_receipt_and_transport(self):
        sources = inventory(1)
        output = self.root / "single"
        output.mkdir()
        (_, _, captured), calls = self.compile(sources, output)
        receipt = json.loads((output / "native-producer/producer-receipt.json").read_bytes())
        self.assertEqual(len(calls), 1)
        self.assertEqual((receipt["schema"], receipt["status"], receipt["returncode"], receipt["seals"]),
                         ("codex.hia.native-source-producer.v2", "built", 0, 15))
        self.assertNotIn("batch_count", receipt)
        self.assertFalse((output / "native-producer/batches").exists())
        self.assertIn(output / "native-producer/sources.hiapack", captured)

    def assert_failure_is_closed(self, name, callback, error, message):
        output = self.root / name
        output.mkdir()
        with self.assertRaisesRegex(error, message):
            self.compile(inventory(135), output, callback)
        self.assertEqual(list(output.glob("*.o")), [])
        self.assertEqual(list(output.glob("*.input.bin")), [])
        receipt = json.loads((output / "native-producer/producer-receipt.json").read_bytes())
        self.assertEqual((receipt["schema"], receipt["status"]), (batches.SCHEMA, "failed"))
        self.assertEqual(receipt["objects"], {})
        self.assertEqual(set(receipt["batches"]), {"0000"})
        self.assertFalse((output / "native-producer/producer-receipt.json.pending").exists())
        leaf = json.loads((output / "native-producer/batches/0001/producer-receipt.json").read_bytes())
        self.assertEqual(leaf["status"], "failed")

    def test_second_batch_refusal_retains_failure_and_releases_no_components(self):
        def refuse(index, _kwargs, _rows):
            if index == 2:
                return SimpleNamespace(returncode=1, stdout=b"", stderr=b"labelled refusal")
        self.assert_failure_is_closed("refused", refuse, ValueError, "refused input")

    def test_second_batch_timeout_retains_failure_and_releases_no_components(self):
        def timeout(index, _kwargs, _rows):
            if index == 2:
                raise subprocess.TimeoutExpired(["labelled fixture"], 20)
        self.assert_failure_is_closed("timeout", timeout, subprocess.TimeoutExpired, "timed out")

    def test_second_batch_missing_object_cannot_publish_partial_global_output(self):
        def omit(index, _kwargs, rows):
            if index == 2:
                rows.pop(next(name for name in rows if name.endswith(".bin")))
        self.assert_failure_is_closed("missing-object", omit, ValueError, "inventory differs")

    def test_late_selected_input_mutation_invalidates_complete_build(self):
        def mutate(index, _kwargs, _rows):
            if index == 2:
                self.selection.write_bytes(b"changed selected input")
        self.assert_failure_is_closed("changed-selection", mutate, ValueError, "inputs changed")

    def test_prior_batch_evidence_mutation_is_detected_before_global_release(self):
        def mutate(index, kwargs, _rows):
            if index == 2:
                first = kwargs["cwd"].parent / "0000/sources.hiapack"
                first.write_bytes(first.read_bytes() + b"changed")
        self.assert_failure_is_closed("changed-leaf", mutate, ValueError, "inputs changed")

    def test_late_custody_failure_marks_completed_receipt_failed_before_stage_release(self):
        original = producer._unchanged
        for count, final_check in ((1, 2), (135, 4)):
            with self.subTest(count=count):
                self.selection.write_bytes(b"labelled selected input")
                output = self.root / ("after-receipt-" + str(count))
                output.mkdir()
                calls = 0
                def unchanged(captured):
                    nonlocal calls
                    calls += 1
                    if calls == final_check:
                        self.selection.write_bytes(b"changed after completed receipt")
                    original(captured)
                with patch.object(producer, "_unchanged", side_effect=unchanged), \
                     self.assertRaisesRegex(ValueError, "inputs changed"):
                    self.compile(inventory(count), output)
                receipt = json.loads((output / "native-producer/producer-receipt.json").read_bytes())
                self.assertEqual((receipt["status"], receipt["inputs_unchanged"]), ("failed", False))
                self.assertEqual(len(receipt["objects"]), count)
                self.assertEqual(list(output.glob("*.o")), [])
                self.assertEqual(list(output.glob("*.input.bin")), [])


if __name__ == "__main__":
    unittest.main()
