from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from .fixtures import points, toy
from .replay import paired, evaluate


class Replay(unittest.TestCase):
    def test_compare_recovery(self):
        with TemporaryDirectory() as folder:
            point = points(toy(False), Path(folder), (7,))[0][0]
            pair = paired(point, "consumed", 1, 0)
            ordinary, direct = pair["regular"], pair["direct"]
            self.assertEqual((ordinary["first"], direct["last"]), (7, 7))
            self.assertEqual((ordinary["host"], ordinary["peer"], ordinary["control"]), (30, 8, 27))
            self.assertGreater(ordinary["shutdown_bytes"], 0)
            self.assertEqual(ordinary["ready_bytes"], direct["restart"]["ready_bytes"])
            self.assertEqual(ordinary["costs"]["sender"]["transactions"], 1)
            self.assertEqual(direct["started"], 0)

    def test_full_window(self):
        groups = (((((1, 1),),)*8,),)
        trial = evaluate(groups, (1,), 1, 0)
        self.assertEqual(trial["no_window"], [1])
        self.assertEqual(len(trial["paired"]), 1)
        pair = trial["paired"][0]
        self.assertEqual(pair["phase"], "done")
        self.assertEqual(pair["regular"]["costs"]["sender"]["transactions"], 0)
        self.assertEqual(pair["direct"]["last"], 8)
