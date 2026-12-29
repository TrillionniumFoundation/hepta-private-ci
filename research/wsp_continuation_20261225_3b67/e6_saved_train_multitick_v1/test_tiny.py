"""Fixed artificial graphs and hand-derived answers. No saved TRAIN is opened."""
from collections import Counter
from copy import deepcopy
from fractions import Fraction as F
import gzip
import json
import unittest
import antichain_exact as ae
import composite as co
import saved

API = Counter()
WORK = Counter()


def run_gate(function, *args, refuse=False):
    API["attempts"] += 1
    try:
        result = function(*args)
    except ValueError:
        if not refuse:
            raise
        API["expected_refusals"] += 1
        return None
    if refuse:
        raise AssertionError("EXPECTED_CONTRACT_REFUSAL")
    API["returns"] += 1
    return result


def v(mean, calls, hinge=F()):
    return {"mean": F(mean), "calls": F(calls), "hinge": F(hinge)}


def graph(ticks, posteriors, actions, legal, keys, edges):
    masks = tuple(tuple(a in row for a in range(6)) for row in legal)
    menus = []
    for k in range(len(keys)):
        menus.append(tuple(tuple(edges[k, a]) if (k, a) in edges else None for a in range(6)))
    return {"n": len(ticks), "ticks": tuple(ticks), "posterior": tuple(map(F, posteriors)),
        "actions": bytes(actions), "masks": masks, "keys": tuple(keys), "aug_edges": tuple(menus)}


def overlap():
    # Root old mix(A,B); new always A. At A, STOP becomes SUBMIT_0.
    # Old M=-1/2; new M=+1/2. Old occupancy would predict only 3/4,
    # whereas the correct change is 1 (new occupancy of A is 1).
    g = graph([0, 1, 1], [0, F(1, 4), 0], [1, 0, 5], [(1, 2), (0, 4), (5,)],
        [(0, F()), (1, F()), (2, F())],
        {(0, 1): ((F(1, 2), 1), (F(1, 2), 2)), (0, 2): ((F(1), 1),)})
    values = (v(F(-1, 2), 2), v(0, 2), v(-1, 2))
    old = {(F(-1), 2): F(1, 2), (F(), 2): F(1, 2)}
    return g, values, old, (F(1), F(1, 2), F(1, 2)), {0: 2, 1: 4}, F(1)


def new_reach():
    # The saved baseline never visits B, including its explicit p=0 old edge.
    # The root target reaches B; its unchanged baseline SUBMIT_0 must be used.
    g = graph([0, 1, 1, 2], [0, 0, 0, 0], [1, 1, 4, 0],
        [(1, 2), (1,), (4,), (0,)], [(i, F()) for i in range(4)],
        {(0, 1): ((F(1), 1), (F(), 2)), (0, 2): ((F(1), 2),), (1, 1): ((F(1), 3),)})
    return g, (v(0, 3), v(0, 3), v(1, 2), v(0, 3)), {(F(), 3): F(1)}, (
        F(1), F(1), F(), F(1)), {0: 2}, F(1)


def mixed_fees():
    # Two exact incoming fees at one physical node. The old-fee target becomes
    # unreachable; the newly reached lower-fee node retains STOP.
    g = graph([0, 1], [0, 0], [1, 0], [(1, 2), (0, 4)],
        [(0, F()), (1, F(1, 4)), (1, F(1, 2))],
        {(0, 1): ((F(1), 2),), (0, 2): ((F(1), 1),)})
    return g, (v(F(-1, 2), 2, F(1, 4)), v(F(-1, 4), 2), v(F(-1, 2), 2, F(1, 4))), {
        (F(-1, 2), 2): F(1)}, (F(1), F(), F(1)), {0: 2, 2: 4}, F(1, 4)


def packed_lines(rows):
    return gzip.compress(b"".join((json.dumps(row, sort_keys=True) + "\n").encode() for row in rows), mtime=0)


