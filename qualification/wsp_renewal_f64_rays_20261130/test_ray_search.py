"""Manufactured full-objective controls against original readout/DP; no original inputs."""
import itertools
import math
import unittest
from fractions import Fraction
import numpy as np
import value_graph as vg
import exact_dag_certificate as exact
import ordered_dp as D
import ray_interval as R
from ray_search import Problem, Frontier


def graph(ticks, truth, branches):
    n = len(ticks)
    masks = [[True, False, False, False, True, True] for _ in ticks]
    edges = [[[], [], []] for _ in ticks]
    for (node, action), outgoing in branches.items():
        masks[node][action] = True; edges[node][action - 1] = outgoing
    terminal = np.zeros((n, 6)); terminal[:, 5] = truth; terminal[:, 4] = -terminal[:, 5]
    result = dict(schema='hepta-own-law-full-task-v1', public=dict(deadline=6),
        states=[dict(tick=t) for t in ticks], masks=masks, terminal=terminal.tolist(),
        edges=edges, order=sorted(range(n), key=lambda s: ticks[s]), initial=0,
        posterior=((terminal[:, 5] + 1) / 2).tolist())
    # Original ordered recurrence builds a valid qstar field for its diagnostic DP.
    qstar = terminal.copy(); optimum = np.zeros(n)
    for node in reversed(result['order']):
        for action in (1, 2, 3):
            if masks[node][action]:
                total = 0.0
                for p, after, fee in edges[node][action - 1]:
                    if p: total += p * (float(optimum[after]) - fee)
                qstar[node, action] = total
        optimum[node] = np.where(masks[node], qstar[node], -np.inf).max()
    result.update(qstar=qstar.tolist(), optimal_values=optimum.tolist())
    return result


def policy(graph, actions):
    scores = np.zeros((len(actions), 6))
    scores[np.arange(len(actions)), actions] = 2.0
    return vg.evaluate(graph, scores)


def tiny_problem(work=None):
    g = graph([0, 1], [.25, 1.], {(0, 1): [(1., 1, .1)]})
    h = np.zeros((2, 49)); h[:, 48] = 1
    parent = np.zeros((4, 49)); parent[:3, 48] = [-1., -4., -4.]; parent[3, 48] = .5
    endpoint = parent.copy(); endpoint[0, 48] = 1.
    score, _, _ = vg.strict_scores(parent, h); _, detail = vg.evaluate(g, score)
    return Problem(parent, [endpoint.copy() for _ in range(4)], [g], [h], [score],
                   [detail['values']], {} if work is None else work, lambda: None)


