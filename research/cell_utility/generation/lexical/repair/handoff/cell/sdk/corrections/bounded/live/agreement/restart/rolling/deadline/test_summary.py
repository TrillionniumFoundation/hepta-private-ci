import unittest

from .summary import read, summary
from .timed import ROLES, READY_NS, REPLY_NS, GRACE_NS


class Counts(unittest.TestCase):
    def test_results(self):
        data = read("results.json")
        self.assertTrue(all(data["publisher_exit"].values()))
        self.assertEqual((data["ready_ns"], data["reply_ns"], data["grace_ns"]), (READY_NS, REPLY_NS, GRACE_NS))
        self.assertEqual(len(data["controls"]), 9)
        report = summary()
        self.assertEqual(report, read("summary.json"))
        for phase in ("start", "reply"):
            self.assertEqual(report[phase]["denied"], 12)
            for role in ROLES:
                stats = report[phase]["retries"][role]
                self.assertEqual(stats["admitted"], 4*int(phase == "reply"))
                self.assertEqual(stats["finished"], 4*int(phase == "reply" and role == "sender"))
                self.assertEqual(stats["reader_ahead"], 4*int(phase == "reply" and role == "reader"))
                self.assertEqual(stats["reader_ahead"], stats["repeated"])
            for rows in data["delays"][phase].values():
                for row in rows.values():
                    self.assertTrue(row["exclusion"]["held"])
                    self.assertGreaterEqual(row["timeout"]["alive"], 1)
