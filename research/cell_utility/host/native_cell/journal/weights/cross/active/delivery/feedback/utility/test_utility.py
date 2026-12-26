import asyncio
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from .theory import bands, disagreement, first


class Finite(unittest.TestCase):
    def test_extreme(self):
        self.assertEqual(disagreement(3, 0), 0)
        self.assertEqual(disagreement(0, 3), 40)
        table = {(0, 3): 40}
        self.assertEqual(first(table, 56, 0), 1)
        self.assertEqual(first(table, 56, 1), 0)
        with self.assertRaises(ValueError):
            first(table, 56, None)

    def test_interval(self):
        rows = [((x,)*40, (2*x-1,)*40) for x in (0, 1)]
        result = bands(rows, [1]*40)
        self.assertEqual(result["0"]["joint"], [-80, 80])
        self.assertEqual(result["1"]["joint"], [0, 0])
        self.assertEqual(result["1"]["exact"], 2)


ENV = ("HEPTA_CELL_BIN", "HEPTA_REBIND_HEAD")


@unittest.skipUnless(all(os.environ.get(k) for k in ENV), "local native programs")
class Consumer(unittest.TestCase):
    def test_one_input(self):
        from host.native_cell.exercise import offline
        from .run import exercise
        binaries = tuple(Path(os.environ[k]) for k in ENV)
        with offline():
            for i in (0, 1):
                with TemporaryDirectory() as tmp:
                    row = asyncio.run(exercise(binaries, Path(tmp), i, (7, 1, "any"),
                                               {(0, 3): 40}, (56,)))
                    self.assertEqual(row["model"]["service"]["reads"], 1)
                    self.assertEqual(row["rule"]["service"]["reads"], 1)
                    self.assertEqual(row["fallback"]["service"]["reads"], 2)
                    self.assertEqual(row["withdraw"]["checks"]["withheld"], 1)


if __name__ == "__main__":
    unittest.main()
