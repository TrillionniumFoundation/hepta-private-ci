"""Frozen synthetic qualification cases; no real TRAIN/TEST or model calls."""
from fractions import Fraction as F
import copy
import unittest
import conditional_plan as m

CALLS = []


def check(label, *args):
    try:
        value = m.conditional_plan_report(*args)
    except m.ContractError as error:
        CALLS.append({"label": label, "outcome": "contract_refusal", "message": str(error)})
        raise
    else:
        CALLS.append({"label": label, "outcome": "returned", "value": value})
        return value


def singleton(x=0, n=3):
    return ((F(x), n, F(1)),)


def node(identifier, reach, parent_pmf, candidate_pmf):
    return {"node_id": identifier, "reach": F(reach), "parent_action": 0,
            "suffixes": {0: parent_pmf, 1: candidate_pmf}}


def tail_mass_risk(raw):
    """Independent oracle: integrate worst loss mass, splitting boundary atoms."""
    remaining = F(1, 20)
    total = F()
    for loss, mass in sorted(((-F(x), F(p)) for x, n, p in raw), reverse=True):
        taken = min(remaining, mass)
        total += taken * loss
        remaining -= taken
        if remaining == 0:
            break
    if remaining:
        raise AssertionError("insufficient probability mass")
    return total / F(1, 20)


def direct_metrics(raw):
    mean = sum((F(x) * F(p) for x, n, p in raw), F())
    calls = sum((F(n) * F(p) for x, n, p in raw), F())
    risk = tail_mass_risk(raw)
    return {"mean": mean, "calls": calls, "risk": risk,
            "J": mean - risk / 4 - calls / 100}


