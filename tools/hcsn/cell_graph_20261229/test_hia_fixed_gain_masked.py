"""Actual u64 mask semantics, preserved guards and frozen-case equivalence."""

from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest

import build_hia_fixed_gain as original
import build_hia_fixed_gain_guarded as guarded
import build_hia_fixed_gain_masked as masked
from test_hia_fixed_gain import interpret as checked_interpret
from test_hia_fixed_gain_guarded import interpret as guarded_interpret, invalid_cases


def interpret(program, arguments, trace=None):
    """Interpret the scalar subset with actual 64-bit integer and bit semantics."""
    function = program["functions"][0]
    if len(arguments) != len(function["params"]):
        raise ValueError("incorrect argument count")
    if any(type(word) is not int or not 0 <= word <= original.WORD_MAX for word in arguments):
        return {"status": "trapped"}
    values = dict(zip((param["name"] for param in function["params"]), arguments))
    for operation in function["blocks"][0]["ops"]:
        args = [values[name] for name in operation["args"]]
        opcode = operation["op"]
        trapped = False
        if opcode == "const":
            result = operation["attrs"]["value"]
        elif opcode in ("int.add.checked", "int.add.wrap"):
            result = args[0] + args[1]
            trapped = opcode == "int.add.checked" and result > original.WORD_MAX
        elif opcode in ("int.sub.checked", "int.sub.wrap"):
            result = args[0] - args[1]
            trapped = opcode == "int.sub.checked" and result < 0
        elif opcode == "int.mul.wrap":
            result = args[0] * args[1]
        elif opcode == "bit.xor":
            result = args[0] ^ args[1]
        elif opcode == "bit.and":
            result = args[0] & args[1]
        elif opcode == "compare.gt":
            result = args[0] > args[1]
        elif opcode == "select":
            result = args[1] if args[0] else args[2]
        else:
            raise ValueError("unsupported test instruction: " + opcode)
        if trapped:
            return {"status": "trapped"}
        if opcode.startswith(("int.", "bit.")):
            result &= original.WORD_MAX
        output = operation["out"][0]["name"]
        values[output] = result
        if trace is not None:
            trace[output] = result
    return {"status": "returned",
            "values": [values[name] for name in function["blocks"][0]["term"]["values"]]}


class MaskedFixedGainTests(unittest.TestCase):
    def test_frozen_workload_matches_original_guarded_and_expected(self):
        candidate, baseline = masked.core_program(), original.core_program()
        previous = guarded.core_program()
        cases = json.loads((masked.SOURCE_INPUTS / "workload.json").read_bytes())["cases"]
        for row in cases:
            with self.subTest(arguments=row["arguments"]):
                actual = interpret(candidate, row["arguments"])
                self.assertEqual(actual, row["expected"])
                self.assertEqual(actual, checked_interpret(baseline, row["arguments"]))
                self.assertEqual(actual, guarded_interpret(previous, row["arguments"]))

    def test_all_residues_and_quotient_extremes_match_integer_formula(self):
        program = masked.core_program()
        limit = original.QUOTIENT_MAX
        for mode in (0, 1):
            for qx, qy in ((0, 0), (1, 2), (limit, limit), (limit, 0), (0, limit)):
                for rx in range(8):
                    for ry in range(8):
                        for noise in (0, original.NOISE_MAX):
                            x, y = 8 * qx + rx, 8 * qy + ry
                            args = [x, y, qx, qy, mode, noise]
                            expected = ((4 + mode) * x + (2 - mode) * y + 7) // 8 + noise
                            trace = {}
                            self.assertEqual(interpret(program, args, trace),
                                             {"status": "returned", "values": [expected]}, args)
                            self.assertEqual(trace["mode_mask"], original.WORD_MAX if mode else 0)
                            self.assertEqual(trace["base_extra"], qx if mode else qy)
                            self.assertEqual(trace["numerator_extra"], rx if mode else ry)

    def test_actual_mask_fragment_selects_all_word_bits(self):
        # An isolated instruction fragment checks word semantics; it does not
        # expand the production function's accepted quotient or state domain.
        fragment = deepcopy(masked.core_program())
        fragment["module"] = "test_mask_word_fragment"
        block = fragment["functions"][0]["blocks"][0]
        outputs = {"zero", "mode_mask", "base_extra_xor", "base_extra_masked", "base_extra"}
        block["ops"] = [op for op in block["ops"] if op["out"][0]["name"] in outputs]
        block["term"]["values"] = ["base_extra"]
        pairs = [(1 << bit, original.WORD_MAX ^ (1 << bit)) for bit in range(64)]
        pairs += [(0, original.WORD_MAX), (original.WORD_MAX, 0),
                  (0xAAAAAAAAAAAAAAAA, 0x5555555555555555),
                  (0x5555555555555555, 0xAAAAAAAAAAAAAAAA)]
        for u, v in pairs:
            for mode in (0, 1):
                trace = {}
                actual = interpret(fragment, [0, 0, u, v, mode, 0], trace)
                self.assertEqual(actual, {"status": "returned", "values": [u if mode else v]})
                self.assertTrue(all(type(trace[name]) is int and 0 <= trace[name] <= original.WORD_MAX
                                    for name in outputs))

    def test_invalid_inputs_still_trap_before_coefficient_bit_operations(self):
        candidate, previous = masked.core_program(), guarded.core_program()
        for args in invalid_cases():
            trace = {}
            self.assertEqual(interpret(candidate, args, trace), {"status": "trapped"}, args)
            self.assertEqual(guarded_interpret(previous, args), {"status": "trapped"}, args)
            self.assertNotIn("base_extra_xor", trace)
            self.assertNotIn("numerator_extra_xor", trace)
            if args[4] > 1:
                self.assertNotIn("mode_mask", trace)

    def test_wrong_sign_mask_fails_quotient_and_residual_selection(self):
        candidate = masked.core_program()
        mutant = deepcopy(candidate)
        for op in mutant["functions"][0]["blocks"][0]["ops"]:
            if op["out"][0]["name"] == "mode_mask":
                op["args"] = ["mode", "zero"]
        for args in ([16, 0, 2, 0, 1, 0], [2, 0, 0, 0, 1, 0]):
            expected = original.reference(args)
            self.assertEqual(interpret(candidate, args), expected)
            self.assertNotEqual(interpret(mutant, args), expected)

    def test_missing_mode_guard_accepts_forbidden_modes(self):
        candidate = masked.core_program()
        mutant = deepcopy(candidate)
        block = mutant["functions"][0]["blocks"][0]
        block["ops"] = [op for op in block["ops"] if op["out"][0]["name"] != "check_mode"]
        for mode in (2, 3, 1 << 32, 1 << 63, original.WORD_MAX):
            args = [16, 0, 2, 0, mode, 0]
            self.assertEqual(interpret(candidate, args), {"status": "trapped"})
            self.assertEqual(interpret(mutant, args)["status"], "returned")

    def test_build_preserves_all_frozen_input_bytes(self):
        source, source_manifest = masked.frozen_inputs(masked.SOURCE_INPUTS)
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "masked"
            manifest = masked.build(output)
            for name in masked.COPIED_INPUTS:
                self.assertEqual((output / name).read_bytes(), source[name])
            program = json.loads((output / "fixed_gain_masked.core.json").read_bytes())
            self.assertEqual(program, masked.core_program())
            self.assertEqual(manifest["case_counts"], source_manifest["case_counts"])
        self.assertEqual(masked.frozen_inputs(masked.SOURCE_INPUTS), (source, source_manifest))


if __name__ == "__main__":
    unittest.main()
