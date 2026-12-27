"""Small complete enumerations, causal controls and withdrawal counterexamples."""
import importlib.util
from itertools import combinations, product
import json
from pathlib import Path
import unittest

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("local_review", HERE / "audit.py")
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)
proj = audit.proj


def depth(patterns):
    """Independent decision tree recurrence for binary questions on a single domain."""
    if len(patterns) < 2:
        return 0
    costs = []
    for j in range(len(next(iter(patterns)))):
        parts = [{r for r in patterns if r[j] == b} for b in (False, True)]
        if all(parts):
            costs.append(1+max(depth(part) for part in parts))
    return min(costs)


class Review(unittest.TestCase):
    def test_unknown_denied_and_inconsistent(self):
        o = [0, 0, 1]
        self.assertEqual(audit.infer(o, {}, {}, {})[1], {})
        self.assertEqual(audit.infer(o, {"s": 1}, {"s": False}, {})[1], {"s": None})
        with self.assertRaises(ValueError):
            audit.infer(o, {"s": 1}, {"s": None}, {})
        with self.assertRaises(ValueError):
            audit.infer(o, {}, {}, {"s": True})
        with self.assertRaises(ValueError):
            audit.infer(o, {"s": 1}, {"s": True}, {"s": False})

    def test_revoke_sibling_success(self):
        # S answers exactly, Q chooses a different action under S's domain.
        o = [0, 0, 1]
        a, b = {"s": 0, "q": 1}, {"s": True, "q": False}
        self.assertEqual(audit.infer(o, a, b, {})[1], {"s": True, "q": True})
        self.assertFalse(audit.prefix_questions(o, a, b, lambda *_: self.fail("no question")))
        del a["s"], b["s"]
        possible, support = audit.infer(o, a, b, {})
        self.assertEqual(possible, {0, 1})
        self.assertEqual(support["q"], None)
        # Same remaining observations in two worlds of opposite Q validity.
        self.assertTrue(all((label == a["q"]) == b["q"] for label in [0, 2]))

    def test_supplemental_provenance(self):
        o = [0, 0, 0, 1]
        a, b = {"s": 0, "q": 1}, {"s": False, "q": False}
        asked = audit.prefix_questions(o, a, b, lambda k, d: d == 0)
        self.assertEqual(asked, {"s": True})
        self.assertTrue(audit.infer(o, a, b, asked)[1]["q"])
        self.assertIsNone(audit.infer(o, {"q": 1}, {"q": False}, {})[1]["q"])

    def test_all_binary_worlds(self):
        o = [0, 0, 1, 1, 2, 3]
        for actions in product(range(6), repeat=3):
            a = dict(zip("sqm", actions))
            for truth in range(6):
                bits = {k: v == truth for k, v in a.items()}
                patterns = {tuple(o[v] == o[t] for v in actions) for t in range(6)
                            if all((t == v) == bits[k] for k, v in a.items())}
                _, atomic, grouped = audit.final_questions(o, a, bits)
                self.assertEqual(atomic, depth(patterns))
                self.assertEqual(grouped, (len(patterns)-1).bit_length())
                step = audit.prefix_questions(o, a, bits, lambda k, d: d == o[truth])
                self.assertEqual(tuple(audit.infer(o, a, bits, step)[1].values()),
                                 tuple(o[v] == o[truth] for v in actions))
                for n in range(4):
                    for keys in combinations("sqm", n):
                        aa, bb, qq = (audit.restrict(x, keys) for x in (a, bits, step))
                        _, retained = audit.infer(o, aa, bb, qq)
                        for k, value in retained.items():
                            if value is not None:
                                self.assertEqual(value, o[aa[k]] == o[truth])

    def test_delete_self_when_large_enough(self):
        rows = [(0, x) for x in range(-2, 3)]
        for v, x, y in product(rows, repeat=3):
            self.assertEqual(proj.winner(v, proj.center([v, x, y], 2)),
                             proj.winner(v, proj.center([x, y], 2)))
        # If the size drops to one, the raw fallback breaks the identity.
        self.assertNotEqual(proj.winner((0, 1), (2, [0, 3])),
                            proj.winner((0, 1), (1, [0, 2])))

    def test_frozen_round_and_unsupported_branch(self):
        x = [(0, 1), (0, 3), (0, 1), (0, 1)]
        y = [{1: (0, 1)}, {1: (0, 3)}, {1: (0, 1)}, {0: (0, 1)}]
        p = proj.prefix(x, y, [[0, 1], [2, 3]], [(0, 1), (2, 3)])
        self.assertEqual(p[2], (2, 0, None, True))
        self.assertEqual(p[3], (3, 0, 1, False))
        changed = proj.prefix(x[:2]+[(0, 55), (0, 65)], y,
                              [[0, 1], [2, 3]], [(0, 1), (2, 3)])
        self.assertEqual(p[:2], changed[:2])

    def test_aggregate(self):
        r = json.loads((HERE / "results.json").read_bytes())
        q, u = r["questions"], r["survivors"]
        self.assertEqual(sum(r["atomic_depth_histogram"].values()), 712)
        self.assertEqual(q["resolved_negative_route_events"] + q["positive_route_events_from_terminal"]
                         + q["unresolved_route_events"], 2136)
        self.assertEqual(q["full_reply_rows"]+q["no_success_but_true_step_rows"], 226)
        self.assertEqual(q["planned_q_s_m_questions"],
                         q["online_questions_s"]+q["online_questions_q"]+q["separable_questions_m"])
        self.assertTrue(all(x["terminal_routes"] == x["full_rows"] for x in u.values()))
        self.assertEqual(u["sm"]["terminal_stale_rows"], 8)
        self.assertEqual(u["sm"]["online_missing_routes"], 6)


if __name__ == "__main__":
    unittest.main()
