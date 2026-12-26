"""Synthetic independent counts for all branches, with trial and parallel boundaries."""
import random
import unittest

from .audit import candidates, checked
from .policy import ARMS, TRAINED, frequency
from .study import exercise


class Audit(unittest.TestCase):
    def test_all_rules(self):
        rng = random.Random(619)
        for code in (0, 5, 255):
            def trial():
                return tuple(tuple((rng.choice((3, 7, 12, 13)), rng.randrange(3))
                                   for _ in range(1+rng.randrange(4))) for _ in range(rng.randrange(6)))
            stream = tuple(tuple(trial() for _ in range(4)) for _ in range(40))
            table = frequency([trial() for _ in range(60)])
            for rule in ARMS:
                teachers = [(0, code, table)] if rule in TRAINED else []
                rows = tuple(candidates(stream, rule, code, table if teachers else None))
                for d in (0, 8, 16, 32):
                    ref = exercise(rule, code, stream, teachers, d)["counts"]
                    audit = checked(rows, d or 1, ref)
                    total = sum(audit[k] for k in ("quota_loss", "wrong_candidate_or_no_hit", "excess_errors"))
                    self.assertEqual(total, ref["errors"]-ref["hits"])
