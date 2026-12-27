"""Configuration and real SQLite recovery tests; no simulated HIA success."""
import copy
import json
import os
from pathlib import Path
import tempfile
import unittest

import consumer as c


class BoundaryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        for name in ("source", "state", "journal"):
            (self.root / name).mkdir(mode=0o700)
        artifact = {"id": "a-test", "sha256": c.IMAGE, "uri": "hia://artifacts/test"}
        self.config = {"schema": c.CONFIG, "enabled": True,
            "consumer_sha256": c.digest(Path(c.__file__).read_bytes()),
            "installation_root": str(self.root / "source"), "state_root": str(self.root / "state"),
            "journal_root": str(self.root / "journal"), "installation": {
                "worker_sha256": "1" * 64, "backend_sha256": "2" * 64, "catalog_sha256": "3" * 64},
            "slot": "hepta-cell-q32/test", "generation": "1", "artifact": artifact,
            "build_receipt": dict(artifact, id="a-build", sha256="4" * 64),
            "abi": copy.deepcopy(c.ABI), "max_calls": 4, "max_wall_ms": 1000}
        self.request = {"schema": c.REQUEST, "request_id": "test/1",
            "profile_transport_sha256": "5" * 64,
            "calls": [[str(-(1 << 63)), "4294967296", "4294967296", "4294967296",
                       str(-(1 << 63)), str((1 << 63) - 1)]]}

    def tearDown(self):
        self.temp.cleanup()

    def test_config_rejects_disabled_or_caller_selected_execution(self):
        for change in ({"enabled": False}, {"enabled": 1}, {"executable": "/bin/sh"},
                       {"abi": {}}, {"consumer_sha256": "0" * 64}, {"max_calls": True},
                       {"generation": "18446744073709551616"}):
            with self.subTest(change=change), self.assertRaises(c.Rejected):
                c.validate_config(dict(self.config, **change))

    def test_image_signature_and_directory_changes_rejected(self):
        changed = copy.deepcopy(self.config)
        changed["artifact"]["sha256"] = "6" * 64
        with self.assertRaises(c.Rejected):
            c.validate_config(changed)
        os.chmod(self.root / "state", 0o755)
        with self.assertRaises(c.Rejected):
            c.validate_config(self.config)

    def test_file_digest_mode_and_symlink_are_checked(self):
        path = self.root / "operator.json"
        raw = c.wire(self.config)
        path.write_bytes(raw)
        self.assertEqual(c.load_config(path, c.digest(raw)), self.config)
        with self.assertRaises(c.Rejected):
            c.load_config(path, "0" * 64)
        link = self.root / "alias.json"
        link.symlink_to(path)
        with self.assertRaises(c.Rejected):
            c.load_config(link, c.digest(raw))
        path.chmod(0o666)
        with self.assertRaises(c.Rejected):
            c.load_config(path, c.digest(raw))

    def test_lossy_or_ambiguous_integer_transport_rejected(self):
        for value in (True, 1.0, 1, "-0", "01", "1e3", "9223372036854775808", "-9223372036854775809"):
            changed = copy.deepcopy(self.request)
            changed["calls"][0][0] = value
            with self.subTest(value=value), self.assertRaises(c.Rejected):
                c.validate_request(changed, 4)
        with self.assertRaises(c.Rejected):
            c.decode('{"calls":[],"calls":[]}')
        with self.assertRaises(c.Rejected):
            c.validate_request(dict(self.request, function="other"), 4)

    def test_unresolved_invocation_remains_fenced_after_reopen(self):
        for phase in ("acquiring", "acquired", "invoking", "releasing"):
            request = dict(self.request, request_id="test/" + phase)
            journal = c.Journal(self.root / "journal", "a" * 64)
            self.assertIsNone(journal.begin(request))
            journal.record(request["request_id"], phase, {"observation": "intent only"})
            journal.db.close()
            reopened = c.Journal(self.root / "journal", "a" * 64)
            try:
                with self.assertRaisesRegex(c.Rejected, "unresolved"):
                    reopened.begin(request)
            finally:
                reopened.db.close()

    def test_exact_completed_response_replays_but_changed_request_conflicts(self):
        journal = c.Journal(self.root / "journal", "a" * 64)
        self.assertIsNone(journal.begin(self.request))
        receipt = {"test": "opaque retained terminal bytes; not HIA evidence"}
        journal.record(self.request["request_id"], "complete", receipt)
        journal.db.close()
        reopened = c.Journal(self.root / "journal", "a" * 64)
        try:
            self.assertEqual(reopened.begin(self.request), receipt)
            with self.assertRaisesRegex(c.Rejected, "different content"):
                reopened.begin(dict(self.request, profile_transport_sha256="b" * 64))
        finally:
            reopened.db.close()
        with self.assertRaisesRegex(c.Rejected, "another configuration"):
            c.Journal(self.root / "journal", "c" * 64)


if __name__ == "__main__":
    unittest.main()
