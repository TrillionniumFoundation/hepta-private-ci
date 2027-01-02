"""CPU arithmetic and emitted-Core diagnostics, not native HIA qualification."""
from dataclasses import replace
from fractions import Fraction as F
import random
import unittest

from .native_q15 import MAX_N, SCALE, WORD_MAX, core_program, prepare, reference
from .reference import FrozenGate, PairedInterval, evaluate


def gate(n=4, **changes):
    return replace(FrozenGate(1, 1, n, F(1, 20), F(-1)), **changes)


def intervals(n, lower=F(1, 2)):
    return [PairedInterval(str(i), lower, F(1)) for i in range(n)]


def interpret(program, words):
    """Diagnostic evaluator over exactly this emitted subset, using u64 semantics."""
    block = program["functions"][0]["blocks"][0]
    env = dict(zip((p["name"] for p in block["params"]), words))
    for item in block["ops"]:
        code, args = item["op"], [env[x] for x in item["args"]]
        if code == "const":
            value = item["attrs"]["value"]
        elif code == "int.sub.checked":
            if args[0] < args[1]:
                return {"status": "trapped"}
            value = args[0] - args[1]
        elif code == "int.mul.wrap":
            value = args[0] * args[1] & WORD_MAX
        elif code == "int.add.wrap":
            value = (args[0] + args[1]) & WORD_MAX
        elif code in ("int.shl.checked", "int.shr.checked"):
            if args[1] >= 64:
                return {"status": "trapped"}
            value = ((args[0] << args[1]) & WORD_MAX if code == "int.shl.checked"
                     else args[0] >> args[1])
        elif code == "compare.gt":
            value = args[0] > args[1]
        elif code == "compare.ge":
            value = args[0] >= args[1]
        elif code == "select":
            value = args[1] if args[0] else args[2]
        else:
            raise AssertionError("unreviewed operator: " + code)
        env[item["out"][0]["name"]] = value
    return {"status": "returned", "values": [env[x] for x in block["term"]["values"]]}


class NativeQ15Tests(unittest.TestCase):
    def test_actual_acceptance_boundary(self):
        for offset, answer in ((-1, 0), (0, 1), (1, 1)):
            self.assertEqual(reference((1, 1, 4, 6 * SCALE + offset, 0, 6)),
                             {"status": "returned", "values": [answer]})
        for total in (0, 4 * SCALE):
            self.assertEqual(reference((1, 1, 4, total, SCALE, 6)),
                             {"status": "returned", "values": [0]})

    def test_rounding_direction_is_conservative(self):
        frozen = gate(minimum_gain=F(-1) + F(1, 4 * SCALE))
        rows = intervals(4, F(1, 2) - F(1, 4 * SCALE))
        self.assertEqual(prepare(frozen, rows), (1, 1, 4, 6 * SCALE - 4, 1, 6))
        self.assertEqual(reference(prepare(frozen, rows))["values"], [0])
        self.assertEqual(reference((1, 1, 4, 6 * SCALE, 0, 6))["values"], [1])
        self.assertEqual(prepare(gate(), intervals(4, F(-1, 3)))[3],
                         4 * SCALE + 4 * (-SCALE // 3))

    def test_complete_frozen_sample_and_interval_validation(self):
        bad = [(gate(alpha=F(1, 10)), intervals(4)),
               (gate(MAX_N + 1), []), (gate(round_index=0), intervals(4)),
               (gate(comparisons=65), intervals(4)), (gate(minimum_gain=F(2)), intervals(4)),
               (gate(), intervals(3)), (gate(), [intervals(1)[0]] * 4),
               (gate(), [PairedInterval("bad", F(2), F(1))] + intervals(3))]
        for frozen, rows in bad:
            with self.assertRaises(ValueError):
                prepare(frozen, rows)
        unresolved = intervals(4, F(-1))
        self.assertEqual(prepare(gate(), unresolved)[3], 0)
        self.assertEqual(reference(prepare(gate(), unresolved))["values"], [0])

    def test_domain_and_untrusted_witness(self):
        for column, values in enumerate(((0, 65536, WORD_MAX), (0, 65, WORD_MAX),
                                         (0, MAX_N + 1, WORD_MAX),
                                         (8 * SCALE + 1, WORD_MAX),
                                         (2 * SCALE + 1, WORD_MAX),
                                         (0, 5, 7, 44, WORD_MAX))):
            for value in values:
                row = [1, 1, 4, 6 * SCALE, 0, 6]
                row[column] = value
                self.assertEqual(reference(row), {"status": "trapped"})
        for row in ((True, 1, 4, 6 * SCALE, 0, 6), (1, 1, -1, 0, 0, 6),
                    (1, 1, 4, 0, 0, 1 << 64), (1, 1, 4)):
            with self.assertRaises(ValueError):
                reference(row)

    def test_new_acceptance_implies_original_rational_acceptance(self):
        rng, accepted = random.Random(2027010201), 0
        cases = [(1, 1, 4), (1, 1, 9), (65535, 64, MAX_N), (1, 64, MAX_N)]
        cases += [(rng.randint(1, 65535), rng.randint(1, 64),
                   rng.choice((4, 9, 64, 128, 256))) for _ in range(96)]
        for index, (t, comparisons, n) in enumerate(cases):
            minimum = F(-1) if index % 3 else F(rng.randint(-16, 16), 16)
            frozen = gate(n, round_index=t, comparisons=comparisons, minimum_gain=minimum)
            rows = [PairedInterval(str(i), F(rng.randint(-64, 64), 64), F(1))
                    for i in range(n)]
            words = prepare(frozen, rows)
            self.assertLessEqual(F(words[3], SCALE) - n, sum(r.lower for r in rows))
            self.assertGreaterEqual(F(words[4], SCALE) - 1, minimum)
            result = reference(words)
            self.assertEqual(result["status"], "returned")
            if result["values"] == [1]:
                accepted += 1
                self.assertTrue(evaluate(frozen, rows)["numerical_inequality_accepts"])
        self.assertGreater(accepted, 10)

    def test_emitted_core_against_workload_and_signed_arithmetic_bounds(self):
        from .build_native_q15 import workload
        program, cases = core_program(), workload()["cases"]
        self.assertEqual(len(cases), len({tuple(c["arguments"]) for c in cases}))
        self.assertEqual(len(cases), 512)
        for case in cases:
            self.assertEqual(interpret(program, case["arguments"]), case["expected"])
        self.assertLess(20 * 65535 * 65536 * 64, 1 << 43)
        self.assertLess(2 * (2 * MAX_N * SCALE) ** 2, 1 << 63)
        self.assertLess(3 * 43 * MAX_N * SCALE * SCALE, 1 << 63)


if __name__ == "__main__":
    unittest.main()
