"""Independent tiny-DAG expectations; never reads the saved study or a model."""
from collections import Counter
from fractions import Fraction as F
import copy
import io
import struct
import unittest
import zipfile
import source_graph as sg
import antichain_exact as ae


def raw_world(ticks, rows, posterior):
    masks = [[True, False, False, False, True, True] for _ in ticks]
    edges = [[[], [], []] for _ in ticks]
    for (i, a), row in rows.items():
        masks[i][a] = True
        edges[i][a - 1] = [list(item) for item in row]
    return {"public": {}, "states": [{"tick": t} for t in ticks], "masks": masks,
            "raw_learned_law": {"posterior": posterior, "edges": edges,
                 "terminal_rewards": [[0] * 6 for _ in ticks], "probability_sum_error_max": 0}}


def graph(world, actions, fees, counts):
    return sg.augment(sg.parse_world(world, bytes(actions), counts), fees, counts)


def npy(actions, description=None):
    header = description or {"descr": "|u1", "fortran_order": False, "shape": (len(actions),)}
    text = repr(header).encode("ascii")
    encoded = text + b" " * (-(10 + len(text) + 1) % 16) + b"\n"
    return b"\x93NUMPY\x01\x00" + struct.pack("<H", len(encoded)) + encoded + bytes(actions)


