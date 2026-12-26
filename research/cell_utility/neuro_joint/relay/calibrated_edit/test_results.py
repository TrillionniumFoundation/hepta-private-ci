import json
from unittest import TestCase

from .lock import HERE
from .scoring import gates,speed


class Report(TestCase):
    def test_split(self):
        frozen = json.loads((HERE/"frozen.json").read_text())
        trial = json.loads((HERE/"results.json").read_text())
        self.assertEqual(trial["stamp"],frozen["stamp"])
        self.assertEqual(trial["gates"],gates(trial["paired"],trial["checks"]))
        parts = frozen["assignment"]
        self.assertEqual(parts["calibration"]["dialogues"],3969)
        self.assertEqual(parts["train"]["dialogues"],3969)
        self.assertEqual(sum(row["steps"] for row in parts.values()),164982)
        self.assertEqual(sum(row["dialogues"] for row in parts.values()),16142)
        self.assertEqual(len(set(row["stamp"] for row in parts.values())),10)
        for rows in frozen["checks"].values():
            self.assertEqual(rows["repeat"]["rows"],8*parts["0"]["steps"])
            self.assertEqual(rows["complete"]["rows"],83762)
            for cert in rows.values():
                self.assertGreater(cert["minimum"],0.)
                self.assertLessEqual(cert["relative"],cert["tight"]+1e-9)
                if cert["loose"] is not None:
                    self.assertLessEqual(cert["tight"],cert["loose"]+1e-9)

    def test_cost(self):
        clock = json.loads((HERE/"timing.json").read_text())
        self.assertEqual(clock["speed"],speed(clock["train"]))
        for s,rows in clock["train"].items():
            if not s.isdigit():
                continue
            for arm in rows:
                t = arm["calibrated"]
                for field in ("cpu","wall"):
                    self.assertEqual(t["cold"][field],t["acquire"][field]+t["charged"][field])
                    self.assertEqual(t["cold_combined"][field],t["acquire"][field]+t["combined"][field])
                    self.assertEqual(t["cold_rebuild"][field],t["acquire_check"][field]+t["rebuild"][field])
