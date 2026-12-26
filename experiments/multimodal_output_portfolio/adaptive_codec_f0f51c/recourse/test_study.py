"""Temporary, wholly synthetic lifecycle tests. No real roster or result is touched."""

import io
import json
import tempfile
import unittest
from contextlib import ExitStack, redirect_stdout
from pathlib import Path
from unittest.mock import patch

import numpy as np
from select_rule import save

import assessment as ev
import freeze_nine
import score_nine
import screen
import train_nine
from test_generator import fixture


class Study(unittest.TestCase):
    def test_study(self):
        data = {}
        for i, s in enumerate(("train", "validation", "final")):
            raw, _, _ = fixture(12)
            raw["actor"] += 20 * i
            raw["frames"][:, :12] += np.uint8(i)
            data[s] = raw

        def read(study, stage, group):
            self.assertEqual(group, "test")
            return data[stage], {
                "rates": {44100: 12},
                "panel_sha256": "synthetic_" + stage,
            }

        with (
            tempfile.TemporaryDirectory() as tmp,
            ExitStack() as guard,
            redirect_stdout(io.StringIO()),
        ):
            folder = Path(tmp)
            guard.enter_context(patch.object(screen, "groups", return_value="test"))
            guard.enter_context(patch.object(screen, "load", side_effect=read))
            for module in (train_nine, freeze_nine):
                guard.enter_context(patch.object(module, "WARM", 2))
                guard.enter_context(patch.object(module, "STEPS", 1))
            guard.enter_context(patch.object(train_nine, "BATCH", 4))
            guard.enter_context(patch.object(ev, "DRAWS", 256))
            args = folder, folder, folder
            train_nine.run(*args, ["direct", "hepta"], (17, 71, 131))
            lock = freeze_nine.freeze(*args)
            self.assertEqual(len(lock["rules"]), 30)
            path = folder / "lock.json"
            save(path, lock)
            result = score_nine.assess(*args, path, "final")
            self.assertEqual(result["models"], 30)
            self.assertEqual(result["people"], 7)
            self.assertEqual(
                set(result["contrasts"]), {"feedback", "training", "dynamics"}
            )
            self.assertEqual(len(result["means"]), 10)
            # Replacing a policy in an otherwise valid file must fail before scoring.
            wrong = json.loads(path.read_bytes())
            wrong["rules"]["hepta-17-E"]["plans"]["flex"]["J"] += 0.1
            altered = folder / "wrong.json"
            save(altered, wrong)
            with self.assertRaisesRegex(ValueError, "different fitted policy"):
                score_nine.assess(*args, altered, "validation")
            # A cross-split actor must be rejected before any final forecast.
            data["final"]["actor"][0] = 0
            with self.assertRaisesRegex(ValueError, "unexpected evaluation data"):
                score_nine.assess(*args, path, "final")


if __name__ == "__main__":
    unittest.main()
