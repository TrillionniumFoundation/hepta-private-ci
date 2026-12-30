"""Integration checks for the current entry and its frozen consumer."""

import copy
import errno
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import evaluate as entry


FIXTURE = json.loads((entry.ORIGINAL / "FORMAT_EXAMPLE.json").read_text())
EXPECTED = (entry.ORIGINAL / "cli_checks/normal_valid_format.result.json").read_bytes()


class EntryTests(unittest.TestCase):
    def test_old_fixture_preserves_exact_cli_output(self):
        with tempfile.TemporaryDirectory() as temp:
            for optimized in (False, True):
                output = Path(temp) / f"result-{optimized}.json"
                command = [sys.executable, "-B"] + (["-O"] if optimized else [])
                command += [str(Path(entry.__file__)), str(entry.ORIGINAL / "FORMAT_EXAMPLE.json"), str(output)]
                completed = subprocess.run(command, capture_output=True, text=True)
                self.assertEqual(completed.returncode, 0, completed.stderr)
                self.assertEqual(output.read_bytes(), EXPECTED)

    def test_invalid_types_at_every_identity_location(self):
        base = copy.deepcopy(FIXTURE)
        base["previously_used_final_batches"] = ["a-different-used-batch"]
        paths = [("parent_ids", 0), ("improver_ids", 1), ("evaluation_law_id",),
                 ("training_budget_id",), ("previously_used_final_batches", 0)]
        paths += [("blocks", 0, name) for name in ("id", "evaluation_batch_id",
                  "evaluation_law_id", "training_budget_id", "training_data_id")]
        paths += [("blocks", 0, "arms", "01", name) for name in ("parent_id",
                  "improver_id", "training_data_id", "child_frozen_id", "improvement_run_id")]
        for path in paths:
            for value in (None, True, False, 0, [], {}, "", " ", " x", "x ", "x" * 257):
                with self.subTest(path=path, value=value):
                    request = copy.deepcopy(base)
                    target = request
                    for key in path[:-1]:
                        target = target[key]
                    target[path[-1]] = value
                    with self.assertRaises(ValueError):
                        entry.evaluate(request)

    def test_parent_and_improver_arrays_have_exactly_two_entries(self):
        for name in ("parent_ids", "improver_ids"):
            for value in (None, {}, "ab", [], ["a"], ["a", "b", "c"]):
                request = copy.deepcopy(FIXTURE)
                request[name] = value
                with self.subTest(name=name, value=value), self.assertRaises(ValueError):
                    entry.evaluate(request)

    def test_identity_limit_is_utf8_bytes_and_values_need_not_differ(self):
        entry.identity("é" * 128, "boundary")
        with self.assertRaises(ValueError):
            entry.identity("é" * 129, "boundary")
        request = copy.deepcopy(FIXTURE)
        request["parent_ids"] = ["same-parent"] * 2
        request["improver_ids"] = ["same-improver"] * 2
        for block in request["blocks"]:
            for arm in block["arms"].values():
                arm.update(parent_id="same-parent", improver_id="same-improver", child_frozen_id="same-child")
        self.assertEqual(entry.evaluate(request), json.loads(EXPECTED))

    def test_bad_identity_cost_and_data_reuse_fail_without_output(self):
        null_parent = copy.deepcopy(FIXTURE)
        null_parent["parent_ids"] = [None, None]
        bool_child = copy.deepcopy(FIXTURE)
        unknown = copy.deepcopy(FIXTURE)
        reused = copy.deepcopy(FIXTURE)
        for block in null_parent["blocks"]:
            for arm in block["arms"].values():
                arm["parent_id"] = None
        bool_child["blocks"][0]["arms"]["00"]["child_frozen_id"] = True
        unknown["blocks"][0]["arms"]["00"]["costs"]["declared_cost"]["status"] = "unknown"
        reused["previously_used_final_batches"] = [reused["blocks"][0]["evaluation_batch_id"]]
        with tempfile.TemporaryDirectory() as temp:
            for name, request in (("null-parent", null_parent), ("bool-child", bool_child),
                                  ("unknown-cost", unknown), ("reused-data", reused)):
                source, output = Path(temp) / f"{name}.json", Path(temp) / f"{name}-out.json"
                source.write_text(json.dumps(request), encoding="utf-8")
                completed = subprocess.run([sys.executable, "-B", str(Path(entry.__file__)),
                                            str(source), str(output)], capture_output=True, text=True)
                with self.subTest(name=name):
                    self.assertNotEqual(completed.returncode, 0)
                    self.assertFalse(output.exists())

    def test_existing_output_is_unchanged_and_temporary_is_removed(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "existing.json"
            output.write_bytes(b"existing-result\n")
            completed = subprocess.run([sys.executable, "-B", str(Path(entry.__file__)),
                                        str(entry.ORIGINAL / "FORMAT_EXAMPLE.json"), str(output)],
                                       capture_output=True, text=True)
            self.assertNotEqual(completed.returncode, 0)
            self.assertEqual(output.read_bytes(), b"existing-result\n")
            self.assertEqual(list(Path(temp).iterdir()), [output])

    @unittest.skipUnless(os.name == "posix", "requires Unix resource limits")
    def test_real_file_size_limit_leaves_no_output_or_temporary(self):
        child = """
import json, resource, runpy, signal, sys
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
resource.setrlimit(resource.RLIMIT_FSIZE, (128, 128))
signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
sys.argv = sys.argv[1:]
try:
    runpy.run_path(sys.argv[0], run_name="__main__")
except OSError as error:
    print(json.dumps({"errno": error.errno,
        "fsize": resource.getrlimit(resource.RLIMIT_FSIZE),
        "core": resource.getrlimit(resource.RLIMIT_CORE)}), file=sys.stderr)
    raise SystemExit(73)
"""
        self.assertGreater(len(EXPECTED), 128)
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "limited.json"
            completed = subprocess.run([sys.executable, "-B", "-c", child,
                                        str(Path(entry.__file__)),
                                        str(entry.ORIGINAL / "FORMAT_EXAMPLE.json"), str(output)],
                                       capture_output=True, text=True)
            self.assertEqual(completed.returncode, 73, completed.stderr)
            self.assertEqual(json.loads(completed.stderr),
                             {"errno": errno.EFBIG, "fsize": [128, 128], "core": [0, 0]})
            self.assertEqual(list(Path(temp).iterdir()), [])
            print(json.dumps({"case": "real_fsize_limit", "returncode": completed.returncode,
                              "kernel_error": json.loads(completed.stderr),
                              "final_exists": output.exists(), "remaining_files": []}))


if __name__ == "__main__":
    unittest.main()
