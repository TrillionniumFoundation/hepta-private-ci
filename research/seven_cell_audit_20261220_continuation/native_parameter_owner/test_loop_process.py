"""Real-process regression coverage; no model calls or state targets."""

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

from loop_process import (
    read_process_identity,
    require_distinct_process,
    validate_process_identity,
)


class ProcessIdentityTests(unittest.TestCase):
    def test_current_identity_is_stable_and_round_trips(self):
        first = read_process_identity()
        self.assertEqual(first, read_process_identity())
        self.assertEqual(
            first, validate_process_identity(json.loads(json.dumps(first)))
        )
        self.assertEqual(first["pid"], os.getpid())

    def test_same_real_process_is_rejected(self):
        identity = read_process_identity()
        with self.assertRaisesRegex(ValueError, "different real process"):
            require_distinct_process(identity)
        self.assertEqual(identity, read_process_identity())

    def test_real_subprocess_is_distinct_in_both_directions(self):
        parent = read_process_identity()
        code = (
            "import json, sys\n"
            "from loop_process import require_distinct_process\n"
            "print(json.dumps(require_distinct_process(json.load(sys.stdin))))\n"
        )
        completed = subprocess.run(
            [sys.executable, "-B", "-c", code],
            cwd=Path(__file__).resolve().parent,
            input=json.dumps(parent),
            capture_output=True,
            text=True,
            check=True,
            timeout=30,
        )
        child = validate_process_identity(json.loads(completed.stdout))
        self.assertEqual(require_distinct_process(child), parent)
        self.assertNotEqual(child, parent)
        self.assertNotEqual(child["pid"], parent["pid"])

    def test_legacy_pid_only_evidence_and_bool_pid_are_rejected(self):
        for legacy in (None, {"process_id": os.getpid()}, {"pid": os.getpid()}):
            with self.subTest(legacy=legacy), self.assertRaises(ValueError):
                require_distinct_process(legacy)
        invalid = read_process_identity()
        invalid["pid"] = True
        with self.assertRaises(ValueError):
            validate_process_identity(invalid)


if __name__ == "__main__":
    unittest.main()
