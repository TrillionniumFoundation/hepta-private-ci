import asyncio
from collections import Counter, defaultdict
import os
from pathlib import Path
import tempfile
import unittest

from .lower import possible
from .tree import Solver, answer, outcomes


class Finite(unittest.TestCase):
    def test_exact_costs(self):
        for n, depth, misses, reads, questions, worst in (
                (5, 6, 0, 530, 356, 11), (5, 7, 0, 523, 361, 11),
                (6, 7, 2, 1227, 830, 13), (6, 8, 0, 1216, 846, 12)):
            engine = Solver(n)
            self.assertEqual(engine.value(engine.universe, depth),
                             (misses, reads, questions, worst))
            self.assertEqual(engine.certificate(depth)["reads"], reads)
            self.assertEqual(engine.certificate(depth, worst=True)["worst"], worst)

    def test_independent_capacity(self):
        self.assertFalse(possible(5, 5, 0)[0])
        self.assertTrue(possible(5, 6, 0)[0])
        self.assertFalse(possible(6, 7, 1)[0])

    def test_indistinguishable_without_full(self):
        for n in (5, 6):
            for m, b, family in outcomes(n):
                if family == "one":
                    a, c = (m, b, family), (m, b, "parity")
                    for x in range(1 << n):
                        if x.bit_count() <= 2:
                            self.assertEqual(answer(a, x), answer(c, x))
                    self.assertNotEqual(answer(a, (1 << n)-1), answer(c, (1 << n)-1))


@unittest.skipUnless(all(os.getenv(k) for k in
                         ("HEPTA_CELL_BIN", "HEPTA_JOURNAL_BIN", "HEPTA_ACTIVE_HEAD")),
                     "export all three worker paths")
class Workflow(unittest.TestCase):
    def test_single_fixture(self):
        from host.native_cell.exercise import offline
        from .panel import one, proof
        inputs = [Path(os.environ[k]) for k in
                  ("HEPTA_CELL_BIN", "HEPTA_JOURNAL_BIN", "HEPTA_ACTIVE_HEAD")]
        with tempfile.TemporaryDirectory() as tmp, offline():
            solver, certificate = proof(6)
            result = defaultdict(Counter)
            asyncio.run(one(Path(tmp), *inputs, solver, certificate["depth"], "seven",
                            (21, 1, "parity"), result))
            self.assertEqual(result["seven"]["done"], 41)
            self.assertEqual(result["hand"]["reads"], result["seven"]["reads"])
            self.assertEqual(result["lesson"]["reads"], 10)
            self.assertEqual(result["native_seven"]["support_errors"], 0)


if __name__ == "__main__":
    unittest.main()