class TinyFixtures(unittest.TestCase):
    def setUp(self):
        self.c = Counter()

    def test_01_exact_row_normalization_and_joint_calls(self):
        w = raw_world([0, 1, 1], {(0, 1): [(0.5, 1, 0.25), (0.25, 2, 0.5)]},
                      [0.5, 0.75, 0.25])
        g = graph(w, [1, 5, 0], [[0, "0"], [1, "1/4"], [2, "1/2"]], self.c)
        self.assertEqual(g["edges"][0][1], ((F(2, 3), 1, F(1, 4)), (F(1, 3), 2, F(1, 2))))
        actual, mu = ae.forward(g, {}, self.c, "fixture")
        expected = {(F(3, 4), 2): F(1, 2), (F(-5, 4), 2): F(1, 6),
                    (F(-1, 2), 2): F(1, 3)}
        self.assertEqual(actual, expected)
        self.assertEqual(mu, (F(1), F(2, 3), F(1, 3)))
        suffix = ae.relative_suffixes(g, self.c)
        self.assertEqual(suffix[0][1], expected)

    def test_02_fee_aliases_are_distinct_with_one_relative_kernel(self):
        w = raw_world([0, 1, 1, 2], {(0, 1): [(0.5, 1, 0.25), (0.5, 2, 0.5)],
                      (1, 1): [(1, 3, 0.25)], (2, 1): [(1, 3, 0.25)]}, [0.5, 0.5, 0.5, 1])
        fees = [[0, "0"], [1, "1/4"], [2, "1/2"], [3, "1/2"], [3, "3/4"]]
        g = graph(w, [1, 1, 1, 5], fees, self.c)
        actual, mu = ae.forward(g, {}, self.c, "fixture")
        self.assertEqual(actual, {(F(1, 2), 3): F(1, 2), (F(1, 4), 3): F(1, 2)})
        self.assertEqual(mu, (F(1), F(1, 2), F(1, 2), F(1, 2), F(1, 2)))
        suffix = ae.relative_suffixes(g, self.c)
        self.assertEqual(suffix[3][5], {(F(1), 3): F(1)})
        for fee in (F(1, 2), F(3, 4)):
            self.assertEqual(ae.SuffixIndex(suffix[3][5]).at(fee, F()),
                             {"mean": 1 - fee, "calls": F(3), "hinge": F()})

    def test_03_zero_probability_is_kept_in_formal_closure(self):
        w = raw_world([0, 1, 1], {(0, 1): [(1, 1, 0), (0, 2, 0.25)]}, [0.5] * 3)
        fees = [[0, "0"], [1, "0"], [2, "1/4"]]
        g = graph(w, [1, 0, 0], fees, self.c)
        actual, mu = ae.forward(g, {}, self.c, "fixture")
        self.assertEqual((actual, mu), ({(F(), 2): F(1)}, (F(1), F(1), F())))
        self.assertEqual(set(ae.relative_suffixes(g, self.c)[2]), {0, 4, 5})
        with self.assertRaisesRegex(sg.ContractError, "SAVED_FEE_EXTENT"):
            graph(w, [1, 0, 0], fees[:-1], self.c)

    def test_04_tail_atoms_and_exact_threshold_boundary(self):
        one = {(F(-1), 1): F(1, 20), (F(), 2): F(19, 20)}
        two = {(F(-1), 1): F(1, 40), (F(), 2): F(39, 40)}
        a, b = ae.tail_metrics(one, self.c), ae.tail_metrics(two, self.c)
        self.assertEqual((a["risk"], a["eta"], a["tail_mass_strict"], a["tail_mass_weak"]),
                         (F(1), F(1), F(), F(1, 20)))
        self.assertEqual((b["risk"], b["eta"]), (F(1, 2), F()))

    def stop_fixture(self):
        w = raw_world([0, 1], {(0, 1): [(1, 1, 0.25)]}, [0.5, 0.5])
        g = graph(w, [1, 0], [[0, "0"], [1, "1/4"]], self.c)
        old, mu = ae.forward(g, {}, self.c, "fixture")
        return g, old, mu, ae.relative_suffixes(g, self.c)

    def test_05_strict_local_safe_stop_and_exact_forward_replacement(self):
        g, old, mu, kernels = self.stop_fixture()
        chosen, records, index = ae.select_local(g, kernels, mu, F(1, 4), self.c)
        self.assertEqual(chosen, {0: 0})
        actual, report = ae.verify_layer(g, kernels, index, mu, old, chosen, 0, F(1, 4), self.c)
        self.assertEqual(actual, {(F(), 1): F(1)})
        self.assertEqual(report["vector_change"], {"mean": F(1, 4), "calls": F(-1), "hinge": F()})
        self.assertEqual(report["J_lower_at_pooled_eta"], F(13, 50))
        self.assertIsNone(report["decision"])
        self.assertFalse(report["parameter_implementation_verified"])
        self.assertFalse(next(x for x in records[0]["alternatives"] if x["action"] == 4)["locally_safe"])

    def test_06_equal_gain_uses_lowest_action(self):
        g, _old, mu, kernels = self.stop_fixture()
        chosen, records, _index = ae.select_local(g, kernels, mu, F(2), self.c)
        eligible = [(x["action"], x["J_lower"]) for x in records[0]["alternatives"] if x["locally_safe"]]
        self.assertEqual(eligible, [(0, F(13, 50)), (4, F(13, 50)), (5, F(13, 50))])
        self.assertEqual(chosen[0], 0)

    def test_07_two_node_antichain_replacement(self):
        w = raw_world([0, 1, 1, 2, 2], {(0, 1): [(0.5, 1, 0), (0.5, 2, 0)],
                     (1, 1): [(1, 3, 0.25)], (2, 1): [(1, 4, 0.5)]}, [0.5] * 5)
        g = graph(w, [1, 1, 1, 0, 0], [[0, "0"], [1, "0"], [2, "0"], [3, "1/4"], [4, "1/2"]], self.c)
        old, mu = ae.forward(g, {}, self.c, "fixture")
        kernels = ae.relative_suffixes(g, self.c)
        chosen, _rows, index = ae.select_local(g, kernels, mu, F(1, 2), self.c)
        actual, report = ae.verify_layer(g, kernels, index, mu, old, chosen, 1, F(1, 2), self.c)
        self.assertEqual(actual, {(F(), 2): F(1)})
        self.assertEqual((report["changed_nodes"], report["antichain_reach_sum"], report["residual_mass"]),
                         (2, F(1), F()))
        self.assertEqual(report["vector_change"], {"mean": F(3, 8), "calls": F(-1), "hinge": F()})

    def test_08_newly_reached_suffix_remains_original(self):
        w = raw_world([0, 1, 1, 2], {(0, 1): [(1, 1, 0)], (0, 2): [(1, 2, 0.25)],
                                   (1, 1): [(1, 3, 0.25)]}, [0.5, 0.5, 1, 0.5])
        g = graph(w, [1, 1, 5, 0], [[0, "0"], [1, "0"], [2, "1/4"], [3, "1/4"]], self.c)
        old, mu = ae.forward(g, {}, self.c, "fixture")
        kernels = ae.relative_suffixes(g, self.c)
        chosen, _rows, index = ae.select_local(g, kernels, mu, F(1, 4), self.c)
        self.assertEqual((chosen[0], mu[2]), (2, F()))
        actual, _report = ae.verify_layer(g, kernels, index, mu, old, chosen, 0, F(1, 4), self.c)
        self.assertEqual(actual, {(F(3, 4), 2): F(1)})
        with self.assertRaisesRegex(sg.ContractError, "OUTSIDE_ORIGINAL_POSITIVE_SUPPORT"):
            ae.verify_layer(g, kernels, index, mu, old, {**chosen, 2: 0}, 0, F(1, 4), self.c)

    def test_09_action_only_npy_contract(self):
        raw = npy([1, 0, 5])
        self.assertEqual(sg.actions_npy(raw, 3), bytes([1, 0, 5]))
        for bad in [raw[:-1], raw + b"x", npy([1, 0, 5], {"descr": "<i8", "fortran_order": False, "shape": (3,)}),
                    npy([1, 0, 5], {"descr": "|u1", "fortran_order": True, "shape": (3,)}),
                    npy([1, 0, 5], {"descr": "|u1", "fortran_order": False, "shape": (True,)}),
                    raw[:6] + b"\x02\x00" + raw[8:]]:
            with self.assertRaises(sg.ContractError):
                sg.actions_npy(bad, 3)
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            for name in sorted(sg.NPZ_NAMES):
                item = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
                archive.writestr(item, raw if name == "e6_actions.npy" else b"opaque-not-parsed")
        self.assertEqual(sg.read_actions(buffer.getvalue(), 3, self.c), bytes([1, 0, 5]))

    def test_10_source_types_and_complete_fee_rejection(self):
        original = raw_world([0, 1], {(0, 1): [(1, 1, 0.25)]}, [0.5, 0.5])
        cases = []
        w = copy.deepcopy(original); w["masks"][0][0] = 1; cases.append(w)
        w = copy.deepcopy(original); w["states"][1]["tick"] = 2; cases.append(w)
        w = copy.deepcopy(original); w["raw_learned_law"]["edges"][0][0][0][0] = -1; cases.append(w)
        w = copy.deepcopy(original); w["raw_learned_law"]["edges"][0][0][0][0] = 0; cases.append(w)
        w = copy.deepcopy(original); w["raw_learned_law"]["posterior"][0] = True; cases.append(w)
        for w in cases:
            with self.assertRaises(sg.ContractError):
                sg.parse_world(w, bytes([1, 0]), self.c)
        with self.assertRaisesRegex(sg.ContractError, "SAVED_FEE_CANONICAL"):
            graph(original, [1, 0], [[0, "0/1"], [1, "1/4"]], self.c)

    def test_11_pooled_eta_does_not_imply_individual_risk_decrease(self):
        g = graph(raw_world([0], {}, [0.75]), [0], [[0, "0"]], self.c)
        old, mu = ae.forward(g, {}, self.c, "fixture")
        kernels = ae.relative_suffixes(g, self.c)
        chosen, _rows, index = ae.select_local(g, kernels, mu, F(2), self.c)
        self.assertEqual(chosen, {0: 5})
        actual, report = ae.verify_layer(g, kernels, index, mu, old, chosen, 0, F(2), self.c)
        self.assertEqual((report["metrics"]["risk"], report["baseline_eta_slack"]), (F(1), F(2)))
        baseline = {(F(), 1): F(1, 2), (F(-2), 2): F(1, 2)}
        candidate = {(F(1), 1): F(3, 8), (F(-1), 1): F(1, 8), (F(-2), 2): F(1, 2)}
        change = {"mean": F(1, 4), "calls": F(), "hinge": F()}
        pooled = ae.pooled_report(baseline, [candidate] * 7, [change] * 7, self.c)
        self.assertEqual(pooled["baseline"]["eta"], F(2))
        self.assertEqual(pooled["plans"][0]["actual_changes"],
                         {"mean": F(1, 4), "risk": F(), "calls": F(), "J": F(1, 4)})
        self.assertIsNone(pooled["decision"])
        self.assertFalse(pooled["production_eligible"])


if __name__ == "__main__":
    raise SystemExit("Prepare-only fixture module; use the separately approved qualifier.")
