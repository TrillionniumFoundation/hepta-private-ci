import json
from pathlib import Path
import unittest

from .audit import ARMS, PAIRS, parse, saved, totals
from .table import render


BASE = Path(__file__).parent


class Results(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = saved()
        cls.check = json.loads((BASE/"audit.json").read_text())
        cls.d = cls.data["decisions"]

    def test_exact_accounting(self):
        for name, expected in totals(self.data).items():
            self.assertEqual(self.check[name], expected)
        self.assertEqual(self.check["complete"], dict(step_groups=27, trials_groups=15, pairs=36))
        self.assertEqual(self.check["messages"]["stale"]["n"], 1115)
        self.assertEqual(self.check["messages"]["denied"]["n"], 954)
        self.assertEqual(self.check["messages"]["retired"]["n"], 954)
        self.assertEqual(self.check["ipc_B"]+self.check["native_B"], 1092744)

    def test_partition_totals(self):
        def vector(row):
            return row[0]+[v for section in row[1:] for values in section for v in values if v is not None]
        for label in ("steps", "trials"):
            groups = self.d[label]["groups"]
            for whole, parts in (("all", ("warm", "cold")), ("warm", ("same", "different")),
                                 ("all", ("airline", "retail")), ("all", ("gpt", "claude", "o4")),
                                 ("warm", ("gpt_warm", "claude_warm", "o4_warm")),
                                 ("warm", ("airline_warm", "retail_warm"))):
                self.assertEqual(vector(groups[whole]), list(map(sum, zip(*(vector(groups[p]) for p in parts)))))
        steps = self.d["steps"]["groups"]
        for parts in (("covered", "gap"), tuple("warm_state"+str(i) for i in range(5))):
            self.assertEqual(vector(steps["warm"]), list(map(sum, zip(*(vector(steps[p]) for p in parts)))))

    def test_actual_movements(self):
        warm = parse(self.d, "warm")
        self.assertEqual(warm["pairs"]["C", "F"], [1243, 227, 271, 11, 5])
        self.assertEqual(warm["pairs"]["C", "G"], [47, 1, 0, 1, 0])
        self.assertEqual(warm["arms"]["C"][2], warm["arms"]["G"][2])
        self.assertLess(warm["arms"]["C"][2], warm["arms"]["always"][2])
        self.assertEqual(parse(self.d, "gap")["pairs"]["C", "F"], warm["pairs"]["C", "G"])
        for name, (summary, sizes, changes) in self.d["trials"]["groups"].items():
            steps = parse(self.d, name)["arms"]
            for k, (size,) in zip(ARMS, sizes, strict=True):
                self.assertTrue(0 <= size*8-steps[k][2] <= 7*summary[0])
            for (a, b), (shorter, longer, same) in zip(PAIRS, changes, strict=True):
                self.assertEqual(shorter+longer+same, summary[0])

    def test_full_table(self):
        self.assertEqual(render(self.data, "warm").strip(), (BASE/"PAIRS.md").read_text().strip())
        for group in self.d["steps"]["groups"]:
            self.assertEqual(render(self.data, group).count("→"), 36)
