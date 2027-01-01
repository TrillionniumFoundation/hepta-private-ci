"""Semantic equivalence checks for the linear fixed-gain expression candidate."""

from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest

import build_hia_fixed_gain as original
import build_hia_fixed_gain_linear as linear
from test_hia_fixed_gain import interpret


class LinearFixedGainTests(unittest.TestCase):
    def test_every_frozen_case_matches_original_and_expected(self):
        candidate = linear.core_program()
        baseline = original.core_program()
        cases = json.loads((linear.SOURCE_INPUTS / "workload.json").read_bytes())["cases"]
        for row in cases:
            with self.subTest(arguments=row["arguments"]):
                actual = interpret(candidate, row["arguments"])
                self.assertEqual(actual, row["expected"])
                self.assertEqual(actual, interpret(baseline, row["arguments"]))

    def test_all_residues_and_extreme_quotients_match_independent_integer_formula(self):
        program = linear.core_program()
        limit = original.QUOTIENT_MAX
        for mode in (0, 1):
            for qx, qy in ((0, 0), (1, 2), (limit, limit), (limit, 0), (0, limit)):
                for rx in range(8):
                    for ry in range(8):
                        for noise in (0, original.NOISE_MAX):
                            x, y = 8 * qx + rx, 8 * qy + ry
                            numerator = (4 + mode) * x + (2 - mode) * y
                            expected = (numerator + 7) // 8 + noise
                            args = [x, y, qx, qy, mode, noise]
                            self.assertEqual(interpret(program, args),
                                             {"status": "returned", "values": [expected]}, args)

    def test_invalid_words_modes_and_quotient_aliases_preserve_traps(self):
        candidate, baseline = linear.core_program(), original.core_program()
        cases = []
        for mode in (0, 1):
            for x, y in ((0, 0), (7, 7), (8, 9), (original.STATE_MAX, original.STATE_MAX)):
                for index in (2, 3):
                    for value in (0, 1, original.QUOTIENT_MAX, original.QUOTIENT_MAX + 1,
                                  1 << 61, (1 << 61) + 1, original.WORD_MAX):
                        args = [x, y, x // 8, y // 8, mode, 0]
                        if value != args[index]:
                            args[index] = value
                            cases.append(args)
        for index, value in ((0, original.STATE_MAX + 1), (1, original.STATE_MAX + 1),
                             (0, original.WORD_MAX), (1, original.WORD_MAX),
                             (4, 2), (4, original.WORD_MAX),
                             (5, original.NOISE_MAX + 1), (5, original.WORD_MAX)):
            args = [0, 0, 0, 0, 0, 0]
            args[index] = value
            cases.append(args)
        for args in cases:
            self.assertEqual(interpret(candidate, args), {"status": "trapped"}, args)
            self.assertEqual(interpret(candidate, args), interpret(baseline, args), args)

    def test_missing_quotient_guard_exposes_wrap_alias(self):
        program = linear.core_program()
        for index, guard in ((2, "check_qx"), (3, "check_qy")):
            mutated = deepcopy(program)
            block = mutated["functions"][0]["blocks"][0]
            block["ops"] = [op for op in block["ops"] if op["out"][0]["name"] != guard]
            args = [0, 0, 0, 0, 0, 0]
            args[index] = 1 << 61
            self.assertEqual(interpret(program, args), {"status": "trapped"})
            self.assertEqual(interpret(mutated, args)["status"], "returned")

    def test_reversed_mode_select_is_detected_in_both_modes(self):
        program = linear.core_program()
        mutated = deepcopy(program)
        for op in mutated["functions"][0]["blocks"][0]["ops"]:
            if op["out"][0]["name"] == "base_extra":
                op["args"][1], op["args"][2] = op["args"][2], op["args"][1]
        for mode in (0, 1):
            args = [24, 8, 3, 1, mode, 0]
            self.assertEqual(interpret(program, args), original.reference(args))
            self.assertNotEqual(interpret(mutated, args), original.reference(args))

    def test_every_product_has_a_constant_factor(self):
        constants = set()
        for op in linear.core_program()["functions"][0]["blocks"][0]["ops"]:
            if op["op"] == "const":
                constants.add(op["out"][0]["name"])
            elif op["op"] == "int.mul.wrap":
                self.assertTrue(any(name in constants for name in op["args"]), op)

    def test_build_preserves_all_frozen_workload_and_policy_bytes(self):
        source, _ = linear.frozen_inputs(linear.SOURCE_INPUTS)
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "linear"
            manifest = linear.build(output)
            for name in linear.COPIED_INPUTS:
                self.assertEqual((output / name).read_bytes(), source[name])
            program = json.loads((output / "fixed_gain_linear.core.json").read_bytes())
            self.assertEqual(program, linear.core_program())
            self.assertEqual(manifest["case_counts"], {"returned": 399, "trapped": 113})
        self.assertEqual(linear.frozen_inputs(linear.SOURCE_INPUTS)[0], source)


if __name__ == "__main__":
    unittest.main()
