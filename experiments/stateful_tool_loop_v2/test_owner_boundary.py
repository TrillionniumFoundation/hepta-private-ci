"""Read-only reuse of archived CAS originals; no new tool dispatch or child launch."""

from copy import deepcopy
import json
from pathlib import Path
import tarfile
import tempfile
import unittest

from .common import PROFILE, sha
from .owner_admission import admit, unresolved
from .public_process import copy_public, validate_copy


ARCHIVE = Path(__file__).resolve().parents[2] / "qualification/cell-continuation-20261208/stateful-tool-cas-v2/execution-v1-full.tar.gz"


class OwnerBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        with tarfile.open(ARCHIVE) as archive:
            self.plan = json.loads(archive.extractfile("PLAN.json").read())
            (self.root / "world.sqlite").write_bytes(archive.extractfile("world.sqlite").read())
            self.originals = {}
            for call in (1, 11, 19, 21, 22):
                entry = next(m for m in archive.getmembers() if m.name.endswith(f"/RESPONSE-{call:02}.json"))
                response = json.loads(archive.extractfile(entry).read())["response"]
                attempt = json.loads(archive.extractfile(entry.name.replace("RESPONSE-", "ATTEMPT-")).read())
                self.originals[call] = (attempt["raw_request_utf8"].encode(), response)
        info = self.plan["public_info"]
        self.ids = dict(context=dict(profile=PROFILE, deployment_id=info["deployment_id"], revision=info["revision"],
            tokens=info["tokens"], context_id="a"*64), world_id="b"*64, episode_id="c"*64, source_id="d"*64)
        self.commitment = info["environment_commitment"]
        self.original_sha = sha((self.root / "world.sqlite").read_bytes())

    def tearDown(self):
        self.assertEqual(sha((self.root / "world.sqlite").read_bytes()), self.original_sha)
        self.temporary.cleanup()

    def test_actual_journal_matches_without_leaking_private_fields(self):
        request, response = self.originals[1]
        public, audit = admit(self.root / "world.sqlite", self.commitment, request, response, self.ids)
        value = json.loads(public)
        self.assertEqual(value["observation"]["outcome"], response["receipt"]["outcome"])
        self.assertEqual(audit["public_body_sha256"], sha(public))
        self.assertEqual(set(value), {"schema", "source_id", "context", "world_id", "episode_id", "request", "observation", "origin"})
        for forbidden in ("environment_commitment", "world_sha256", "raw_request_sha256", "mapping", "salt_hex"):
            self.assertNotIn(forbidden.encode(), public)

    def test_historical_replay_and_quarantine_keep_their_original_resolution(self):
        for call, resolution in ((11, "replayed"), (19, "replayed"), (21, "conflicted"), (22, "quarantined")):
            request, response = self.originals[call]
            public, _ = admit(self.root / "world.sqlite", self.commitment, request, response, self.ids)
            self.assertEqual(json.loads(public)["observation"]["resolution"], resolution)

    def test_forged_return_or_different_original_bytes_rejected(self):
        request, response = self.originals[1]
        forged = deepcopy(response)
        forged["receipt"]["outcome"]["value"] = 99
        for original, actual in ((request, forged), (request+b" ", response)):
            with self.assertRaises(ValueError):
                admit(self.root / "world.sqlite", self.commitment, original, actual, self.ids)
        with self.assertRaises(ValueError):
            admit(self.root / "world.sqlite", "0"*64, request, response, self.ids)

    def test_missing_return_stays_unknown_without_invented_label(self):
        request, _ = self.originals[1]
        value = json.loads(unresolved(request, self.ids, "missing_response"))
        self.assertEqual(value["observation"], dict(resolution="unresolved", outcome=dict(status="UNKNOWN", reason="missing_response")))

    def test_actual_public_copy_rejects_private_extra_file_before_launch(self):
        copy = self.root / "public"
        expected = copy_public(copy)
        self.assertEqual(len(validate_copy(copy, expected)), 7)
        (copy / "owner-audit.json").write_text("private fixture placeholder")
        with self.assertRaises(ValueError):
            validate_copy(copy, expected)


if __name__ == "__main__":
    unittest.main()
