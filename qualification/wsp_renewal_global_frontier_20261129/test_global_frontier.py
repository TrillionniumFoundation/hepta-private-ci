"""Exact finite controls; no checkpoint, neural inference, optimizer or cloud."""
import copy
from fractions import Fraction
import itertools
import unittest
from global_frontier import Problem, Frontier, canonical
from optimal_support import policy_value


def graph(ticks, terminal, branches):
    masks = [[True, False, False, False, True, True] for _ in ticks]
    edges = [[[], [], []] for _ in ticks]
    for (node, action), outgoing in branches.items():
        masks[node][action] = True
        edges[node][action-1] = [list(e) for e in outgoing]
    return dict(schema="hepta-own-law-full-task-v1", public=dict(deadline=6),
        states=[dict(tick=t) for t in ticks], order=list(range(len(ticks))),
        initial=0, masks=masks, edges=edges,
        terminal=[[0., 0., 0., 0., -v, v] for v in terminal])


def make(graphs, qbias=(-1., 0., 0.), weights=None, hidden=None, scores=None):
    q = [[0.]*48+[bias] for bias in qbias]
    hidden = hidden or [[[0.]*48+[1.] for _ in g["states"]] for g in graphs]
    scores = scores or [[[0., -.25, .25] for _ in g["states"]] for g in graphs]
    return Problem(graphs, hidden, scores, q, weights or [1]*len(graphs), {})


def matches(prefix, policies):
    return all(policies[w][s] == a for w, s, a in prefix)


def choices(problem):
    return itertools.product(*(list(itertools.product(*p["allowed"])) for p in problem.profiles))


def value(problem, policies):
    return sum((w*policy_value(p, a, {})["value"] for p, w, a in
                zip(problem.profiles, problem.weights, policies)), Fraction(0))


