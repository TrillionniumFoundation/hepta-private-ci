"""Reject source revisions outside the fixed current-to-historical images."""

import copy
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "hia"))
import gaussian_cfg_source_revision as REVISION

ERRORS = (AssertionError, KeyError, TypeError, ValueError, OSError, RuntimeError)


class GaussianCfgSourceRevisionTests(unittest.TestCase):
    def test_twelve_complete_images_and_unchanged_unknown_paths(self):
        layer = REVISION.layer()
        self.assertEqual(len(layer["sources"]), 12)
        before = {}
        for row in layer["sources"]:
            path = row["path"]
            raw = (ROOT / path).read_bytes()
            before[path] = raw
            self.assertEqual(REVISION.identity(raw), row["current_identity"])
            previous = REVISION.project(path, raw)
            self.assertEqual(REVISION.identity(previous), row["previous_identity"])
            self.assertNotEqual(raw, previous)
            for changed in (raw + b"\n", raw[:-1], bytes([raw[0] ^ 1]) + raw[1:],
                            previous, bytearray(raw), raw.decode()):
                with self.subTest(path=path, kind=type(changed).__name__):
                    with self.assertRaises(ERRORS):
                        REVISION.project(path, changed)
            self.assertIs(REVISION.project("./" + path, raw), raw)
        for path, raw in before.items():
            self.assertEqual((ROOT / path).read_bytes(), raw)
        for field in REVISION.QUALIFICATION_FIELDS:
            self.assertIs(layer[field], False)
        raw = b"unregistered source"
        self.assertIs(REVISION.project("unregistered", raw), raw)
        with self.assertRaises(ERRORS):
            REVISION.project(Path("unregistered"), raw)

    def test_frozen_metadata_cannot_authorize_a_new_source_or_qualification(self):
        original = REVISION.layer()
        variants = []
        for field in original:
            value = copy.deepcopy(original)
            del value[field]
            variants.append(value)
        for field in REVISION.QUALIFICATION_FIELDS:
            for changed in (True, 0, 0.0, None):
                value = copy.deepcopy(original)
                value[field] = changed
                variants.append(value)
        for kind in ("row-order", "missing", "duplicate", "path", "current",
                     "previous", "operation", "bool-count", "extra"):
            value = copy.deepcopy(original)
            row = value["sources"][0]
            if kind == "row-order":
                value["sources"].reverse()
            elif kind == "missing":
                value["sources"].pop()
            elif kind == "duplicate":
                value["sources"].append(copy.deepcopy(row))
            elif kind == "path":
                row["path"] = "../" + row["path"]
            elif kind in ("current", "previous"):
                row[kind + "_identity"]["bytes"] += 1
            elif kind == "operation":
                row["operations"][0]["previous_text"] += "\n"
            elif kind == "bool-count":
                row["operations"][0]["occurrences"] = True
            else:
                value["extra"] = False
            variants.append(value)
        for value in variants:
            with self.assertRaises(ERRORS):
                REVISION.validated_layer((json.dumps(value, indent=2) + "\n").encode())
        raw = REVISION.MANIFEST.read_bytes()
        for changed in (raw + b"\n", raw[:-1], bytearray(raw), raw.decode()):
            with self.assertRaises(ERRORS):
                REVISION.validated_layer(changed)
        self.assertEqual(REVISION.layer(), original)

    def test_missing_or_symlink_manifest_is_not_admitted(self):
        with tempfile.TemporaryDirectory(prefix="cfg-source-manifest-") as directory:
            path = Path(directory) / "missing.json"
            with patch.object(REVISION, "MANIFEST", path):
                with self.assertRaises(ERRORS):
                    REVISION.layer()
            try:
                path.symlink_to(REVISION.MANIFEST)
            except OSError:
                self.skipTest("host does not permit symlink creation")
            with patch.object(REVISION, "MANIFEST", path):
                with self.assertRaises(ERRORS):
                    REVISION.layer()

    def test_memory_receipt_tracks_actual_bytes_before_historical_comparison(self):
        source = ROOT / "hia/tests/test_memory_projection_digest_abi.py"
        spec = importlib.util.spec_from_file_location("cfg_memory_receipt_controls", source)
        self.assertIsNotNone(spec)
        self.assertIsNotNone(spec.loader)
        api = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(api)
        contract = json.loads((ROOT / "hia/memory_projection_digest.buffer_contract.json").read_bytes())
        rows = copy.deepcopy(contract["qualification_inputs"])
        report = {"inputs": {}}
        api.source_rows(report, rows)
        expected_paths = {str((ROOT / row["path"]).resolve()) for row in rows}
        expected_paths.update(str(ROOT / "hia" / name) for name in (
            "gaussian_cfg_source_revision.py", "gaussian_cfg_source_revision.json"))
        self.assertEqual(set(report["inputs"]), expected_paths)
        for path, digest in report["inputs"].items():
            self.assertEqual(REVISION.identity(Path(path).read_bytes())["sha256"], digest)
        self.assertEqual(rows, contract["qualification_inputs"])
        path = "hia/tests/test_memory_projection_digest_abi.py"
        row, = [item for item in rows if item["path"] == path]
        self.assertNotEqual(report["inputs"][str(ROOT / path)], row["sha256"])
