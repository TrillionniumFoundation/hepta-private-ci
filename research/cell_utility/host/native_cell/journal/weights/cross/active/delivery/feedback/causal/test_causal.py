import asyncio
from fractions import Fraction
from itertools import product
import os
from pathlib import Path
from tempfile import gettempdir
import unittest

from host.native_cell.exercise import offline
from .online import Certificate, Experts, Strategy, controls, losses
from .run import experiment


class Online(unittest.TestCase):
    def test_cold_and_missing(self):
        strategy = Strategy(91)
        for i in range(1, 31):
            selected, _ = strategy.choose(i)
            self.assertTrue(all(selected["missing_"+p] == 9 for p in "BIF"))
            strategy.settle(i, (0, 1, 2, 0), ((),)*8)
        self.assertEqual(strategy.books["full"].trials, 30)
        self.assertEqual(strategy.books["missing"].trials, 0)
        self.assertGreater(sum(losses(((),)*8)[9][2]-losses(((),)*8)[0][2] for _ in range(30)), 5)

    def test_pending_and_retirement(self):
        strategy = Strategy(21)
        issued, _ = strategy.choose(1)
        with self.assertRaises(ValueError):
            strategy.choose(2)
        strategy.settle(1, controls(1, False), ((1, 2),))
        with self.assertRaises(ValueError):
            strategy.settle(1, controls(1, False), ((1, 2),))
        strategy.retire()
        new, _ = strategy.choose(2)
        self.assertTrue(all(new["revoke_"+p] == issued["D"] for p in "BIFH"))
        with self.assertRaises(ValueError):
            strategy.settle(2, controls(2, False), ((),))

    def test_exact_means(self):
        for tape in product((0, 1, 2), repeat=4):
            expert, cert = Experts(71), Certificate()
            for i, flag in enumerate(tape):
                points = losses(((1,)*(i+1),)*(i+3))
                choices, weights = expert.choose()
                cert.add(flag, weights, choices[3], points)
                if flag == 0:
                    expert.add(points)
            self.assertEqual(cert.result()["admitted"], tape.count(0))
        model = Experts(312)
        choice, weights = model.choose()
        points = losses(((),)*8)
        cert = Certificate()
        cert.add(0, weights, choice[3], points)
        self.assertEqual(cert.total, Fraction(3, 2))

    def test_possession_is_not_consent(self):
        x, y = Strategy(2), Strategy(2)
        for i in range(1, 6):
            left, _ = x.choose(i)
            right, _ = y.choose(i)
            self.assertEqual(left, right)
            for stream in (x, y):
                stream.settle(i, (0, 1, 2, 0), ((),)*9)
        self.assertNotEqual(x.books["full"].table, x.books["missing"].table)
        self.assertEqual(x.books["deny"].table, x.books["missing"].table)


@unittest.skipUnless(os.environ.get("HEPTA_CELL_BIN"), "native executable")
class SDK(unittest.TestCase):
    def test_interrupted_branch(self):
        gettempdir()
        worker = Path(os.environ["HEPTA_CELL_BIN"])
        held = {(i, r): ((), (1, 2, 1), (1,)*i) for r in (1, 2, 3) for i in range(3)}
        with offline():
            report = asyncio.run(experiment("airline", worker, held, 9))
        self.assertEqual(report["status"]["settlements"], 9)
        self.assertEqual(report["bounds"]["full"]["admitted"], 9)
        self.assertEqual(report["bounds"]["missing"], report["bounds"]["deny"])
        self.assertEqual(report["bounds"]["revoke"]["admitted"], 4)
        self.assertEqual(report["ipc"]["expired"]["n"], 1)
        self.assertEqual(report["ipc"]["denied"]["n"], 1)
