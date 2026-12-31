"""Real SQLite/NPZ cache consistency without inference or qualification.

These fixtures use the smallest supported immutable Stem shape. No HIA
backend, model step, readout edit, task panel, or qualification is executed.
"""
import hashlib
from pathlib import Path
import sqlite3
import tempfile
import unittest

import numpy as np

from ..direct_stem_20261227.upstream.config import HCSNConfig, parameter_manifest
from .model import Stem
from .owner import Owner


class OwnerModelCacheTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "owner.sqlite3"
        config = HCSNConfig(width=4, layers=1)
        core = {entry["name"]: np.zeros(entry["shape"], dtype=np.float32)
                for entry in parameter_manifest(config)}
        readout = np.zeros((28, config.width + 7), dtype=np.float32)
        self.original = Stem(config, core, readout, [1.], [1.])
        changed = readout.copy()
        changed[0, 0] = 1.
        self.other = Stem(config, core, changed, [1.], [1.])
        self.owner = Owner(self.path)
        self.addCleanup(self.owner.close)
        self.owner.register("cell", "stem", self.original)
        self.owner.begin("cell", "leased")
        self.raw = self.owner.db.execute(
            "SELECT payload FROM models WHERE id=?",
            (self.original.identity,)).fetchone()[0]

    def replace_payload(self, raw, fingerprint=None):
        fingerprint = hashlib.sha256(raw).hexdigest() if fingerprint is None else fingerprint
        with sqlite3.connect(self.path) as writer:
            changed = writer.execute(
                "UPDATE models SET payload=?,payload_sha=? WHERE id=?",
                (raw, fingerprint, self.original.identity))
            self.assertEqual(changed.rowcount, 1)

    def snapshot_outcomes(self):
        cold = Owner(self.path)
        self.addCleanup(cold.close)
        result = {}
        for name, owner in (("warm", self.owner), ("cold", cold)):
            try:
                metadata, _ = owner.snapshot("leased")
                result[name] = {"accepted_model": metadata["model"]}
            except ValueError as error:
                result[name] = {"rejected": str(error)}
        return result

    def test_changed_payload_with_updated_digest_refuses_warm_and_cold(self):
        self.replace_payload(self.other.dumps())
        before = tuple(self.owner.db.iterdump())
        self.assertEqual(self.snapshot_outcomes(), {
            "warm": {"rejected": "model identity mismatch"},
            "cold": {"rejected": "model identity mismatch"},
        })
        self.assertEqual(tuple(self.owner.db.iterdump()), before)

    def test_payload_digest_is_rechecked_for_warm_and_cold(self):
        changed = bytearray(self.raw)
        changed[-1] ^= 1
        self.replace_payload(bytes(changed), hashlib.sha256(self.raw).hexdigest())
        before = tuple(self.owner.db.iterdump())
        self.assertEqual(self.snapshot_outcomes(), {
            "warm": {"rejected": "model bytes changed"},
            "cold": {"rejected": "model bytes changed"},
        })
        self.assertEqual(tuple(self.owner.db.iterdump()), before)

    def test_revocation_refuses_an_existing_warm_and_cold_lease(self):
        self.owner.revoke(self.original.identity)
        before = tuple(self.owner.db.iterdump())
        self.assertEqual(self.snapshot_outcomes(), {
            "warm": {"rejected": "unknown or revoked model"},
            "cold": {"rejected": "unknown or revoked model"},
        })
        self.assertEqual(tuple(self.owner.db.iterdump()), before)

    def test_unchanged_payload_reuses_model_and_preserves_the_lease(self):
        model = self.owner._model(self.original.identity)
        self.assertIs(self.owner._model(self.original.identity), model)
        before = tuple(self.owner.db.iterdump())
        self.assertEqual(self.snapshot_outcomes(), {
            "warm": {"accepted_model": self.original.identity},
            "cold": {"accepted_model": self.original.identity},
        })
        self.assertEqual(tuple(self.owner.db.iterdump()), before)

    def test_refused_row_does_not_poison_restored_valid_payload(self):
        self.replace_payload(self.other.dumps())
        self.assertEqual(self.snapshot_outcomes(), {
            "warm": {"rejected": "model identity mismatch"},
            "cold": {"rejected": "model identity mismatch"},
        })
        self.replace_payload(self.raw)
        before = tuple(self.owner.db.iterdump())
        self.assertEqual(self.snapshot_outcomes(), {
            "warm": {"accepted_model": self.original.identity},
            "cold": {"accepted_model": self.original.identity},
        })
        self.assertEqual(tuple(self.owner.db.iterdump()), before)


if __name__ == "__main__":
    unittest.main()
