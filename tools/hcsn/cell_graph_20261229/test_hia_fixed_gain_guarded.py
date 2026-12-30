"""Guard dominance, actual wrapping semantics and fixed-workload equivalence."""

from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest

import build_hia_fixed_gain as original
import build_hia_fixed_gain_linear as linear
import build_hia_fixed_gain_guarded as guarded
from test_hia_fixed_gain import interpret as checked_interpret


def interpret(program, arguments, trace=None):
    """Execute this scalar Core subset, recording exact pre-wrap arithmetic.

    This local interpreter is not an HIA validator or a native ISA proof.
    Wrapping and checked operations deliberately have different trap behavior.
    """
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
            exact = operation["attrs"]["value"]
        elif opcode in ("int.add.checked", "int.add.wrap"):
            exact = args[0] + args[1]
            trapped = opcode == "int.add.checked" and exact > original.WORD_MAX
        elif opcode in ("int.sub.checked", "int.sub.wrap"):
            exact = args[0] - args[1]
            trapped = opcode == "int.sub.checked" and exact < 0
        elif opcode == "int.mul.wrap":
            exact = args[0] * args[1]
        elif opcode == "compare.gt":
            exact = args[0] > args[1]
        elif opcode == "compare.ge":
            exact = args[0] >= args[1]
        elif opcode == "select":
            exact = args[1] if args[0] else args[2]
        else:
            raise ValueError("unsupported test instruction: " + opcode)
        output = operation["out"][0]["name"]
        if trace is not None:
            trace.append({"out": output, "opcode": opcode, "exact": exact, "trapped": trapped})
        if trapped:
            return {"status": "trapped"}
        values[output] = exact & original.WORD_MAX if opcode.startswith("int.") else exact
    return {"status": "returned",
            "values": [values[name] for name in function["blocks"][0]["term"]["values"]]}


