"""Ordinary failure/identity units; no checkpoint, model, bank run or forward."""
from time import monotonic_ns
import unittest

from h36_p256_fixed_family_v1.inherited_work import Work, BudgetStop, OptimizationDeadline
from real_is_output_bank_v1.contract import BankRequest, SealedBank, BANK_CAP, EDIT_CAP, RECEIPT_CAP
from real_is_output_bank_v1.common import Meter, canonical, parse_canonical, close_preserving
from real_is_output_bank_v1.owner_query import transact


class RealISBankUnits(unittest.TestCase):
    def meter(self, limit=1000000):
        trace = {}
        work = Work(limit, monotonic_ns() + 20000000000)
        return Meter(work, trace, ("SYNTHETIC_ORDINARY_ONLY",)), trace

    def test_exact_new_request_and_literal_path_boundary(self):
        request = BankRequest("real-is-bank-unit", "/frozen/repo", "/private/inputs", "1" * 64)
        self.assertIs(request.validate(), request)
        for wrong in (
                BankRequest("bad/id", "/repo", "/inputs", "1" * 64),
                BankRequest("bank", "relative", "/inputs", "1" * 64),
                BankRequest("bank", "/repo", "/inputs", "F" * 64)):
            with self.assertRaises(ValueError):
                wrong.validate()

    def test_entry_budget_failure_retains_attempt_and_primary(self):
        trace = {}
        work = Work(98303, monotonic_ns() + 20000000000)
        with self.assertRaises(BudgetStop):
            Meter(work, trace, ("SYNTHETIC_ENTRY_REFUSAL",))
        self.assertEqual((work.units, work.attempted_units, work.calls), (0, 98304, 1))
        self.assertIsInstance(trace["primary"], BudgetStop)
        self.assertFalse(trace["returned"])

    def test_local_return_survives_late_persistent_deadline(self):
        meter, trace = self.meter()
        original = b"local bytes before late checkpoint"
        def late():
            meter.work.expired = True
            return original
        with self.assertRaises(OptimizationDeadline):
            meter.step("actual_result", 1, late)
        self.assertIs(trace["operations"][-1]["value"], original)
        self.assertTrue(trace["operations"][-1]["returned"])
        self.assertFalse(trace["returned"])
        self.assertIsInstance(trace["primary"], OptimizationDeadline)

    def test_cleanup_secondary_preserves_original_primary(self):
        meter, trace = self.meter()
        original = RuntimeError("first failure")
        meter.fail(original)
        def broken_close():
            raise OSError("close failure")
        close_preserving(broken_close, original, meter)
        self.assertIs(trace["primary"], original)
        self.assertIsInstance(trace["secondary"][0][0], OSError)
        other, second = self.meter()
        with self.assertRaises(OSError):
            close_preserving(broken_close, None, other)
        self.assertIsInstance(second["primary"], OSError)

    def test_actual_owner_cannot_be_replaced_by_a_marker(self):
        meter, trace = self.meter()
        class ClaimedPrepared:
            prepared = True
        with self.assertRaisesRegex(ValueError, "ORIGINAL_JOINT_OWNER"):
            transact(ClaimedPrepared(), "unit-no-owner", meter, None, fresh=True)
        self.assertEqual(len(trace["operations"]), 1)
        self.assertEqual(trace["model_attempts"], 0)

    def test_canonical_bytes_and_capacity_do_not_confer_authority(self):
        value = dict(a=1, b=None)
        self.assertEqual(parse_canonical(canonical(value), 64), value)
        with self.assertRaises(ValueError):
            parse_canonical(b'{"b":null,"a":1}', 64)
        with self.assertRaises(ValueError):
            parse_canonical(b"null", 3)
        for values in ((b"x" * (BANK_CAP + 1), b"x", b"x"),
                       (b"x", b"x" * (EDIT_CAP + 1), b"x"),
                       (b"x", b"x", b"x" * (RECEIPT_CAP + 1))):
            with self.assertRaises(ValueError):
                SealedBank(*values)


if __name__ == "__main__":
    unittest.main()
