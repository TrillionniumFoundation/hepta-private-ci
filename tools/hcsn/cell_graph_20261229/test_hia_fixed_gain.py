"""Exact-oracle and adversarial-witness checks before native qualification."""

from copy import deepcopy
from fractions import Fraction
import unittest

from build_hia_fixed_gain import (NOISE_MAX, QUOTIENT_MAX, STATE_MAX, WORD_MAX,
                                  core_program, reference, workload)


def interpret(program, arguments):
    """Small unsigned instruction interpreter, not an HIA admission or ISA proof."""
    function = program["functions"][0]
    if len(arguments) != len(function["params"]):
        raise ValueError("incorrect argument count")
    if any(type(word) is not int or not 0 <= word <= WORD_MAX for word in arguments):
        return {"status": "trapped"}
    values = dict(zip((param["name"] for param in function["params"]), arguments))
    for operation in function["blocks"][0]["ops"]:
        args = [values[name] for name in operation["args"]]
        name = operation["op"]
        if name == "const":
            result = operation["attrs"]["value"]
        elif name == "int.add.checked":
            result = args[0] + args[1]
            if result > WORD_MAX:
                return {"status": "trapped"}
        elif name == "int.sub.checked":
            result = args[0] - args[1]
            if result < 0:
                return {"status": "trapped"}
        elif name == "int.mul.wrap":
            result = (args[0] * args[1]) & WORD_MAX
        elif name == "compare.gt":
            result = args[0] > args[1]
        elif name == "compare.ge":
            result = args[0] >= args[1]
        elif name == "select":
            result = args[1] if args[0] else args[2]
        else:
            raise ValueError("unsupported test instruction: " + name)
        values[operation["out"][0]["name"]] = result
    return {"status": "returned",
            "values": [values[name] for name in function["blocks"][0]["term"]["values"]]}


class FixedGainTests(unittest.TestCase):
    def test_complete_frozen_workload_matches_exact_oracle(self):
        program = core_program()
        cases = workload()["cases"]
        self.assertEqual(len({tuple(row["arguments"]) for row in cases}), 512)
        for row in cases:
            with self.subTest(arguments=row["arguments"]):
                self.assertEqual(interpret(program, row["arguments"]), row["expected"])

    def test_all_residues_at_small_and_maximum_quotients(self):
        program = core_program()
        for mode, a, b in ((0, Fraction(1, 2), Fraction(1, 4)),
                           (1, Fraction(5, 8), Fraction(1, 8))):
            for qx, qy in ((0, 0), (1, 2), (QUOTIENT_MAX, QUOTIENT_MAX)):
                for rx in range(8):
                    for ry in range(8):
                        for noise in (0, NOISE_MAX):
                            x, y = 8 * qx + rx, 8 * qy + ry
                            exact = a * x + b * y
                            expected = {"status": "returned", "values": [
                                -(-exact.numerator // exact.denominator) + noise]}
                            args = [x, y, qx, qy, mode, noise]
                            self.assertEqual(interpret(program, args), expected, args)
                            self.assertEqual(reference(args), expected, args)

    def test_incorrect_quotients_and_wrap_aliases_trap(self):
        program = core_program()
        for mode in (0, 1):
            for x, y in ((0, 0), (7, 7), (8, 9), (STATE_MAX, STATE_MAX)):
                for index in (2, 3):
                    for candidate in (0, 1, QUOTIENT_MAX, QUOTIENT_MAX + 1,
                                      1 << 61, (1 << 61) + 1, WORD_MAX):
                        args = [x, y, x // 8, y // 8, mode, 0]
                        if candidate == args[index]:
                            continue
                        args[index] = candidate
                        self.assertEqual(interpret(program, args), {"status": "trapped"}, args)
                        self.assertEqual(reference(args), {"status": "trapped"}, args)

    def test_domain_guards_reject_invalid_state_mode_and_noise(self):
        program = core_program()
        for index, invalid in ((0, STATE_MAX + 1), (1, STATE_MAX + 1),
                               (0, WORD_MAX), (1, WORD_MAX), (4, 2), (4, WORD_MAX),
                               (5, NOISE_MAX + 1), (5, WORD_MAX)):
            args = [0, 0, 0, 0, 0, 0]
            args[index] = invalid
            self.assertEqual(interpret(program, args), {"status": "trapped"}, args)
            self.assertEqual(reference(args), {"status": "trapped"}, args)

    def test_strict_rounding_comparisons_detect_boundary_regression(self):
        program = core_program()
        mutated = deepcopy(program)
        for operation in mutated["functions"][0]["blocks"][0]["ops"]:
            if operation["op"] == "compare.gt":
                operation["op"] = "compare.ge"
        for args, expected in (([0, 0, 0, 0, 0, 0], 0), ([0, 4, 0, 0, 0, 0], 1)):
            outcome = {"status": "returned", "values": [expected]}
            self.assertEqual(interpret(program, args), outcome)
            self.assertNotEqual(interpret(mutated, args), outcome)


if __name__ == "__main__":
    unittest.main()
