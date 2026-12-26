import asyncio
from itertools import chain
import os
from tempfile import gettempdir
import unittest

from host.native_cell.exercise import offline
from .. import cross
from .study import sample,MAIN,WAIT,train


class Pairs(unittest.TestCase):
    def test_fixed_panel(self):
        for side in (0,1):
            rows = sample(side,False)
            self.assertEqual(len(rows),64)
            self.assertEqual(len(set(chain.from_iterable(rows))),192)
            self.assertTrue(set(rows).issubset(cross.menus(side)))

    @unittest.skipUnless(os.environ.get("SWITCH_SYNTHETIC_TEST")=="1","explicit SDK opt-in")
    def test_local_control(self):
        worker=os.environ["HEPTA_CELL_BIN"]
        gettempdir()
        with offline(),cross.using(True):
            entry = asyncio.run(train("--synthetic",worker,0))
        client = entry["client"]
        self.assertTrue(all(client["controls"].values()))
        self.assertEqual(set(client["normal"]),set(MAIN))
        self.assertEqual(set(client["waited"]),set(WAIT))
        self.assertGreater(client["gate"]["compact"]["usage"]["equal"],0)
        self.assertEqual(client["gate"]["full"]["usage"].get("equal",0),0)
        self.assertGreater(client["gate"]["compact"]["start"]["saved"],0)
