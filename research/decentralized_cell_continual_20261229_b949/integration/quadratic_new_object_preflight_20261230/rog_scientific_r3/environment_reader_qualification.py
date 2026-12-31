"""Bounded reader correctness controls; imports no numerical/model packages."""
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rog_contract as fixed
from rog_runtime_common import read_regular, require_same_environment_rows, verify_environment, write_json_new

STARTED = time.monotonic()
ACTUAL = {}


def check():
    if time.monotonic() - STARTED > 45:
        raise TimeoutError("reader qualification absolute budget")


def sample_rows():
    return [{"path": "lib/pkg/module.py", "bytes": 3, "sha256": "a"*64},
            {"path": "lib/pkg-1.dist-info/METADATA", "bytes": 5, "sha256": "b"*64},
            {"path": "lib64", "symlink": "lib"}]


class EnvironmentReaderTests(unittest.TestCase):
    def test_component_and_string_order_same_complete_rows(self):
        rows = sample_rows()
        component = sorted(rows, key=lambda row: Path(row["path"]))
        string = sorted(rows, key=lambda row: row["path"])
        self.assertNotEqual(component, string)
        require_same_environment_rows(component, string)
        require_same_environment_rows(list(reversed(rows)), rows)

    def test_duplicate_declared_path_is_rejected(self):
        rows = sample_rows()
        with self.assertRaisesRegex(ValueError, "duplicate environment path"):
            require_same_environment_rows(rows + [dict(rows[0])], rows)

    def test_duplicate_observed_path_is_rejected(self):
        rows = sample_rows()
        with self.assertRaisesRegex(ValueError, "duplicate environment path"):
            require_same_environment_rows(rows, rows + [dict(rows[0])])

    def test_same_path_changed_bytes_or_digest_is_rejected(self):
        rows = sample_rows()
        for key, value in (("bytes", 4), ("sha256", "c"*64)):
            changed = [dict(row) for row in rows]
            changed[0][key] = value
            with self.subTest(field=key), self.assertRaisesRegex(ValueError, "environment bytes"):
                require_same_environment_rows(rows, changed)

    def test_missing_or_added_path_is_rejected(self):
        rows = sample_rows()
        for changed in (rows[1:], rows + [{"path": "added", "bytes": 0, "sha256": "d"*64}]):
            with self.subTest(rows=len(changed)), self.assertRaisesRegex(ValueError, "environment bytes"):
                require_same_environment_rows(rows, changed)

    def test_symlink_target_and_extra_field_are_not_ignored(self):
        rows = sample_rows()
        for index, key, value in ((2, "symlink", "different"), (0, "unrecognized", True)):
            changed = [dict(row) for row in rows]
            changed[index][key] = value
            with self.subTest(field=key), self.assertRaisesRegex(ValueError, "environment bytes"):
                require_same_environment_rows(rows, changed)

    def test_actual_original_manifest_and_current_environment(self):
        ACTUAL.update(verify_environment(fixed.VENV, Path(fixed.ENV_MANIFEST["path"]),
                                         fixed.ENV_MANIFEST, check))
        self.assertEqual(ACTUAL["entries"], 16672)
        self.assertEqual(ACTUAL["regular_bytes"], 850057682)
        self.assertEqual(ACTUAL["manifest"], {key: fixed.ENV_MANIFEST[key] for key in ("bytes", "sha256")})
        self.assertTrue(ACTUAL["all_installed_file_bytes_match"])


def pins():
    names = list(fixed.SOURCE_NAMES) + [Path(__file__).name]
    return {name: read_regular(Path(__file__).with_name(name), 128 << 10, retain=False)[1] for name in names}


def main():
    os.umask(0o077)
    out = Path(fixed.TASK_ROOT) / "reader-qualification-r1"
    out.mkdir(mode=0o700)
    before = pins()
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(EnvironmentReaderTests)
    names = [test.id() for test in suite]
    with (out / "unittest.stderr.txt").open("x") as stream:
        result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
    after = pins()
    accepted = result.wasSuccessful() and result.testsRun == 7 and before == after
    report = {"schema": "hepta.quadratic.environment-reader-qualification.v1",
        "accepted": accepted, "tests_run": result.testsRun, "failures": len(result.failures),
        "errors": len(result.errors), "skipped": len(result.skipped), "test_names": names,
        "actual_environment": ACTUAL, "sources_before": before, "sources_after": after,
        "original_manifest_unchanged": bool(ACTUAL.get("all_installed_file_bytes_match")),
        "scientific_execution": False, "model_calls": 0, "fit_calls": 0,
        "checkpoint_or_corpus_reads": 0, "elapsed_seconds": time.monotonic()-STARTED}
    write_json_new(out / "ENVIRONMENT_READER_QUALIFICATION.json", report)
    print(json.dumps(report, sort_keys=True))
    return 0 if accepted else 2


if __name__ == "__main__":
    raise SystemExit(main())