def tie_source():
    # At tick1, both terminal directions improve a certain future -1 by 1,
    # and save one call. Their exact lower gain is 101/100; choose action4.
    g = graph([0, 1, 2], [0, F(1, 2), 0], [1, 1, 5], [(1,), (1, 4, 5), (5,)],
        [(i, F()) for i in range(3)], {(0, 1): ((F(1), 1),), (1, 1): ((F(1), 2),)})
    values = (v(-1, 3), v(-1, 3), v(-1, 3))
    mu = (F(1), F(1), F(1))
    old = {(F(-1), 3): F(1)}
    term = {(F(-1), 2): F(1, 2), (F(1), 2): F(1, 2)}
    indices = [{1: ae.SuffixIndex(old)}, {1: ae.SuffixIndex(old),
        4: ae.SuffixIndex(term), 5: ae.SuffixIndex(term)}, {5: ae.SuffixIndex(old)}]
    rows = [{"world": "tiny", "fixed_eta": "1"}]
    for k, menu in enumerate(((1,), (1, 4, 5), (5,))):
        alternatives = []
        for action in menu:
            is_change = k == 1 and action in (4, 5)
            alternatives.append({"action": action, "mean": "1" if is_change else "0",
                "calls": "-1" if is_change else "0", "hinge": "0",
                "J_lower": "101/100" if is_change else "0", "locally_safe": is_change})
        rows.append({"augmented_id": k, "physical_id": k, "fee": "0", "tick": k, "reach": "1",
            "parent_action": g["actions"][k], "selected_action": 4 if k == 1 else g["actions"][k],
            "alternatives": alternatives})
    plans = [{"world": "tiny", "tick": t, "changed_nodes": int(t == 1),
        "joint_replacement_exact": True, "vector_replacement_exact": True,
        "parameter_implementation_verified": False, "decision": None} for t in range(7)]
    return g, values, mu, indices, rows, plans


