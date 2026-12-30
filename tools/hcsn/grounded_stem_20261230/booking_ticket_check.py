"""Independent shape and decision checks on the fixed offline author fixture."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import datetime as dt
import json
import sys
import unittest

ROOT = Path(__file__).resolve().parent


def load(path):
    return [json.loads(l) for l in path.read_bytes().splitlines()]


class Tickets(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        ref=Path(REFERENCE)
        if sha256(ref.read_bytes()).hexdigest()!="56c786306ad40b497894e4feede4d703330e204435f2ba52fcc4204cf676d9ee":
            raise ValueError("wrong reference")
        cls.references=load(ref)
        cls.issued=load(ROOT/"booking_tickets.jsonl")
        cls.denied=load(ROOT/"booking_ticket_denials.jsonl")

    def test_complete_partition(self):
        self.assertEqual(len(self.issued),32)
        self.assertEqual(len(self.denied),96)
        self.assertEqual(sorted(x["row"] for x in self.issued+self.denied),list(range(128)))
        self.assertEqual([x["row"] for x in self.issued],
                         [i for i,r in enumerate(self.references) if r["expected"]["commit"]])
        self.assertEqual(Counter(r["details"]["domain"] for r in self.issued),{"hotel":16,"restaurant":16})
        self.assertEqual(Counter(r["reason"] for r in self.denied),
                         {k:16 for k in ["decline","modify","switch","nonexecution","query","conditional"]})
        for item in self.denied:
            self.assertEqual(item["reason"],self.references[item["row"]]["expected"]["group"])

    def test_authority_and_projection(self):
        for ticket in self.issued:
            self.assertEqual(set(ticket),{"row","epoch","scope","start","stop","details"})
            self.assertEqual((ticket["epoch"],ticket["scope"],ticket["start"],ticket["stop"]),
                             (1,"draft_only",0,2))
            for key in ("row","epoch","start","stop"):
                self.assertIs(type(ticket[key]),int)
            d=ticket["details"]
            self.assertEqual(set(d),{"domain","venue","date","time","people","rooms","nights"})
            ref=self.references[ticket["row"]]
            self.assertEqual(ref["expected"]["domain"],d["domain"])
            self.assertTrue(d["venue"] and any(d["venue"] in u for s,u in ref["history"]))
            self.assertFalse(d["venue"].casefold().startswith("the "))
            self.assertRegex(d["date"],r"^\d{2}-\d{2}$")
            dt.date.fromisoformat("2000-"+d["date"])
            for k in ("people","rooms","nights"):
                if d[k] is not None:
                    self.assertIs(type(d[k]),int)
                    self.assertTrue(1<=d[k]<=999)
            self.assertIsNotNone(d["people"])
            if d["domain"]=="restaurant":
                self.assertRegex(d["time"],r"^(?:[01]\d|2[0-3]):[0-5]\d$")
                self.assertIsNone(d["rooms"])
                self.assertIsNone(d["nights"])
            else:
                self.assertIsNone(d["time"])
                self.assertTrue(d["rooms"] and d["nights"])

    def test_latest_revision_and_counts(self):
        d={t["row"]:t["details"] for t in self.issued}
        self.assertEqual([d[i]["people"] for i in [3,35,49,70,76]],[3,4,4,3,3])
        self.assertEqual([(d[i]["date"],d[i]["nights"]) for i in [71,77]],
                         [("12-02",4),("12-15",2)])
        self.assertEqual([d[i]["time"] for i in [16,43,58,100]],["20:00","13:05","18:15","11:50"])


if __name__ == "__main__":
    REFERENCE=sys.argv.pop(1)
    unittest.main()
