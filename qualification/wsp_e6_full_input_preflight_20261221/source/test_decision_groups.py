import itertools
import struct
import unittest
from decision_groups import decision_key, group_closure


def row(state, unsafe=False, old=1, current=2, allowed=None):
    return dict(case_id="functional", state=state, unsafe=unsafe, old_action=old,
                e6_action=current, target=old if unsafe else current,
                required_allowed=list(range(6)) if allowed is None else allowed)


class ExactGrouping(unittest.TestCase):
    def setUp(self):
        self.h = struct.pack("<48d", *([0.] * 48))
        self.terminal = struct.pack("<2d", -.25, .25)
        self.mask = [True] * 6

    def test_mask_is_part_of_actual_decision_input(self):
        other = self.mask.copy(); other[0] = False
        self.assertNotEqual(decision_key(self.h, self.mask, self.terminal),
                            decision_key(self.h, other, self.terminal))

    def test_both_fixed_terminal_words_are_part_of_key(self):
        for terminal in ((-.5, .25), (-.25, .5)):
            self.assertNotEqual(decision_key(self.h, self.mask, self.terminal),
                                decision_key(self.h, self.mask, struct.pack("<2d", *terminal)))

    def test_raw_signed_zero_is_not_canonicalized(self):
        other = struct.pack("<48d", -0., *([0.] * 47))
        self.assertNotEqual(decision_key(self.h, self.mask, self.terminal),
                            decision_key(other, self.mask, self.terminal))

    def test_invalid_finite_domain_is_rejected(self):
        for value in (float("nan"), float("inf"), 1.00001):
            with self.assertRaises(ValueError):
                decision_key(struct.pack("<48d", value, *([0.] * 47)), self.mask, self.terminal)

    def test_alias_conflict_requires_group_closure(self):
        x = group_closure([row(0, True), row(1)], [b"same", b"same"])
        self.assertEqual((x["groups"], len(x["same_input_target_conflicts"]),
                          x["closure_action_reversions"], x["extra_action_reversions"]), (1, 1, 2, 1))
        self.assertTrue(x["closure_is_valid"])
        self.assertFalse(x["parameter_feasibility_proved"])

    def test_closure_cannot_erase_original_strict_action(self):
        x = group_closure([row(0, True), row(1, allowed=[2])], [b"same", b"same"])
        self.assertFalse(x["closure_is_valid"])
        self.assertEqual(len(x["original_contract_conflicts"]), 1)

    def test_same_input_baseline_inconsistency_blocks_proof(self):
        x = group_closure([row(0, True), row(1, old=3)], [b"same", b"same"])
        self.assertFalse(x["closure_is_valid"])
        self.assertEqual(len(x["baseline_same_input_action_conflicts"]), 1)

    def test_minimum_binary_group_reversions_exhaustively(self):
        records = [row(0, True), row(1), row(2), row(3, True), row(4)]
        keys = [b"a", b"a", b"b", b"c", b"c"]
        feasible = []
        for bits in itertools.product((False, True), repeat=3):
            decisions = dict(zip((b"a", b"b", b"c"), bits))
            if all(not r["unsafe"] or decisions[k] for r, k in zip(records, keys)):
                feasible.append(sum(decisions[k] for k in keys))
        x = group_closure(records, keys)
        self.assertEqual(x["closure_action_reversions"], min(feasible))


if __name__ == "__main__":
    unittest.main()
