"""Bounded full-ray NDU search. No source/serialization authority or A>=0 filter."""
import copy
from fractions import Fraction
import numpy as np
import ordered_dp as D
import ray_interval as R


class Problem:
    """Owned caller must authenticate immutable original graphs/H/heads/cache first."""

    def __init__(self, parent, endpoints, graphs, hidden, scores, values, work, budget):
        R.finite(parent, (4, 49))
        if (len(endpoints) != 4 or not 1 <= len(graphs) <= 32
                or not len(graphs) == len(hidden) == len(scores) == len(values)
                or sum(len(g['states']) for g in graphs) > 20000):
            raise ValueError('four fixed rays; at most32 worlds/20000 states')
        self.parent = parent.copy()
        self.endpoints = []
        self.work, self.budget, self.worlds = work, budget, []
        for head in endpoints:
            R.finite(head, (4, 49))
            if head[3].tobytes() != parent[3].tobytes():
                raise ValueError('endpoint changed B49 words')
            bound = R.ball_box(parent, head[:3], head[:3], work, budget)
            if not bound['entirely_inside']:
                raise ValueError('every frozen endpoint must satisfy original exact ball')
            self.endpoints.append(head.copy())
        for graph, h, score, old_values in zip(graphs, hidden, scores, values):
            n = len(graph['states']); R.finite(h, (n, 49)); R.finite(score, (n, 6))
            masks = np.asarray(graph['masks'], dtype=bool)
            if masks.shape != (n, 6):
                raise ValueError('complete masks')
            terminals = score[:, (0, 4, 5)].copy()
            replay, _ = R.score_box(h, parent[:3], parent[:3], terminals, work, budget)
            if replay.tobytes() != score.tobytes():
                raise ValueError('incumbent cache is not this conditional49-tree profile')
            old_actions = np.where(masks, score, -np.inf).argmax(1).tolist()
            prepared = D.prepare(graph, old_actions, old_values, work, budget)
            self.worlds.append(dict(prepared=prepared, hidden=h.copy(), masks=masks.copy(),
                terminals=terminals, safe=np.asarray(prepared['safe'], dtype=bool)))
        self.baseline = D.mean_words([w['prepared']['values'][w['prepared']['initial']]
                                     for w in self.worlds])

    def interval(self, ray, lo, hi):
        if type(ray) is not int or not 0 <= ray < 4:
            raise ValueError('frozen ray index')
        R.charge(self.work, 'ray_intervals_attempted'); self.budget()
        low, high = R.word_box(self.parent, self.endpoints[ray], lo, hi, self.work, self.budget)
        ball = R.ball_box(self.parent, low, high, self.work, self.budget)
        if not ball['entirely_inside']:
            raise ArithmeticError('center-to-admitted-endpoint ray lost the original ball invariant')
        upper_values = []
        for world in self.worlds:
            low_score, high_score = R.score_box(world['hidden'], low, high, world['terminals'],
                                               self.work, self.budget)
            possible = R.possible_actions(low_score, high_score, world['masks'], self.work, self.budget)
            bound = D.upper(world['prepared'], possible.tolist(), self.work, self.budget)
            upper_values.append(bound['initial_value'])
        R.charge(self.work, 'ray_intervals_completed')
        return dict(upper=D.mean_words(upper_values), family='FULL_FOUR_RAYS_NO_ADVANTAGE_FILTER')

    def point(self, ray, key):
        """Conditional numerical witness; later source-owned strict replay is mandatory."""
        if type(ray) is not int or not 0 <= ray < 4:
            raise ValueError('frozen ray index')
        R.charge(self.work, 'ray_points_attempted'); self.budget()
        head = R.head_at(self.parent, self.endpoints[ray], key, self.work, self.budget)
        if not R.ball_box(self.parent, head[:3], head[:3], self.work, self.budget)['entirely_inside']:
            raise ArithmeticError('represented point outside original ball')
        actual_values, action_arrays, diagnostics = [], [], []
        for world in self.worlds:
            score, _ = R.score_box(world['hidden'], head[:3], head[:3], world['terminals'],
                                    self.work, self.budget)
            actions = np.where(world['masks'], score, -np.inf).argmax(1)
            action_arrays.append(actions.tolist())
            single = [[a == int(action) for a in range(6)] for action in actions]
            numerical = D.upper(world['prepared'], single, self.work, self.budget)
            actual_values.append(numerical['initial_value'])
            R.charge(self.work, 'point_exact_certificates_attempted'); self.budget()
            certificate = D.exact.certify(world['prepared']['graph'], world['prepared']['old_actions'], actions.tolist())
            R.charge(self.work, 'point_exact_certificates_completed')
            R.charge(self.work, 'point_exact_policy_DPs_completed', 2)
            R.charge(self.work, 'point_exact_occupancy_passes_completed')
            diagnostics.append(dict(certificate=certificate,
                all_state_sufficient_safety=bool(np.all(world['safe'][np.arange(len(actions)), actions])),
                every_F64_state_value_nondecreasing=bool(np.all(np.asarray(numerical['values']) >= world['prepared']['values'])),
                initial_F64_value=numerical['initial_value'],
                initial_F64_delta=Fraction(numerical['initial_value']) - Fraction(world['prepared']['values'][world['prepared']['initial']])))
        R.charge(self.work, 'ray_points_completed')
        return dict(eligible=True, objective=D.mean_words(actual_values), ray=ray, key=key,
                    actions=action_arrays, worlds=diagnostics, source_authenticated=False,
                    original_strict_scores_replayed=False, serialized_model_verified=False)