class FrontierTests(unittest.TestCase):
    def test_all_action_supports_cover_each_policy_at_every_cap(self):
        g = graph([0, 1, 1], [.4, 1., -.5],
                  {(0, 1): [(1., 1, .1), (0., 2, 0.)], (0, 2): [(1., 2, 0.)]})
        for cap in (0, 1, 2, 4, 8, 100):
            problem = make([g, g])
            f = Frontier(problem, max_expansions=cap)
            f.advance(100)
            for policies in choices(problem):
                entries = [e for e in f.entries if matches(e["prefix"], policies)]
                self.assertEqual(len(entries), 1)
                self.assertGreaterEqual(entries[0]["upper"], value(problem, policies))
            if cap == 100:
                self.assertTrue(all(e["open"] is None for e in f.entries))
                self.assertEqual(len(f.entries), 9)
                self.assertFalse(f.snapshot()["global_optimum_attained"])

    def test_restricted_upper_equals_exhaustive_table_optimum_and_monotone(self):
        g = graph([0, 1, 1, 2], [.1, .3, -.2, 1.],
            {(0, 1): [(.5, 1, .1), (.5+2.**-48, 2, .2)],
             (1, 1): [(1., 3, .1)], (2, 1): [(1., 3, .2)]})
        problem = make([g])
        f = Frontier(problem)
        f.advance(100)
        for e in f.entries:
            actual = [value(problem, a) for a in choices(problem) if matches(e["prefix"], a)]
            self.assertTrue(actual)
            self.assertEqual(e["upper"], max(actual))
            self.assertLessEqual(e["upper"], f.initial_upper)
        self.assertGreater(problem.profiles[0]["checked"][6], 0)

    def test_exact_outer_cut_tightens_the_shared_ball_upper(self):
        problem = make([graph([0, 1], [.5, 1.], {(0, 1): [(1., 1, 0.)]})])
        f = Frontier(problem)
        f.expand(())
        prefix = ((0, 0, 1),)
        proof = f.exclude(prefix, [dict(world=0, node=0, rival=5, multiplier=1)])
        self.assertTrue(proof["excluded"])
        self.assertGreater(proof["lower"], proof["threshold"])
        self.assertEqual(f.initial_upper, 1)
        self.assertEqual(max(e["upper"] for e in f.entries), Fraction(1, 2))
        # Every bias in the original scalar slice of the Q147 sphere still stops.
        for numerator in range(-8, 9):
            self.assertLess(-1+Fraction(numerator, 16), Fraction(1, 4))
        restored = Frontier.replay(problem, f.snapshot(), f.limits)
        self.assertEqual(restored.snapshot(), f.snapshot())
        with self.assertRaises(ValueError):
            f.exclude(prefix, [dict(world=0, node=0, rival=5, multiplier=1)])

    def test_joint_witness_uses_shared_coordinates_across_worlds(self):
        g0 = graph([0, 1], [0., 1.], {(0, 1): [(1., 1, 0.)]})
        g1 = graph([0, 1], [1., 0.], {(0, 1): [(1., 1, 0.)]})
        h0, h1 = [0.]*48+[1.], [0.]*48+[1.]
        h0[0], h1[0] = 1/64, -1/64
        problem = make([g0, g1], qbias=(0., 0., 4.),
            hidden=[[h0, h0], [h1, h1]],
            scores=[[[0., -.75, .75]]*2, [[0., -.25, .25]]*2])
        f = Frontier(problem)
        f.expand(())
        f.expand(((0, 0, 1),))
        f.expand(((0, 0, 1), (0, 1, 5)))
        prefix = ((0, 0, 1), (0, 1, 5), (1, 0, 5))
        terms = [dict(world=0, node=0, rival=5, multiplier=8),
                 dict(world=1, node=0, rival=1, multiplier=8)]
        for term in terms:
            self.assertFalse(problem.outer_bound(prefix, [term])["excluded"])
        proof = f.exclude(prefix, terms)
        self.assertTrue(proof["excluded"])
        self.assertGreater(proof["lower"], 3)
        self.assertEqual(proof["threshold"], 2)

    def test_invalid_or_weak_witness_does_not_remove_a_prefix(self):
        problem = make([graph([0, 1], [.5, 1.], {(0, 1): [(1., 1, 0.)]})])
        f = Frontier(problem); f.expand(())
        before = canonical(f.snapshot())
        base = dict(world=0, node=0, rival=5, multiplier=1)
        bad = [[], [dict(base, multiplier=-1)], [dict(base, multiplier=0)],
               [dict(base, multiplier=float("nan"))], [dict(base, multiplier=100)],
               [dict(base, node=1)], [dict(base, world=True)], [base, base]]
        for terms in bad:
            with self.subTest(terms=terms), self.assertRaises(ValueError):
                f.exclude(((0, 0, 1),), terms)
            self.assertEqual(canonical(f.snapshot()), before)

    def test_replay_rejects_missing_frontier_false_proof_and_changed_binding(self):
        problem = make([graph([0, 1], [.5, 1.], {(0, 1): [(1., 1, 0.)]})])
        f = Frontier(problem); f.expand(())
        f.exclude(((0, 0, 1),), [dict(world=0, node=0, rival=5, multiplier=1)])
        original = f.snapshot()
        variants = []
        x = copy.deepcopy(original); x["entries"] = []; variants.append(x)
        x = copy.deepcopy(original); x["events"][1]["lower"]["numerator"] = "0"; variants.append(x)
        x = copy.deepcopy(original); x["problem_sha256"] = "0"*64; variants.append(x)
        x = copy.deepcopy(original); x["method_sha256"]["frontier"] = "0"*64; variants.append(x)
        x = copy.deepcopy(original); x["limits"]["max_expansions"] += 1; variants.append(x)
        for x in variants:
            with self.assertRaises(ValueError):
                Frontier.replay(problem, x, f.limits)

    def test_interruption_keeps_old_covering_prefix_and_charges_partial_work(self):
        problem = make([graph([0, 1], [.5, 1.], {(0, 1): [(1., 1, 0.)]})])
        f = Frontier(problem)
        before, work_before = canonical(f.snapshot()), sum(problem.work.values())
        calls = [0]
        def limited():
            calls[0] += 1
            if calls[0] == 5:
                raise TimeoutError("synthetic exact-DP interruption")
        problem.budget = limited
        self.assertEqual(f.advance(10), "INTERRUPTED_ALL_PENDING_PREFIXES_RETAINED")
        self.assertEqual(canonical(f.snapshot()), before)
        self.assertGreater(sum(problem.work.values()), work_before)
        problem.budget = lambda: None
        self.assertEqual(Frontier.replay(problem, f.snapshot(), f.limits).snapshot(), f.snapshot())

    def test_fixed_caps_and_zero_weight_world_keep_original_indices(self):
        g = graph([0, 1], [.5, 1.], {(0, 1): [(1., 1, 0.)]})
        p = make([g, g], weights=[0, 1])
        f = Frontier(p, max_frontier=1)
        self.assertEqual(f.entries[0]["open"], (1, 0))
        self.assertIn("CAP_REACHED", f.advance(5))
        self.assertEqual(f.expanded, 0)
        self.assertEqual(len(f.entries), 1)
        r = Frontier.replay(p, f.snapshot(), f.limits)
        self.assertIn("CAP_REACHED", r.advance(5))
        with self.assertRaises(ValueError):
            Frontier(p, max_expansions=True)
        self.assertFalse(f.snapshot()["source_authenticated"])
        self.assertFalse(f.snapshot()["numeric_premises_attested"])
        self.assertEqual(f.snapshot()["optimizer_calls"], 0)

    def test_computed_rational_growth_is_bounded_before_serialization(self):
        g = graph([0], [1.], {})
        weights = [Fraction(1, (1 << 5000)-1), Fraction(1, (1 << 4999)-1)]
        p = make([g, g], weights=weights)
        with self.assertRaisesRegex(ValueError, "bounded exact scalar"):
            Frontier(p)

    def test_complete_snapshot_cap_and_precommit_failure_retain_one_state(self):
        p = make([graph([0, 1], [.5, 1.], {(0, 1): [(1., 1, 0.)]})])
        f = Frontier(p)
        state, before = f._state, canonical(f.snapshot())
        check = f.checked_state
        def fail(*args):
            raise MemoryError("synthetic failure before reference replacement")
        f.checked_state = fail
        with self.assertRaises(MemoryError):
            f.expand(())
        self.assertIs(f._state, state)
        self.assertEqual(canonical(f.snapshot()), before)
        f.checked_state = check
        f.expand(())
        self.assertLessEqual(len(canonical(f.snapshot()).encode()), f.limits["max_record_bytes"])
        self.assertEqual(Frontier.replay(p, f.snapshot(), f.limits).snapshot(), f.snapshot())

    def test_byte_cap_is_cumulative_and_cannot_be_reset_by_replay(self):
        p = make([graph([0, 1], [.5, 1.], {(0, 1): [(1., 1, 0.)]})])
        base = Frontier(p)
        f = Frontier(p, max_record_bytes=65536+base.record_bytes+1)
        self.assertIn("CAP_REACHED", f.advance(1))
        self.assertEqual(f.expanded, 0)
        r = Frontier.replay(p, f.snapshot(), f.limits)
        self.assertEqual(r.limits, f.limits)
        self.assertIn("CAP_REACHED", r.advance(1))


if __name__ == "__main__":
    unittest.main()
