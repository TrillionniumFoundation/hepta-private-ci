"""Semantic diagnostics for the one-trap expression; no native proof claim."""
import hashlib
from math import isqrt
import random
import unittest
from .build_native_q15_bucket import encode, workload
from .native_q15 import MAX_N, SCALE, WORD_MAX
from .native_q15_bucket import bucket_bits, core_program as old_core, reference as old_reference
from .native_q15_bucket_guard import FACTOR, core_program, reference


def interpret(program, words):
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
        elif code == "int.sub.wrap":
            value = (args[0] - args[1]) & WORD_MAX
        elif code == "int.mul.wrap":
            value = args[0] * args[1] & WORD_MAX
        elif code == "int.add.wrap":
            value = (args[0] + args[1]) & WORD_MAX
        elif code == "bit.and":
            value = args[0] & args[1]
        elif code == "bool.and":
            value = args[0] and args[1]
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


class CombinedGuardTests(unittest.TestCase):
    def compare(self, words):
        expected = old_reference(words)
        self.assertEqual(reference(words), expected)
        self.assertEqual(interpret(core_program(), words), expected)
        return expected

    def test_identical_frozen_workload(self):
        cases = workload()
        self.assertEqual(hashlib.sha256(encode(cases)).hexdigest(),
                         "9b82dcc82d0f51505542f3e2797bf9c9a042ea23e5079e45e2be62c83da31c9a")
        for case in cases["cases"]:
            self.assertEqual(self.compare(case["arguments"]), case["expected"])
            self.assertEqual(interpret(old_core(), case["arguments"]), case["expected"])

    def test_raw_words_cannot_pass_by_wrap_or_mask(self):
        bad = [(0, 65537), (1, 257), (2, (1 << 48) + 1), (2, 65537),
               (3, (1 << 32) + 24 * SCALE), (4, 1 << 32)]
        for column, value in bad:
            words = [1, 1, 48, 24 * SCALE, 0]
            words[column] = value
            self.assertEqual(self.compare(words), {"status": "trapped"})
        rng = random.Random(2027010205)
        for _ in range(256):
            self.compare([rng.randrange(1 << 64) for _ in range(5)])
        for words in ((65535, 64, MAX_N, 2 * MAX_N * SCALE, 0),
                      (65535, 64, MAX_N, 2 * MAX_N * SCALE, 2 * SCALE)):
            self.assertEqual(self.compare(words)["status"], "returned")

    def test_actual_threshold_with_positive_offsets(self):
        rng = random.Random(2027010206)
        for _ in range(256):
            t, comparisons, n = rng.randint(1, 65535), rng.randint(1, 64), rng.randint(258, MAX_N)
            k = bucket_bits(20 * t * (t + 1) * comparisons)
            threshold = k * n * FACTOR
            gap = isqrt(threshold)
            gap += gap * gap < threshold
            delta = rng.randint(1, SCALE)
            for offset, answer in ((-1, 0), (0, 1), (1, 1)):
                self.assertEqual(self.compare((t, comparisons, n, n * delta + gap + offset, delta)),
                                 {"status": "returned", "values": [answer]})

    def test_closed_operator_profile_and_single_trap(self):
        ops = core_program()["functions"][0]["blocks"][0]["ops"]
        self.assertLessEqual(len(ops), 64)
        self.assertEqual([o["op"] for o in ops if ".checked" in o["op"]], ["int.sub.checked"])
        allowed = {"const", "int.sub.checked", "int.sub.wrap", "int.mul.wrap", "int.add.wrap",
                   "bit.and", "bool.and", "compare.gt", "compare.ge", "select"}
        self.assertLessEqual({o["op"] for o in ops}, allowed)
        for words in ((True, 1, 1, 0, 0), (1, 1, 1, -1, 0), (1, 1, 1, 0, 1 << 64), (1,)):
            with self.assertRaises(ValueError):
                reference(words)
        self.assertLess((2 * MAX_N * SCALE) ** 2, 1 << 63)
        self.assertLess(43 * MAX_N * FACTOR, 1 << 63)


if __name__ == "__main__":
    unittest.main()
