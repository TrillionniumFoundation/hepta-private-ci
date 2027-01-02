"""Receipt integrity at the real durable Owner's idempotent retry boundary.

These tests alter saved result bytes without changing model or state bytes.
They test receipt binding and syntax, not arbitrary coherent database forgery.
"""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

from .model import Stem
from .owner import Owner


class RetryReceiptTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = Stem.direct("smoke", backend="numpy")
        cls.inputs = np.linspace(-.6, .6, 32)

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.path = Path(self.directory.name) / "retry.sqlite3"
        self.owner = Owner(self.path)
        self.owner.register("parent", "stem", self.model)
        self.owner.begin("parent", "episode")
        self.expected = self.owner.step("episode", 0, self.inputs, elapsed=.5)
        self.original = self.owner.db.execute("SELECT result FROM events").fetchone()[0]

    def tearDown(self):
        self.owner.close()
        self.directory.cleanup()

    def assert_rejected_without_mutation(self, encoded):
        self.owner.db.execute("UPDATE events SET result=?", (encoded,))
        before = tuple(self.owner.db.execute("SELECT * FROM "+table).fetchall()
                       for table in ("events", "sessions", "cells", "lineage", "models"))
        with patch.object(Stem, "step", side_effect=AssertionError("retry recomputed model")):
            with self.assertRaisesRegex(ValueError, "stored event result"):
                self.owner.step("episode", 0, self.inputs, elapsed=.5)
        after = tuple(self.owner.db.execute("SELECT * FROM "+table).fetchall()
                      for table in ("events", "sessions", "cells", "lineage", "models"))
        self.assertEqual(after, before)
        self.owner.db.execute("UPDATE events SET result=?", (self.original,))
        self.assertEqual(self.owner.step("episode", 0, self.inputs, elapsed=.5), self.expected)

    def test_retry_rejects_wrong_episode_generation_and_model_binding(self):
        for key, value in (("session", "other-episode"), ("sequence", 1), ("epoch", 1),
                           ("model", "0"*64), ("core", "0"*64)):
            with self.subTest(key=key):
                changed = dict(self.expected, **{key: value})
                self.assert_rejected_without_mutation(json.dumps(changed, sort_keys=True))

    def test_retry_rejects_bool_and_float_aliases_of_integer_identity(self):
        for key in ("sequence", "epoch"):
            for value in (False, 0.0):
                with self.subTest(key=key, value=value):
                    changed = dict(self.expected, **{key: value})
                    self.assert_rejected_without_mutation(json.dumps(changed, sort_keys=True))

    def test_retry_rejects_missing_extra_duplicate_and_nonobject_results(self):
        missing = dict(self.expected)
        missing.pop("core")
        extra = dict(self.expected, unexpected=True)
        for encoded in (json.dumps(missing, sort_keys=True), json.dumps(extra, sort_keys=True),
                        self.original[:-1]+', "sequence": 0}', "[]", "null", "{}"):
            with self.subTest(encoded=encoded[:60]):
                self.assert_rejected_without_mutation(encoded)

    def test_retry_rejects_nonfinite_wrong_width_and_non_numeric_values(self):
        for values in ([], self.expected["values"][:-1], self.expected["values"]+[0.],
                       [float("nan")]*28, [float("inf")]*28, [True]*28, ["0"]*28,
                       [[0.]]*28):
            with self.subTest(first=repr(values[:1]), length=len(values)):
                changed = dict(self.expected, values=values)
                self.assert_rejected_without_mutation(json.dumps(changed, sort_keys=True))

    def test_retry_rejects_noncanonical_and_oversized_storage(self):
        for encoded in (" "+self.original, self.original+" "*16384,
                        json.dumps(self.expected, separators=(",", ":"), sort_keys=True)):
            with self.subTest(length=len(encoded)):
                self.assert_rejected_without_mutation(encoded)

    def test_valid_retry_is_exact_and_does_not_repeat_model_execution(self):
        self.owner.step("episode", 1, -self.inputs, elapsed=.25)
        self.owner.close()
        self.owner = Owner(self.path)
        before = self.owner.db.execute("SELECT * FROM sessions").fetchall()
        with patch.object(Stem, "step", side_effect=AssertionError("retry recomputed model")):
            result = self.owner.step("episode", 0, self.inputs, elapsed=.5)
        self.assertEqual(result, self.expected)
        self.assertEqual(self.owner.db.execute("SELECT * FROM sessions").fetchall(), before)
        self.assertEqual(self.owner.db.execute("SELECT COUNT(*) FROM events").fetchone(), (2,))


if __name__ == "__main__":
    unittest.main()
