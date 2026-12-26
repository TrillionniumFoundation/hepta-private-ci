"""Strict data-record rejection tests; no process or library invocation."""

import copy
import json
from pathlib import Path
import platform
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


@unittest.skipUnless(sys.platform == "linux" and platform.machine() == "x86_64", "Linux NDU record contract")
class NduExecutionRecordTests(unittest.TestCase):
    def test_cleanup_errors_and_missing_fields_reject_normal_completion(self):
        import ndu_reference_report as reports
        runtime = reports.runtime
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder)
            stdout, stderr = output / "stdout", output / "stderr"
            stdout.write_bytes(b"")
            stderr.write_bytes(b"")
            inherited = {name: [-1, -1] for name in runtime.RESOURCE_NAMES}
            # This is a record-parser fixture, never an execution receipt.
            row = {"name": "fixture", "argv": ["/fixture/compiler"], "cwd": str(output),
                   "started": True, "returncode": 0, "timeout": False, "automatic_retry": False,
                   "own_session_and_process_group": True, "process_group_absent_at_return": True,
                   "parent_limits_unchanged": True, "wall_timeout_seconds": 60,
                   "post_SIGKILL_reap_seconds_maximum": 5, "inherited_resource_limits": inherited,
                   "child_limits_requested": {"RLIMIT_CPU": [60, 60], "RLIMIT_FSIZE": [runtime.FSIZE_CAP] * 2},
                   "group_kill_attempts": 0, "reap_attempts": 0,
                   "primary_error": None, "cleanup_error": None, "reap_error": None,
                   "postcheck_errors": [], "stdout": runtime.identity(stdout), "stderr": runtime.identity(stderr)}

            def read(value):
                reports.check_commands([value], [["/fixture/compiler"]], output, output, cwd=output)

            read(row)
            changes = [("group_kill_attempts", 1), ("group_kill_attempts", False), ("reap_attempts", 1),
                       ("reap_attempts", False), ("primary_error", {}), ("cleanup_error", {}),
                       ("reap_error", {}), ("postcheck_errors", [{}]), ("lingering_descendants_observed", True),
                       ("process_group_absent_at_return", False), ("wall_timeout_seconds", 61)]
            for name, value in changes:
                changed = copy.deepcopy(row)
                changed[name] = value
                with self.subTest(field=name, value=value), self.assertRaises(ValueError):
                    read(changed)
            for name in ("group_kill_attempts", "reap_attempts", "primary_error", "cleanup_error",
                         "reap_error", "postcheck_errors"):
                changed = copy.deepcopy(row)
                del changed[name]
                with self.subTest(missing=name), self.assertRaises(ValueError):
                    read(changed)

    def test_legacy_or_counter_only_report_never_admits_native(self):
        import validate
        with tempfile.TemporaryDirectory() as folder:
            for mode, count in (("aggregation", 2704), ("preference", 1408)):
                path = Path(folder) / ("ndu_" + mode + "-abi.json")
                for schema in ("codex.hia.ndu-" + mode + "-abi.v1", "counter-only"):
                    path.write_text(json.dumps({"schema": schema, "passed": True, "native_calls": count}))
                    with self.assertRaises(ValueError):
                        validate.positive_report(path, "native_calls")


if __name__ == "__main__":
    unittest.main()
