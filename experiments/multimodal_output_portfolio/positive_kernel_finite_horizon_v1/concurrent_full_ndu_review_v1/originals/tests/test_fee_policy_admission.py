"""Regression for context fee admission before any native or terminal work.

Only the actual forward function's admission prefix is executed. The native
boundary raises a sentinel; existing per-row validation is a test double.
No vector dependencies, native process, model or terminal function is run.
"""
import ast
from fractions import Fraction
from pathlib import Path
from types import SimpleNamespace
import unittest


SOURCE = Path(__file__).resolve().parents[1] / "source/mm4_live_reverse.py"


class NativeBoundaryReached(Exception):
    pass


class FeePolicyAdmissionTests(unittest.TestCase):
    def setUp(self):
        self.events = []

        def per_row(fee):
            self.events.append("fee")
            if fee.get("invalid"):
                raise ValueError("Invalid individual fee contract")
            return "validated-row"

        def native_boundary(*args, **kwargs):
            self.events.append("native")
            raise NativeBoundaryReached

        tree = ast.parse(SOURCE.read_text())
        forward = next(node for node in tree.body
                       if isinstance(node, ast.FunctionDef) and node.name == "forward")
        namespace = {"objective": SimpleNamespace(fee_identity=per_row),
                     "native": SimpleNamespace(admit=native_boundary), "q": object()}
        exec(compile(ast.Module(body=[forward], type_ignores=[]), str(SOURCE), "exec"), namespace)
        self.forward = namespace["forward"]

    def invoke(self, fees):
        def terminal(*args):
            self.events.append("terminal")
            raise AssertionError("No terminal invocation belongs to this admission test")

        self.forward(None, None, ({"identity": "row0"}, {"identity": "row1"}),
                     fees, None, terminal, terminal_definition_identity="a" * 64,
                     retain=lambda *args: None)

    def fees(self):
        rule = {"resource_policy_sha256": "1" * 64, "old_fee_record_sha256": "2" * 64}
        return (dict(rule, realized_fee=Fraction(1, 100)),
                dict(rule, realized_fee=Fraction(2, 100)))

    def test_distinct_resource_rules_reject_before_native(self):
        fees = self.fees()
        fees[1]["resource_policy_sha256"] = "3" * 64
        with self.assertRaisesRegex(ValueError, "One frozen price rule"):
            self.invoke(fees)
        self.assertEqual(self.events, ["fee", "fee"])

    def test_distinct_original_fee_records_reject_before_native(self):
        fees = self.fees()
        fees[1]["old_fee_record_sha256"] = "4" * 64
        with self.assertRaisesRegex(ValueError, "One frozen price rule"):
            self.invoke(fees)
        self.assertEqual(self.events, ["fee", "fee"])

    def test_same_rule_permits_different_realized_costs(self):
        with self.assertRaises(NativeBoundaryReached):
            self.invoke(self.fees())
        self.assertEqual(self.events, ["fee", "fee", "native"])

    def test_second_row_invalid_fee_rejects_before_native(self):
        fees = self.fees()
        fees[1]["invalid"] = True
        with self.assertRaisesRegex(ValueError, "Invalid individual fee contract"):
            self.invoke(fees)
        self.assertEqual(self.events, ["fee", "fee"])


if __name__ == "__main__":
    unittest.main()
