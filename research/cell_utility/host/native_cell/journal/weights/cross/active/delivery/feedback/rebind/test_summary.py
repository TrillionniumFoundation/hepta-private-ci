"""Reconcile trial counts with the previously executed panel and all three transports."""
from collections import Counter
import json
from pathlib import Path
import unittest

HERE = Path(__file__).parent
STAGES = ("execution", "final", "withdrawal", "shutdown")
KINDS = ("first", "changed", "same")


def runs():
    raw = json.loads((HERE/"results.json").read_text())["scores"]
    prev = json.loads((HERE.parent/"reserve"/"results.json").read_text())["pairs"]
    for key, start in (("cold_start", "cold"), ("prior", "prior")):
        for arm, row in raw[key].items():
            yield row, prev[start]["runs"][arm]


def total(row, path, action, field="n", stages=STAGES):
    return sum(row[p].get(path, {}).get(action, {}).get(field, 0) for p in stages)


class Reconcile(unittest.TestCase):
    def test_previous_panel(self):
        for row, old in runs():
            live, prev = row["service"], old["service"]
            for k in ("tasks", "worlds", "reads"):
                self.assertEqual(live[k], prev[k])
            for here, there in (("confirmed", "recorded"), ("changed", "updates"),
                                ("unchanged", "spare")):
                self.assertEqual(live.get(here, 0), prev[there])
            self.assertEqual(live["demos"], old["teaching"]["demos"])
            self.assertEqual(live["teacher_reads"], old["teaching"]["reads"])
            for k in ("feedback_n", "sent", "received"):
                self.assertEqual(row["feedback"][k], old["feedback"][k])
            check, audit = row["checks"], old["withdrawal"]
            self.assertEqual(check["withdrawals"], audit["blocked"])
            self.assertEqual(check["blocked"], audit["duplicates_blocked"])
            self.assertEqual(check["changed"], audit["changed"])
            self.assertEqual(check["shadow"], audit["after_n"])
            self.assertEqual(check["same"]+check["changed"]+check.get("no_candidate", 0), 24)

    def test_publications(self):
        for row, _ in runs():
            live, audit = row["service"], row["checks"]
            accepted = Counter(first=24, changed=live["changed"]+audit["changed"],
                               same=live["unchanged"]+audit["same"])
            reads = live["tasks"]+audit["final"]+audit["shadow"]
            changes = accepted.total()-24
            self.assertEqual(total(row, "host", "approval", "read"), reads)
            self.assertEqual(total(row, "host", "approval", "bind"), accepted.total())
            self.assertEqual(total(row, "host", "approval", "retire"), changes)
            for k, n in accepted.items():
                self.assertEqual(total(row, "host", k), n)
                self.assertEqual(total(row, "host", k, "full"),
                                 24 if k == "first" else audit[k])
                self.assertEqual(total(row, "host", k, "reuse"),
                                 live["unchanged"] if k == "same" else 0)
            for path in ("cold", "full", "bind"):
                starts = accepted.total() if path == "cold" else 24
                self.assertEqual(total(row, path, "start"), starts)
                self.assertEqual(total(row, path, "close"), starts)
                self.assertEqual(total(row, path, "retire"), 0 if path == "cold" else changes)
                self.assertEqual(total(row, path, "predict"), reads)
                self.assertEqual(total(row, path, "audit")+total(row, path, "audit", "exited"),
                                 changes*2)
                for k, n in accepted.items():
                    cached = n if k == "same" and path == "bind" else 0
                    self.assertEqual(total(row, path, k), n)
                    self.assertEqual(total(row, path, k, "cached"), cached)
                    self.assertEqual(total(row, path, k, "raw"), (n-cached)*986)
                    sent = total(row, path, k, "sent")
                    reference = total(row, "full", k, "sent")
                    if cached:
                        self.assertLess(sent, reference)
                    else:
                        self.assertEqual(sent, reference)
                    self.assertEqual(total(row, path, k, "received"),
                                     total(row, "full", k, "received"))


if __name__ == "__main__":
    unittest.main()
