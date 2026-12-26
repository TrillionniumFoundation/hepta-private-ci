import unittest

from .balance import changes, audit
from .summary import read


class Effects(unittest.TestCase):
    def test_identity(self):
        self.assertEqual(changes(10, 9, 5, 2), dict(single=2, overlap=6, interaction=2, total=8))
        self.assertEqual(changes(10, 10, 6, 6), dict(single=0, overlap=4, interaction=0, total=4))

    def test_planned_counts(self):
        values = audit(read("results.json"))
        self.assertEqual(values, read("balance.json"))
        for counts in values["planned_order"].values():
            self.assertEqual(sorted(counts.values()), [6]*4)
        net = read("summary.json")["paired"]["together"]["elapsed"]["total"]
        self.assertEqual(values["ns"]["total"]["total"], net)