def invalid_cases():
    cases = set()
    for mode in (0, 1):
        for x, y in ((0, 0), (7, 7), (8, 9), (15, 16),
                     (original.STATE_MAX, original.STATE_MAX)):
            for index in (2, 3):
                for value in (0, 1, original.QUOTIENT_MAX - 1, original.QUOTIENT_MAX,
                              original.QUOTIENT_MAX + 1, 1 << 61, (1 << 61) + 1,
                              original.WORD_MAX):
                    args = [x, y, x // 8, y // 8, mode, 0]
                    if value != args[index]:
                        args[index] = value
                        cases.add(tuple(args))
    for index, limit in enumerate((original.STATE_MAX, original.STATE_MAX,
                                   original.QUOTIENT_MAX, original.QUOTIENT_MAX,
                                   1, original.NOISE_MAX)):
        for value in (limit + 1, original.WORD_MAX):
            args = [0, 0, 0, 0, 0, 0]
            args[index] = value
            cases.add(tuple(args))
    return sorted(cases)


class GuardedFixedGainTests(unittest.TestCase):
    def test_frozen_workload_matches_both_predecessors_and_expected(self):
        candidate, baseline = guarded.core_program(), original.core_program()
        previous = linear.core_program()
        cases = json.loads((guarded.SOURCE_INPUTS / "workload.json").read_bytes())["cases"]
        for row in cases:
            with self.subTest(arguments=row["arguments"]):
                actual = interpret(candidate, row["arguments"])
                self.assertEqual(actual, row["expected"])
                self.assertEqual(actual, checked_interpret(baseline, row["arguments"]))
                self.assertEqual(actual, checked_interpret(previous, row["arguments"]))

    def test_residue_extremes_match_integer_formula_and_attain_addition_bounds(self):
        program = guarded.core_program()
        limit = original.QUOTIENT_MAX
        maxima = dict.fromkeys(guarded.ADDITION_BOUNDS, 0)
        for mode in (0, 1):
            for qx, qy in ((0, 0), (1, 2), (limit, limit), (limit, 0), (0, limit)):
                for rx in range(8):
                    for ry in range(8):
                        for noise in (0, original.NOISE_MAX):
                            x, y = 8 * qx + rx, 8 * qy + ry
                            args = [x, y, qx, qy, mode, noise]
                            expected = ((4 + mode) * x + (2 - mode) * y + 7) // 8 + noise
                            trace = []
                            self.assertEqual(interpret(program, args, trace),
                                             {"status": "returned", "values": [expected]}, args)
                            observed = {row["out"]: row["exact"] for row in trace
                                        if row["opcode"] == "int.add.wrap"}
                            self.assertEqual(set(observed), set(maxima))
                            for name, exact in observed.items():
                                self.assertLessEqual(exact, guarded.ADDITION_BOUNDS[name], (args, name))
                                maxima[name] = max(maxima[name], exact)
        self.assertEqual(maxima, guarded.ADDITION_BOUNDS)

    def test_invalid_inputs_trap_before_any_replaced_addition(self):
        program, baseline = guarded.core_program(), linear.core_program()
        for args in invalid_cases():
            trace = []
            self.assertEqual(interpret(program, args, trace), {"status": "trapped"}, args)
            self.assertEqual(checked_interpret(baseline, args), {"status": "trapped"}, args)
            self.assertFalse(any(row["opcode"] == "int.add.wrap" for row in trace), args)

    def test_relaxed_noise_guard_exposes_unsafe_wrap_answer(self):
        args = [8, 0, 1, 0, 0, original.WORD_MAX]
        program = guarded.core_program()
        self.assertEqual(interpret(program, args), {"status": "trapped"})
        for candidate, expected in ((deepcopy(program), {"status": "returned", "values": [3]}),
                                     (linear.core_program(), {"status": "trapped"})):
            for op in candidate["functions"][0]["blocks"][0]["ops"]:
                if op["out"][0]["name"] == "check_noise":
                    op["op"] = "int.sub.wrap"
            self.assertEqual(interpret(candidate, args), expected)

    def test_relaxed_quotient_guards_expose_aliases_in_both_modes(self):
        program = guarded.core_program()
        for index, guard in ((2, "check_qx"), (3, "check_qy")):
            mutant = deepcopy(program)
            for op in mutant["functions"][0]["blocks"][0]["ops"]:
                if op["out"][0]["name"] == guard:
                    op["op"] = "int.sub.wrap"
            for mode in (0, 1):
                args = [0, 0, 0, 0, mode, 0]
                args[index] = 1 << 61
                self.assertEqual(interpret(program, args), {"status": "trapped"})
                self.assertEqual(interpret(mutant, args)["status"], "returned")

    def test_nonstrict_carry_mutants_fail_zero_and_exact_multiple_boundaries(self):
        program = guarded.core_program()
        for output, cases in (("above_0", ([0, 0, 0, 0, 0, 0], [0, 0, 0, 0, 1, 0])),
                              ("above_1", ([0, 4, 0, 0, 0, 0], [1, 3, 0, 0, 1, 0]))):
            mutant = deepcopy(program)
            for op in mutant["functions"][0]["blocks"][0]["ops"]:
                if op["out"][0]["name"] == output:
                    op["op"] = "compare.ge"
            for args in cases:
                expected = original.reference(args)
                self.assertEqual(interpret(program, args), expected)
                self.assertNotEqual(interpret(mutant, args), expected)

    def test_build_preserves_every_frozen_input_byte(self):
        source, source_manifest = guarded.frozen_inputs(guarded.SOURCE_INPUTS)
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "guarded"
            manifest = guarded.build(output)
            for name in guarded.COPIED_INPUTS:
                self.assertEqual((output / name).read_bytes(), source[name])
            program = json.loads((output / "fixed_gain_guarded.core.json").read_bytes())
            self.assertEqual(program, guarded.core_program())
            self.assertEqual(manifest["case_counts"], source_manifest["case_counts"])
        self.assertEqual(guarded.frozen_inputs(guarded.SOURCE_INPUTS), (source, source_manifest))


if __name__ == "__main__":
    unittest.main()
