import asyncio
import os
from tempfile import gettempdir
import unittest

from host.native_cell.exercise import offline
from . import market, study
from .cross import menus, unpack, ticket, using, PURPOSE
from .policy import PARTS
from .summary import fold


class Cross(unittest.TestCase):
    def test_menus(self):
        seen = []
        for k in range(2):
            rows = menus(k)
            self.assertEqual(len(rows),420)
            sample = menus(k,teaching=True)
            self.assertEqual(len(sample),280)
            self.assertTrue(set(sample).issubset(rows))
            pairs = {frozenset(q[:2]) for case in rows for q in case}
            old = {frozenset(q[:2]) for case in market.cases(k) for q in case}
            self.assertFalse(pairs & old)
            self.assertEqual(len(pairs),50)
            seen.append(pairs)
        self.assertFalse(seen[0]&seen[1])

    def test_transfer(self):
        grants = {k:[bytes([3*i+j])*32 for j in range(3)] for i,k in enumerate(PARTS)}
        grants = {k:[x.hex() for x in v] for k,v in grants.items()}
        data = dict(folder="mock",worker="bin",shadows=grants,purpose=PURPOSE,approved=True)
        binary = ticket(data)
        self.assertEqual(unpack(binary),data)
        with self.assertRaises(ValueError):
            unpack(binary[1:])
        with self.assertRaises(ValueError):
            ticket(dict(data,approved=False))

    @unittest.skipUnless(os.environ.get("SWITCH_SYNTHETIC_TEST")=="1","explicit SDK opt-in")
    def test_integration(self):
        worker = os.environ["HEPTA_CELL_BIN"]
        gettempdir()
        with offline(),using(True):
            report = asyncio.run(study.experiment("--synthetic",worker,0))
        self.assertEqual(fold(report)["learned"],report["training"]["actions"])
        self.assertLess(report["reader_pipe"]["sent"],report["reader_pipe"]["json_bytes"])
        self.assertEqual(report["service"]["audit"]["all_options"],48)