class AntichainQualification(unittest.TestCase):
    def assert_authority_null(self, result):
        self.assertIsNone(result["decision"])
        self.assertIsNone(result["adoption"])
        for key in ("production_qualified", "model_quality_qualified",
                    "graph_and_antichain_verified", "parameter_implementation_verified",
                    "external_origin_verified"):
            self.assertIs(result[key], False)

    def test_01_two_disjoint_hand_plan(self):
        old = singleton()
        ns = (node("left", F(1, 4), old, singleton(1, 2)),
              node("right", F(1, 4), old, singleton(F(1, 2), 1)))
        result = check("two_disjoint", old, ns, {"left": 1, "right": 1}, 0)
        self.assertEqual(result["difference"],
                         {"mean": F(3, 8), "calls": -F(3, 4), "risk": F(), "J": F(153, 400)})
        self.assertEqual(result["residual_measure"], ((F(), 3, F(1, 2)),))
        self.assertTrue(result["all_record_gates_pass"])
        self.assertTrue(result["all_anchor_sufficient_gates_pass"])
        self.assert_authority_null(result)

    def test_02_arbitrary_threshold_slack(self):
        old = singleton(-2, 1)
        new = ((F(-3), 1, F(1, 10)), (F(-1), 1, F(9, 10)))
        result = check("slack_required", old, (node("s", 1, old, new),), {"s": 1}, 1)
        self.assertEqual(result["difference"],
                         {"mean": F(4, 5), "calls": F(), "risk": F(1), "J": F(11, 20)})
        self.assertEqual(result["anchor"], {
            "eta": F(1), "baseline_slack": F(19), "hinge_change": -F(4, 5),
            "risk_change_upper": F(3), "J_change_lower": F(1, 20)})
        self.assertFalse(result["record_gates"]["risk_nonincrease"])
        self.assertFalse(result["all_record_gates_pass"])
        self.assert_authority_null(result)

    def test_03_single_threshold_sufficient_not_necessary(self):
        old = singleton(-1, 1)
        new = ((F(-2), 1, F(1, 100)), (F(0), 1, F(99, 100)))
        result = check("threshold_switch", old, (node("s", 1, old, new),), {"s": 1}, 1)
        self.assertEqual(result["difference"],
                         {"mean": F(49, 50), "calls": F(), "risk": -F(3, 5), "J": F(113, 100)})
        self.assertEqual(result["anchor"]["baseline_slack"], 0)
        self.assertEqual(result["anchor"]["risk_change_upper"], F(1, 5))
        self.assertTrue(result["all_record_gates_pass"])
        self.assertFalse(result["all_anchor_sufficient_gates_pass"])
        self.assert_authority_null(result)

    def test_04_zero_occupancy_and_empty_plan(self):
        old = singleton()
        result = check("zero_occupancy", old,
                       (node("unreached", 0, singleton(-2, 7), singleton(1, 1)),),
                       {"unreached": 1}, 0)
        self.assertTrue(all(v == 0 for v in result["difference"].values()))
        self.assertFalse(result["all_record_gates_pass"])
        self.assert_authority_null(result)
        result = check("empty_plan", old, (), {}, 0)
        self.assertEqual(result["candidate_pmf"], old)
        self.assert_authority_null(result)

    def test_05_all_four_disjoint_plans_and_node_order(self):
        old = singleton()
        ns = (node("left", F(1, 4), old, singleton(1, 2)),
              node("right", F(1, 4), old, singleton(F(1, 2), 1)))
        # Direct root experiment: chance chooses rest,left,right; then one selected branch.
        for left in (0, 1):
            for right in (0, 1):
                chosen = {"left": left, "right": right}
                direct = {(F(), 3): F(1, 2)}
                for mass, outcome in ((F(1, 4), (F(1), 2) if left else (F(), 3)),
                                      (F(1, 4), (F(1, 2), 1) if right else (F(), 3))):
                    direct[outcome] = direct.get(outcome, F()) + mass
                pmf = tuple((x, n, p) for (x, n), p in sorted(direct.items()))
                a = check("plan_%d%d" % (left, right), old, ns, chosen, 0)
                b = check("reversed_%d%d" % (left, right), old, ns[::-1], chosen, 0)
                self.assertEqual(a["candidate_pmf"], pmf)
                self.assertEqual(a["candidate"], direct_metrics(pmf))
                self.assertEqual(a["candidate"], b["candidate"])
                self.assertEqual(a["complete_threshold_envelope"], b["complete_threshold_envelope"])
                self.assert_authority_null(a)
                self.assert_authority_null(b)

    def test_06_independent_atom_tail_oracle(self):
        distributions = (
            ((F(-2), 1, F(3, 100)), (F(0), 2, F(97, 100))),
            ((F(-2), 1, F(1, 20)), (F(0), 2, F(19, 20))),
            ((F(-3), 1, F(1, 100)), (F(-1), 2, F(4, 100)), (F(1), 3, F(95, 100))),
            ((F(1, 2), 1, F(1, 2)), (F(1), 2, F(1, 2))),
            ((F(-1), 1, F(1, 50)), (F(-1), 2, F(1, 50)), (F(0), 3, F(24, 25))),
            singleton(1, 7),
            singleton(-3, 1),
            ((F(-3), 1, F(1, 1000)), (F(-2), 2, F(29, 1000)),
             (F(0), 3, F(3, 100)), (F(1), 4, F(94, 100))),
        )
        self.assertEqual(tail_mass_risk(distributions[0]), F(6, 5))
        for index, old in enumerate(distributions):
            result = check("atom_tail_%d" % index, old, (), {}, 0)
            self.assertEqual(result["baseline"], direct_metrics(old))
            self.assertEqual(result["candidate"], direct_metrics(old))
            self.assert_authority_null(result)

    def test_07_impossible_residual_and_reach_refusals(self):
        old = singleton()
        cases = (
            ("reach_sum", (node("a", 1, old, old), node("b", 1, old, old)), {"a": 1, "b": 1}),
            ("negative_residual", (node("a", F(1, 2), singleton(1, 3), old),), {"a": 1}),
            ("negative_reach", (node("a", -1, old, old),), {"a": 1}),
            ("excess_reach", (node("a", 2, old, old),), {"a": 1}),
            ("duplicate_node", (node("a", 0, old, old), node("a", 0, old, old)), {"a": 1}),
        )
        for label, ns, selected in cases:
            with self.subTest(label=label), self.assertRaises(m.ContractError):
                check(label, old, ns, selected, 0)

    def test_08_noncanonical_or_inexact_pmf_refusals(self):
        cases = (
            ("list_pmf", [(0, 3, 1)]),
            ("empty_pmf", ()),
            ("duplicate_atom", ((0, 3, F(1, 2)), (0, 3, F(1, 2)))),
            ("unsorted_pmf", ((1, 3, F(1, 2)), (0, 3, F(1, 2)))),
            ("zero_mass", ((0, 3, 0), (1, 3, 1))),
            ("negative_mass", ((0, 3, -1), (1, 3, 2))),
            ("mass_not_one", ((0, 3, F(1, 2)),)),
            ("float_reward", ((0.0, 3, 1),)),
            ("float_mass", ((0, 3, 1.0),)),
            ("bool_reward", ((False, 3, 1),)),
            ("bool_calls", ((0, True, 1),)),
            ("bool_mass", ((0, 3, True),)),
            ("reward_low", ((-4, 3, 1),)),
            ("reward_high", ((2, 3, 1),)),
            ("calls_low", ((0, 0, 1),)),
            ("calls_high", ((0, 8, 1),)),
            ("bad_atom_shape", ((0, 3),)),
            ("rational_extent", ((F(1, 2**32769), 3, 1),)),
        )
        for label, old in cases:
            with self.subTest(label=label), self.assertRaises(m.ContractError):
                check(label, old, (), {}, 0)

    def test_09_action_and_node_contract_refusals(self):
        old = singleton()
        base = node("a", 1, old, old)
        cases = [
            ("nodes_list", [base], {"a": 1}, 0),
            ("selected_list", (base,), [1], 0),
            ("missing_selection", (base,), {}, 0),
            ("extra_selection", (base,), {"a": 1, "b": 0}, 0),
            ("bool_selected", (base,), {"a": True}, 0),
            ("absent_selected", (base,), {"a": 5}, 0),
            ("float_eta", (base,), {"a": 1}, 0.0),
            ("bool_eta", (base,), {"a": 1}, False),
            ("eta_low", (base,), {"a": 1}, -2),
            ("eta_high", (base,), {"a": 1}, 4),
        ]
        for label, field, value in (
            ("extra_node_field", "extra", 1),
            ("float_reach", "reach", 1.0),
            ("bool_reach", "reach", True),
            ("bool_parent", "parent_action", False),
            ("absent_parent", "parent_action", 5),
            ("nonascii_id", "node_id", "\u03b1"),
            ("empty_id", "node_id", ""),
            ("oversize_id", "node_id", "a" * 129),
            ("control_id", "node_id", "a\nb"),
            ("empty_menu", "suffixes", {}),
            ("bool_menu_action", "suffixes", {False: old, 1: old}),
            ("invalid_menu_action", "suffixes", {0: old, 6: old}),
        ):
            changed = copy.deepcopy(base)
            changed[field] = value
            cases.append((label, (changed,), {"a": 1}, 0))
        changed = copy.deepcopy(base)
        del changed["reach"]
        cases.append(("missing_node_field", (changed,), {"a": 1}, 0))
        for label, ns, selected, eta in cases:
            with self.subTest(label=label), self.assertRaises(m.ContractError):
                check(label, old, ns, selected, eta)

    def test_10_extent_refusals_and_input_preservation(self):
        old = singleton()
        ns = tuple(node("s%d" % i, 0, old, old) for i in range(33))
        with self.assertRaises(m.ContractError):
            check("node_extent", old, ns, {"s%d" % i: 0 for i in range(33)}, 0)
        large = tuple((F(i, 513), 3, F(1, 513)) for i in range(513))
        with self.assertRaises(m.ContractError):
            check("atom_extent", large, (), {}, 0)
        menu_pmf = tuple((F(i, 512), 3, F(1, 512)) for i in range(512))
        ns = tuple({"node_id": "s%d" % i, "reach": F(), "parent_action": 0,
                    "suffixes": {0: menu_pmf, 1: menu_pmf}} for i in range(4))
        with self.assertRaises(m.ContractError):
            check("aggregate_extent", old, ns, {"s%d" % i: 0 for i in range(4)}, 0)
        ns = (node("a", F(1, 2), old, singleton(1, 2)),)
        selected = {"a": 1}
        saved = copy.deepcopy((old, ns, selected))
        result = check("input_preservation", old, ns, selected, 0)
        self.assertEqual((old, ns, selected), saved)
        self.assert_authority_null(result)
