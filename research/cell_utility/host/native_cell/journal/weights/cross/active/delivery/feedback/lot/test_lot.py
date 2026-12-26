"""Verify the contract and decisions before any real draw. Do not run live panels here."""
from collections import Counter
from fractions import Fraction as Q
import json
from pathlib import Path
import unittest

from ..option.audit import TABLE
from ..option.planner import primary
from ..policy import WORLDS
from ....tree import answer
from .contract import availability, contract, population
from .routing import Choice, Gate, WIDTH, bands, decide, waiting
from .run import complete


class Cases(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plans = primary()
        cls.roster, cls.rates = population(cls.plans)
        cls.locked = json.loads(Path(__file__).with_name("contract.json").read_text())

    def test_assignment(self):
        self.assertEqual({tuple(answer(h, x) for x in range(64)) for h in WORLDS}, set(TABLE))
        self.assertEqual(self.locked, contract(self.plans))
        rows = self.roster
        fixed = availability(rows)
        self.assertEqual(len(fixed), 69)
        self.assertEqual(self.locked["boundary"], "1")
        self.assertEqual(self.locked["below"], 51)
        self.assertEqual(self.locked["tied"], 26)
        self.assertEqual(sum(Q(rows[i].w, rows[i].r) == 1 for i in fixed), 18)
        for k in fixed:
            for j in rows.keys()-fixed:
                self.assertLess((Q(rows[k].w, rows[k].r), k), (Q(rows[j].w, rows[j].r), j))

    def test_choice_only_sees_prefix(self):
        for part, plan in enumerate(self.plans):
            for i, row in enumerate(TABLE):
                prefix = tuple((x, row[x]) for x in plan.inputs[:3])
                offer = self.roster.get((part, i))
                for ticket, _ in bands(self.rates):
                    expected = "base" if offer is None else (
                        "wait" if ticket*offer.r < WIDTH else "paid")
                    pick = decide("fixed", plan, part, prefix, self.rates, ticket)
                    self.assertEqual(pick.role, expected)
                    self.assertEqual(pick, decide("reactive", plan, part, prefix, self.rates, ticket))
        with self.assertRaises(ValueError):
            decide("fixed", plan, part, prefix[:2], self.rates, 0)

    def test_exact_support(self):
        total = Counter()
        schedule = {}
        for ticket in range(WIDTH):
            bits = tuple(waiting(ticket, r) for r in self.rates.values())
            schedule[bits] = schedule.get(bits, 0)+1
            for i, flag in enumerate(bits):
                total[i] += int(flag)
        self.assertEqual(list(schedule.values()), [63, 7, 20, 120, 105, 315])
        for i, r in enumerate(self.rates.values()):
            self.assertEqual(total[i]*r, WIDTH)

    def test_hidden_until_committed(self):
        for grant in (False, True):
            gate = Gate(grant)
            with self.assertRaises(ValueError):
                gate.reveal(3)
            gate.commit(Choice("wait", 4, None))
            with self.assertRaises(ValueError):
                gate.reveal(3)
            self.assertIs(gate.reveal(4), grant)
            with self.assertRaises(ValueError):
                gate.reveal(4)
            with self.assertRaises(ValueError):
                gate.commit(Choice("paid", 4, 0))
            for role in ("paid", "base"):
                gate = Gate(grant)
                gate.commit(Choice(role, 4, None))
                with self.assertRaises(ValueError):
                    gate.reveal(4)

    def test_second_mover(self):
        rows = self.roster
        totals = Counter()
        for band in self.locked["bands"]:
            flags = {k: int(band["first"]*row.r < WIDTH) for k, row in rows.items()}
            certain = sum(row.a for k, row in rows.items() if not flags[k])
            choices = sorted(flags[k]*row.w for k, row in rows.items())
            self.assertEqual(sum(choices[:69])+certain, band["reactive"]["saved"])
            for role in ("reactive", "fixed"):
                totals[role] += Q(band[role]["saved"]*band["mass"], WIDTH)
        self.assertEqual(totals, {"fixed": Q(56009, 630), "reactive": Q(2697, 35)})

    def test_missing_coverage(self):
        with self.assertRaises(ValueError):
            complete({"live": Counter(segments=80)}, Counter(segments=159))
