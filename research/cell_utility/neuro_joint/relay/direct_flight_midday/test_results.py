import unittest

from ..direct_flight.simulator import digest
from .half import ORDER
from .report import read
from .run import lock
from .score import PAIRED, extrema, utility, BILL
from .selection import FIELDS, NAMES, PAIRS, choice


class PublishedMidday(unittest.TestCase):
    def test_schedule(self):
        selected = read("selection")
        self.assertEqual(selected["source"], lock())
        obs = selected["observed"]
        self.assertEqual(len(obs["panels"]), 17)
        for panel in obs["panels"]:
            self.assertEqual(set(panel), set(NAMES))
            for name, record in panel.items():
                data = dict(zip(FIELDS, record, strict=True))
                self.assertEqual(3080+70*data["exchanges"]+data["up"]+data["down"], data["wire"])
                self.assertEqual(len(data["changes"]), 12)
                self.assertEqual(len(data["suffix"]), 12)
                a = PAIRS[name][0] if name in PAIRS else 4
                previous = None
                total = 0
                for i, (k, h) in enumerate(zip(data["suffix"], data["changes"], strict=True)):
                    self.assertEqual(choice(name, h, previous, i), k)
                    self.assertIn(k, ORDER)
                    total += 24//a+24//k
                    previous = h
                self.assertEqual(data["exchanges"], total)

    def test_scoring(self):
        selected = read("selection")
        output = read("results")
        self.assertEqual(output["source"], lock())
        self.assertEqual(output["selection"], digest(selected))
        ex = output["experiment"]
        self.assertEqual(ex["pairs"], list(map(list, PAIRED)))
        for panel, row in zip(selected["observed"]["panels"], ex["rows"], strict=True):
            diag = row["diagnostics"]
            self.assertEqual(diag["prefix_pairs"], 12*15)
            self.assertEqual(diag["resets"], 12*36)
            self.assertEqual(diag["suffix_checks"], 6*diag["same_table"])
            self.assertEqual(diag["changed_reset_action"]+diag["changed_reset_terminal"], 0)
            self.assertEqual(diag["changed_actions"]+diag["changed_success"]+diag["changed_download"], 0)
            self.assertEqual(bool(diag["terminal_mismatches"]), row["ceilings"] is None)
            if row["ceilings"] is not None:
                self.assertEqual(row["ceilings"], extrema(row["daily"]))
            for name, values in row["policies"].items():
                item = dict(zip(ex["fields"], values, strict=True))
                self.assertEqual(item["net"], item["cheap"]*10000-item["wire"]-4860000)
                self.assertGreaterEqual(item["harm"], item["raw_harm"])
                saved = dict(zip(FIELDS, panel[name], strict=True))
                self.assertEqual(saved["wire"], item["wire"])
                if row["ceilings"] is None:
                    continue
                a = PAIRS[name][0] if name in PAIRS else 4
                score = sum(utility(day[PAIRED.index((a, b))])
                            for day, b in zip(row["daily"], saved["suffix"], strict=True))-BILL
                self.assertEqual(score, item["net"])
                self.assertLessEqual(score, row["ceilings"]["unrestricted"])
                if a == 4:
                    self.assertLessEqual(score, row["ceilings"]["first_four"])