class Tiny(unittest.TestCase):
    def test_overlapping_ticks(self):
        fixture = overlap(); before = deepcopy(fixture)
        out = run_gate(co.certify_world, *fixture, WORK)
        self.assertEqual(fixture, before)
        self.assertEqual(out["composite_pmf"], {(F(-1), 2): F(1, 4), (F(1), 2): F(3, 4)})
        self.assertEqual(out["report"]["mean_calls_hinge_change"], v(1, 0))
        self.assertEqual(out["report"]["J_lower_at_pooled_eta"], 1)
        self.assertNotEqual(F(1), F(3, 4))  # Hand-derived invalid old-occupancy prediction.

    def test_new_reach_fallback_and_zero_probability(self):
        out = run_gate(co.certify_world, *new_reach(), WORK)
        self.assertEqual(out["composite_pmf"], {(F(1), 2): F(1)})
        self.assertEqual(out["report"]["mean_calls_hinge_change"], v(1, -1))
        row = next(x for x in out["occupancy_rows"] if x["augmented_id"] == 2)
        self.assertTrue(row["newly_reached_fallback"])
        self.assertEqual(row["composite_action"], 4)
        self.assertFalse(row["selected_in_frozen_table"])

    def test_mixed_fees_and_disappearing_selected(self):
        out = run_gate(co.certify_world, *mixed_fees(), WORK)
        self.assertEqual(out["composite_pmf"], {(F(-1, 4), 2): F(1)})
        self.assertEqual(out["report"]["mean_calls_hinge_change"], v(F(1, 4), 0, F(-1, 4)))
        self.assertEqual(out["report"]["baseline_eta_slack"], F(19, 4))
        self.assertEqual(out["report"]["J_lower_at_pooled_eta"], F(3, 2))
        self.assertEqual(out["report"]["composite_metrics"]["J"] - out["report"]["baseline_metrics"]["J"], F(5, 16))
        self.assertEqual(out["policy_bytes"], bytes([2, 0, 4]))
        row = next(x for x in out["occupancy_rows"] if x["augmented_id"] == 2)
        self.assertEqual(row["composite_occupancy"], 0)

    def test_no_changes(self):
        args = list(overlap()); args[4] = {}
        out = run_gate(co.certify_world, *args, WORK)
        self.assertEqual(out["old_pmf"], out["composite_pmf"])
        self.assertEqual(out["report"]["J_lower_at_pooled_eta"], 0)

    def test_state_and_baseline_contract_refusals(self):
        cases = []
        x = list(deepcopy(overlap())); x[0]["keys"] = ((0, F(1)),) + x[0]["keys"][1:]; cases.append(x)
        x = list(deepcopy(overlap())); e = list(x[0]["aug_edges"]); e[0] = (None, ((F(1, 2), 1),), e[0][2], None, None, None); x[0]["aug_edges"] = tuple(e); cases.append(x)
        x = list(deepcopy(overlap())); e = list(x[0]["aug_edges"]); e[0] = (None, ((F(1), 99),), e[0][2], None, None, None); x[0]["aug_edges"] = tuple(e); cases.append(x)
        x = list(deepcopy(overlap())); x[0]["actions"] = b""; cases.append(x)
        x = list(deepcopy(overlap())); x[1][0]["mean"] = F(); cases.append(x)
        x = list(deepcopy(overlap())); x[5] = F(4); cases.append(x)
        self.assertEqual(len(cases), 6)
        for args in cases:
            run_gate(co.certify_world, *args, WORK, refuse=True)

    def test_unsafe_and_zero_old_target_refusals(self):
        x = list(deepcopy(overlap()))
        e = list(x[0]["aug_edges"]); e[0] = (None, ((F(1), 1),), ((F(1, 2), 1), (F(1, 2), 2)), None, None, None)
        x[0]["aug_edges"] = tuple(e); x[1][0]["mean"] = F(); x[2] = {(F(), 2): F(1)}
        x[3] = (F(1), F(1), F()); x[4] = {0: 2}
        run_gate(co.certify_world, *x, WORK, refuse=True)
        x = list(new_reach()); x[4] = {0: 2, 2: 4}
        run_gate(co.certify_world, *x, WORK, refuse=True)
        x = list(overlap()); x[4] = {0: 1}
        run_gate(co.certify_world, *x, WORK, refuse=True)

    def test_saved_pmf_and_occupancy_refusals(self):
        x = list(overlap()); x[2] = {(F(), 2): F(1)}
        run_gate(co.certify_world, *x, WORK, refuse=True)
        x = list(overlap()); x[3] = (F(1), F(1, 3), F(1, 2))
        run_gate(co.certify_world, *x, WORK, refuse=True)

    def test_frozen_tie_table_valid(self):
        g, values, mu, indices, rows, plans = tie_source()
        out = run_gate(saved.selections, g, packed_lines(rows), packed_lines(plans), "tiny", mu, values, indices, F(1), WORK)
        self.assertEqual(out, {1: 4})

    def test_frozen_table_and_tie_refusals(self):
        for kind in range(6):
            g, values, mu, indices, rows, plans = tie_source()
            if kind == 0: rows[2]["selected_action"] = 5
            elif kind == 1: rows[0]["fixed_eta"] = "0"
            elif kind == 2: plans.pop()
            elif kind == 3: rows.pop()
            elif kind == 4: rows[2]["alternatives"][1]["mean"] = "2"
            else: rows[2]["alternatives"][2]["action"] = 4
            run_gate(saved.selections, g, packed_lines(rows), packed_lines(plans), "tiny", mu, values, indices, F(1), WORK, refuse=True)

    def test_pooled_tail_mixture(self):
        old = {(F(-1), 2): F(1, 20), (F(), 2): F(19, 20)}
        new = {(F(), 1): F(1)}
        report = run_gate(co.pooled_certificate, old, new, v(F(1, 20), -1), F(1), old, WORK)
        self.assertEqual(report["baseline"]["risk"], 1)
        self.assertNotEqual(report["baseline"]["risk"], F(1, 20))
        self.assertEqual(report["J_lower"], F(3, 50))
        self.assertEqual(report["actual_changes"]["J"], F(31, 100))

    def test_wrong_pooled_eta_refused(self):
        old = {(F(-1), 2): F(1, 20), (F(), 2): F(19, 20)}
        run_gate(co.pooled_certificate, old, {(F(), 1): F(1)}, v(F(1, 20), -1), F(), old, WORK, refuse=True)

    def test_source_gzip_and_fraction_refusals(self):
        for text in (True, "01", "2/2", "1/0"):
            run_gate(saved.fraction, text, refuse=True)
        run_gate(saved.json_lines, packed_lines([{}, {}]), 1, WORK, "bad_extent", refuse=True)


EXPECTED = {"methods": 12, "attempts": 29, "returns": 6, "expected_refusals": 23,
            "world_certificate_attempts": 15, "world_certificates_completed": 4,
            "baseline_root_pmfs": 6, "composite_root_pmfs": 4}