class Frontier:
    """Inclusive word intervals; a controlled precommit exception preserves coverage."""

    def __init__(self, problem, max_expansions=64, max_points=64):
        if (type(max_expansions) is not int or type(max_points) is not int
                or not 0 <= max_expansions <= 4096 or not 0 <= max_points <= 4096):
            raise ValueError('fixed bounded search caps')
        self.problem, self.max_expansions, self.max_points = problem, max_expansions, max_points
        # Root regions are conservative before any optional bound calculation.
        pending = [dict(ray=r, lo=0, hi=R.ONE_KEY, upper=None) for r in range(4)]
        best = dict(ray=0, key=0, objective=problem.baseline, eligible=True,
                         source_authenticated=False, original_strict_scores_replayed=False)
        self._state = (pending, [], best, 0)
        self.points, self.called = 0, False

    @property
    def pending(self): return self._state[0]

    @property
    def removed(self): return self._state[1]

    @property
    def best(self): return self._state[2]

    @property
    def expanded(self): return self._state[3]

    def advance(self):
        if self.called:
            raise RuntimeError('single bounded search invocation; no implicit retry/resume')
        self.called = True
        while self.pending and self.expanded < self.max_expansions:
            # None is an unbounded/uncomputed region, never an empty region.
            chosen = min(range(len(self.pending)), key=lambda i: (
                self.pending[i]['upper'] is not None,
                -self.pending[i]['upper'] if self.pending[i]['upper'] is not None else Fraction(),
                self.pending[i]['ray'], self.pending[i]['lo']))
            item = self.pending[chosen]
            p = self.problem
            # Keep the original entire region until its complete replacement exists.
            bound = p.interval(item['ray'], item['lo'], item['hi'])
            effective = bound['upper']
            if item['upper'] is not None and effective is not None:
                effective = min(item['upper'], effective)
            if effective <= self.best['objective']:
                removed = self.removed + [dict(item, reason='dominated', upper=effective)]
                pending = self.pending[:chosen] + self.pending[chosen + 1:]
                state = (pending, removed, self.best, self.expanded + 1)
                p.budget()
                self._state = state
                continue
            if self.points >= self.max_points:
                # Recording a verified bound does not consume or remove coverage.
                pending = self.pending[:chosen] + [dict(item, upper=effective)] + self.pending[chosen + 1:]
                state = (pending, self.removed, self.best, self.expanded)
                p.budget(); self._state = state
                return 'POINT_CAP_PENDING_COVER_RETAINED'
            key = (item['lo'] + item['hi']) // 2
            self.points += 1
            point = p.point(item['ray'], key)
            if point['eligible'] and point['objective'] > effective:
                raise ArithmeticError('numerical witness exceeds proven conditional upper')
            best = self.best
            if point['eligible'] and point['objective'] > best['objective']:
                best = point
            children = [] if item['lo'] == item['hi'] else [
                dict(ray=item['ray'], lo=item['lo'], hi=key, upper=effective),
                dict(ray=item['ray'], lo=key + 1, hi=item['hi'], upper=effective)]
            if item['lo'] == item['hi'] and not point['eligible']:
                raise ArithmeticError('nonempty singleton bound disagrees with point eligibility')
            pending = self.pending[:chosen] + children + self.pending[chosen + 1:]
            removed = self.removed if children else self.removed + [
                dict(item, reason='evaluated_singleton', upper=point['objective'])]
            state = (pending, removed, best, self.expanded + 1)
            p.budget()
            # Controlled precommit exceptions retain the old entire covering state.
            # This is not filesystem durability or asynchronous signal safety.
            self._state = state
        return 'CONDITIONAL_FULL_RAY_NDU_OPTIMUM' if not self.pending else 'EXPANSION_CAP_PENDING_COVER_RETAINED'

    def snapshot(self):
        unknown = any(x['upper'] is None for x in self.pending)
        upper = None if unknown else max([self.best['objective']] + [x['upper'] for x in self.pending])
        return copy.deepcopy(dict(pending=self.pending, removed=self.removed, best=self.best,
            expanded=self.expanded, point_attempts=self.points, advance_called=self.called, upper=upper,
            gap=None if upper is None else upper-self.best['objective'],
            objective='Exact mean of original-ordered F64 initial-value words',
            family='FULL_FOUR_RAYS_NO_ADVANTAGE_FILTER',
            retention_gate_used_for_search=False, original_quality_gate_checked=False,
            source_authenticated=False, original_strict_scores_replayed=False,
            serialized_model_verified=False, fresh_generalization=False, production_adoption=False))