class Controls(unittest.TestCase):
    def test_original_49_tree_all_coordinates_and256_chunk_boundary(self):
        rng = np.random.Generator(np.random.PCG64(731))
        head = rng.integers(-64, 65, size=(4, 49)).astype('<f8') / 64
        h = rng.integers(-64, 65, size=(257, 49)).astype('<f8') / 64; h[:, 48] = 1
        h[:49] = np.eye(49); h[:49, 48] = 1
        head[0, 3] = -0.0; head[1, 4] = np.nextafter(0., 1.)
        actual, _, _ = vg.strict_scores(head, h)
        work = {}; low, high = R.score_box(h, head[:3], head[:3], actual[:, (0, 4, 5)].copy(), work, lambda: None)
        self.assertEqual(low.tobytes(), actual.tobytes()); self.assertEqual(high.tobytes(), actual.tobytes())
        self.assertEqual(work['score_products_completed'], 2 * 257 * 3 * 49)
        self.assertEqual(work['score_additions_completed'], 2 * 257 * 3 * 49)

    def test_multi_leaf_real_constant_has_two_actual_winner_flips(self):
        parent = np.zeros((4, 49)); parent[0, 0] = 1.; parent[0, 2] = -0.
        parent[1:3, 48] = -1.; parent[3, 48] = 700.
        endpoint = parent.copy(); endpoint[0, 0] = 1.25; endpoint[0, 8] = -.25; endpoint[0, 2] = 0.
        h = np.zeros((1, 49)); h[0, (0, 8, 48)] = 1
        masks = np.array([[True, True, False, False, True, True]])
        winners, score_words = [], []
        for t in (0., 3 * 2.**-53, 5 * 2.**-53, 1.):
            head = R.head_at(parent, endpoint, R.key_of(t), {}, lambda: None)
            scores, _, _ = vg.strict_scores(head, h)
            winners.append(int(np.where(masks, scores, -np.inf).argmax(1)[0]))
            score_words.append(float(scores[0, 1]))
        self.assertEqual(winners, [1, 5, 1, 1])
        self.assertEqual(score_words, [1., 1. - 2.**-53, 1., 1.])
        self.assertEqual(R.head_at(parent, endpoint, 0, {}, lambda: None).tobytes(), parent.tobytes())
        self.assertEqual(R.head_at(parent, endpoint, R.ONE_KEY, {}, lambda: None).tobytes(), endpoint.tobytes())

    def test_negative_hidden_enclosure_and_original_ball(self):
        rng = np.random.Generator(np.random.PCG64(924))
        parent = np.zeros((4, 49)); parent[:3, 48] = -1.; parent[3, 48] = -.125
        endpoint = parent.copy(); endpoint[:3] += rng.integers(-2, 3, size=(3, 49)) / 256
        h = rng.integers(-16, 17, size=(9, 49)).astype('<f8') / 16; h[:, 48] = 1
        original, _, _ = vg.strict_scores(parent, h)
        lo, hi = R.key_of(.25), R.key_of(.75)
        low, high = R.word_box(parent, endpoint, lo, hi, {}, lambda: None)
        self.assertTrue(R.ball_box(parent, low, high, {}, lambda: None)['entirely_inside'])
        scores_low, scores_high = R.score_box(h, low, high, original[:, (0, 4, 5)].copy(), {}, lambda: None)
        masks = np.ones((9, 6), dtype=bool)
        possible = R.possible_actions(scores_low, scores_high, masks, {}, lambda: None)
        for t in (.25, math.nextafter(.25, 1.), .5, math.nextafter(.75, 0.), .75):
            head = R.head_at(parent, endpoint, R.key_of(t), {}, lambda: None)
            actual, _, _ = vg.strict_scores(head, h)
            self.assertTrue(np.all((scores_low <= actual) & (actual <= scores_high)))
            self.assertTrue(np.all(possible[np.arange(9), actual.argmax(1)]))
        sub_parent, sub_endpoint = parent.copy(), parent.copy()
        sub_parent[0, 0], sub_endpoint[0, 0] = -np.nextafter(0., 1.), np.nextafter(0., 1.)
        negative_zero = R.head_at(sub_parent, sub_endpoint, R.key_of(.25), {}, lambda: None)[0, 0]
        positive_zero = R.head_at(sub_parent, sub_endpoint, R.key_of(.5), {}, lambda: None)[0, 0]
        self.assertEqual(float(negative_zero).hex(), '-0x0.0p+0')
        self.assertEqual(float(positive_zero).hex(), '0x0.0p+0')

    def test_lowest_index_ties_and_illegal_dominators(self):
        low = np.array([[0., 0., -1., -1., 0., 0.], [0., 1., 2., -1., 1., -1.]])
        high = low.copy(); high[1, 1] = 1.5
        masks = np.array([[True, True, False, False, True, True], [True, True, False, False, True, True]])
        actual = R.possible_actions(low, high, masks, {}, lambda: None)
        self.assertEqual(actual.tolist(), [[True, False, False, False, False, False],
                                         [False, True, False, False, False, False]])

    def test_ordered_bound_matches_exhaustive_policies_with_nonunit_mass(self):
        g = graph([0, 1, 1, 2], [.1, .3, -.2, 1.], {
            (0, 1): [(.5, 1, .1), (.5 + 2.**-48, 2, .2)],
            (0, 2): [(1., 2, 0.), (0., 1, 0.)],
            (1, 1): [(1., 3, .1)], (2, 1): [(1., 3, .2)]})
        old = [0, 0, 0, 0]; _, detail = policy(g, old)
        prepared = D.prepare(g, old, detail['values'], {}, lambda: None)
        allowed = g['masks']; upper = D.upper(prepared, allowed, {}, lambda: None)
        values = []
        for actions in itertools.product(*[[a for a, legal in enumerate(row) if legal] for row in allowed]):
            report, raw = policy(g, actions); values.append(report['utility'])
            self.assertTrue(np.all(raw['values'] <= upper['values']))
        self.assertEqual(upper['initial_value'], max(values))
        bad = dict(g, edges=[[[(-1., 1, 0.)], [], []]] + g['edges'][1:])
        with self.assertRaises(ValueError): D.prepare(bad, old, detail['values'], {}, lambda: None)

    def test_exact_zero_advantage_does_not_imply_F64_nondecrease(self):
        g = graph([0, 1, 1, 1], [0., 1., -1., 2.**-54], {
            (0, 1): [(.25, 1, 0.), (.25, 2, 0.), (.5, 3, 0.)],
            (0, 2): [(.25, 1, 0.), (.5, 3, 0.), (.25, 2, 0.)]})
        old, new = [1, 5, 5, 5], [2, 5, 5, 5]
        old_report, detail = policy(g, old); new_report, _ = policy(g, new)
        prepared = D.prepare(g, old, detail['values'], {}, lambda: None)
        self.assertEqual(prepared['exact_q'][0][2], prepared['exact_values'][0])
        self.assertEqual((old_report['utility'], new_report['utility']), (2.**-55, 0.))
        self.assertFalse(prepared['safe'][0][2])
        self.assertEqual(exact.certify(g, old, new)['initial_delta']['numerator'], '0')

    def test_old_occupancy_misses_a_newly_reached_harmful_action(self):
        g = graph([0, 1, 2], [0., 1., -1.], {
            (0, 1): [(1., 1, .5)], (1, 1): [(1., 2, 0.)]})
        old, new = [0, 5, 5], [1, 1, 5]
        _, detail = policy(g, old)
        prepared = D.prepare(g, old, detail['values'], {}, lambda: None)
        surrogate = sum(Fraction(float(detail['occupancy'][s])) *
            (prepared['exact_q'][s][new[s]] - prepared['exact_values'][s]) for s in range(3))
        certificate = exact.certify(g, old, new)
        self.assertEqual(surrogate, Fraction(1, 2))
        self.assertEqual(certificate['initial_delta'], dict(numerator='-3', denominator='2'))
        self.assertTrue(prepared['safe'][0][1]); self.assertFalse(prepared['safe'][1][1])

    def test_conditional_frontier_finds_task_gain_not_teacher_fit(self):
        problem = tiny_problem(); frontier = Frontier(problem, 64, 64)
        self.assertEqual(frontier.advance(), 'CONDITIONAL_FULL_RAY_NDU_OPTIMUM')
        answer = frontier.snapshot()
        self.assertGreater(answer['best']['objective'], problem.baseline)
        self.assertEqual(answer['best']['objective'], Fraction(.9))
        self.assertEqual(answer['gap'], 0); self.assertFalse(answer['source_authenticated'])
        self.assertFalse(answer['original_strict_scores_replayed'])
        self.assertFalse(answer['serialized_model_verified'])

    def test_full_NDU_search_keeps_reached_negative_advantage_with_positive_PDI(self):
        g = graph([0, 1, 2], [.25, 1., .8], {
            (0, 1): [(1., 1, 0.)], (1, 1): [(1., 2, 0.)]})
        h = np.zeros((3, 49)); h[:, 48] = 1
        parent = np.zeros((4, 49)); parent[:3, 48] = [-1., -4., -4.]; parent[3, 48] = .5
        endpoint = parent.copy(); endpoint[0, 48] = 1.
        scores, _, _ = vg.strict_scores(parent, h); _, old = vg.evaluate(g, scores)
        problem = Problem(parent, [endpoint.copy() for _ in range(4)], [g], [h], [scores],
                          [old['values']], {}, lambda: None)
        frontier = Frontier(problem, 64, 64)
        self.assertEqual(frontier.advance(), 'EXPANSION_CAP_PENDING_COVER_RETAINED')
        snapshot = frontier.snapshot(); best = snapshot['best']
        # Coupled equal H rows prevent the tabular upper=1 from being attained.
        # The fixed64 cap must preserve that unresolved gap, not call it optimal.
        self.assertEqual(snapshot['upper'], Fraction(1))
        self.assertEqual(snapshot['gap'], Fraction(1) - Fraction(.8))
        self.assertTrue(snapshot['pending'])
        self.assertEqual(best['objective'], Fraction(.8))
        detail = best['worlds'][0]
        self.assertFalse(detail['all_state_sufficient_safety'])
        self.assertEqual(detail['certificate']['reached_negative_advantage_nodes'], 1)
        delta = detail['certificate']['initial_delta']
        self.assertGreater(Fraction(int(delta['numerator']), int(delta['denominator'])), 0)
        self.assertGreater(detail['initial_F64_delta'], 0)

    def test_cap_budget_and_overflow_keep_complete_unresolved_cover(self):
        problem = tiny_problem(); limited = Frontier(problem, 0, 0)
        self.assertIn('CAP', limited.advance()); self.assertEqual(len(limited.snapshot()['pending']), 4)
        stopped = Frontier(problem, 64, 64); before = stopped.snapshot()['pending']; calls = [0]
        def fail():
            calls[0] += 1
            if calls[0] == 5: raise TimeoutError('manufactured controlled interruption')
        problem.budget = fail
        with self.assertRaises(TimeoutError): stopped.advance()
        self.assertEqual(stopped.snapshot()['pending'], before)
        with self.assertRaises(RuntimeError): stopped.advance()
        self.assertGreater(problem.work['exact_ball_box_words_attempted'], problem.work['exact_ball_box_words_completed'])
        work = {}; h = np.ones((1, 49)); head = np.full((3, 49), 1e308); terminal = np.zeros((1, 3))
        with self.assertRaisesRegex(ArithmeticError, 'nonfinite intermediate'):
            R.score_box(h, head, head, terminal, work, lambda: None)
        self.assertGreater(work['score_additions_completed'], 0)


if __name__ == '__main__':
    unittest.main()
