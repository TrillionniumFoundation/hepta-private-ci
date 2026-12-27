"""Exact synthetic global NDU with periodic exercise-right resets.

Reset changes the exercise budget, never the global utility prefix. Three
independent solvers are compared: a four-number prefix, normalized preference
thresholds, and a full observed-payment history with direct terminal nesting.
A rational ReLU DAG compiles the threshold Bellman equations. No market data
or fitted profitability claim appears in this module.
"""
from dataclasses import dataclass
from fractions import Fraction as F
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
import json
import random


ACTIONS = (0, 1, -1)


def clip(x, low, high):
    assert low <= high
    return min(high, max(low, x))


def ndu(payments, K, gamma):
    value = F(0)
    for reward in reversed(payments):
        value = clip(reward + gamma * value, -K, K)
    return value


def prefix_update(prefix, reward, K, gamma):
    a, b, low, high = prefix
    return (a + b * reward, b * gamma,
            clip(a - b * K, low, high), clip(a + b * K, low, high))


@dataclass
class Law:
    levels: list
    resets: dict
    K: F = F(4)
    gamma: F = F(15, 16)
    initial: tuple = ((0, F(1)),)
    unavailable: tuple = (4,)

    def __post_init__(self):
        self.T = len(self.levels)
        assert self.T > 0 and self.K > 0 and 0 < self.gamma <= 1
        assert 0 in self.resets and all(0 <= t < self.T and r >= 0
                                      for t, r in self.resets.items())
        assert sum(p for _, p in self.initial) == 1
        assert all(p >= 0 and c in self.levels[0] for c, p in self.initial)
        for t, level in enumerate(self.levels):
            for row in level.values():
                assert row and sum(z[0] for z in row) == 1
                for p, gross, cost, nxt in row:
                    assert p >= 0 and cost >= 0
                    for action in (1, -1):
                        assert -self.K <= action * gross - cost <= self.K
                    assert t + 1 == self.T or nxt in self.levels[t + 1]

    def actions(self, cell, rights):
        return (0,) if cell in self.unavailable or rights == 0 else ACTIONS

    def reward(self, atom, action):
        # All synthetic payments are already legal bounded instant values.
        return F(0) if action == 0 else action * atom[1] - atom[2]

    def next_rights(self, t, rights, action):
        left = rights - int(action != 0)
        assert left >= 0
        return self.resets.get(t + 1, left)


def prefix_solver(law):
    policy = {}

    @lru_cache(None)
    def value(t, cell, rights, prefix):
        if t == law.T:
            a, _, low, high = prefix
            return clip(a, low, high)
        scores = []
        for action in law.actions(cell, rights):
            left = law.next_rights(t, rights, action)
            q = sum(z[0] * value(t + 1, z[3], left,
                                 prefix_update(prefix, law.reward(z, action),
                                               law.K, law.gamma))
                    for z in law.levels[t][cell])
            scores.append((action, q))
        action, best = max(scores, key=lambda x: x[1])
        policy[t, cell, rights, prefix] = action
        return best

    root = sum(p * value(0, c, law.resets[0], (F(0), F(1), -law.K, law.K))
               for c, p in law.initial)
    return root, value, policy


def threshold_solver(law):
    """J_t = max E clip(U_t, alpha, beta); exact canonicalization on [-K,K]."""
    policy = {}

    @lru_cache(None)
    def stored(t, cell, rights, alpha, beta):
        if t == law.T:
            return clip(F(0), alpha, beta)
        scores = action_scores(t, cell, rights, alpha, beta)
        action, best = max(scores, key=lambda x: x[1])
        policy[t, cell, rights, alpha, beta] = action
        return best

    def value(t, cell, rights, alpha, beta):
        assert alpha <= beta
        if alpha >= law.K:
            return alpha
        if beta <= -law.K:
            return beta
        return stored(t, cell, rights, max(-law.K, alpha), min(law.K, beta))

    def action_scores(t, cell, rights, alpha, beta):
        low, high = clip(-law.K, alpha, beta), clip(law.K, alpha, beta)
        scores = []
        for action in law.actions(cell, rights):
            left = law.next_rights(t, rights, action)
            q = F(0)
            for z in law.levels[t][cell]:
                reward = law.reward(z, action)
                q += z[0] * (reward + law.gamma * value(
                    t + 1, z[3], left, (low - reward) / law.gamma,
                    (high - reward) / law.gamma))
            scores.append((action, q))
        return scores

    root = sum(p * value(0, c, law.resets[0], -law.K, law.K)
               for c, p in law.initial)
    return root, value, action_scores, stored, policy


def history_oracle(law):
    """No prefix state, normalized thresholds, or compiled value is used."""
    visits = 0

    def value(t, cell, rights, history):
        nonlocal visits
        visits += 1
        if t == law.T:
            return ndu(history, law.K, law.gamma)
        return max(sum(z[0] * value(
            t + 1, z[3], law.next_rights(t, rights, action),
            history + (law.reward(z, action),))
            for z in law.levels[t][cell])
            for action in law.actions(cell, rights))

    root = sum(p * value(0, c, law.resets[0], ()) for c, p in law.initial)
    return root, visits


def evaluate_prefix_policy(reference, actual=None):
    """Measure a frozen reference policy using direct terminal nesting."""
    actual = reference if actual is None else actual
    assert (reference.T, reference.K, reference.gamma, reference.resets) == (
        actual.T, actual.K, actual.gamma, actual.resets)
    _, value, policy = prefix_solver(reference)

    def visit(t, cell, rights, prefix, history):
        if t == actual.T:
            return ndu(history, actual.K, actual.gamma), sum(history)
        value(t, cell, rights, prefix)
        action = policy[t, cell, rights, prefix]
        answer = [F(0), F(0)]
        for z in actual.levels[t][cell]:
            reward = actual.reward(z, action)
            got = visit(t + 1, z[3], actual.next_rights(t, rights, action),
                        prefix_update(prefix, reward, actual.K, actual.gamma),
                        history + (reward,))
            for k in (0, 1):
                answer[k] += z[0] * got[k]
        return tuple(answer)

    results = [F(0), F(0)]
    for c, p in actual.initial:
        got = visit(0, c, actual.resets[0], (F(0), F(1), -actual.K, actual.K), ())
        for k in (0, 1):
            results[k] += p * got[k]
    return results


def episode_local_policy(law):
    """Optimize each episode separately, then measure its GLOBAL nested NDU."""
    stops = sorted(law.resets) + [law.T]
    choices = {}

    @lru_cache(None)
    def local(t, cell, rights, history, stop):
        if t == stop:
            return ndu(history, law.K, law.gamma)
        scores = []
        for action in law.actions(cell, rights):
            q = sum(z[0] * local(t + 1, z[3], rights - int(action != 0),
                                 history + (law.reward(z, action),), stop)
                    for z in law.levels[t][cell])
            scores.append((action, q))
        action, best = max(scores, key=lambda x: x[1])
        choices[t, cell, rights, history, stop] = action
        return best

    def evaluate(t, cell, rights, history, local_history, completed_sum):
        if t == law.T:
            return ndu(history, law.K, law.gamma), completed_sum + ndu(
                local_history, law.K, law.gamma), sum(history)
        if t in law.resets and t != 0:
            completed_sum += ndu(local_history, law.K, law.gamma)
            local_history = ()
        stop = next(s for s in stops if s > t)
        local(t, cell, rights, local_history, stop)
        action = choices[t, cell, rights, local_history, stop]
        answer = [F(0), F(0), F(0)]
        for z in law.levels[t][cell]:
            reward = law.reward(z, action)
            got = evaluate(t + 1, z[3], law.next_rights(t, rights, action),
                           history + (reward,), local_history + (reward,),
                           completed_sum)
            for k in (0, 1, 2):
                answer[k] += z[0] * got[k]
        return tuple(answer)

    result = [F(0), F(0), F(0)]
    for c, p in law.initial:
        got = evaluate(0, c, law.resets[0], (), (), F(0))
        for k in (0, 1, 2):
            result[k] += p * got[k]
    return result, local, choices


class ReluDAG:
    """Rational affine/positive-part network; repeated nodes share parameters."""
    def __init__(self):
        self.nodes = []
        self.intern = {}
        self.alpha = self.node(('input', 0))
        self.beta = self.node(('input', 1))

    def node(self, spec):
        if spec not in self.intern:
            self.intern[spec] = len(self.nodes)
            self.nodes.append(spec)
        return self.intern[spec]

    def constant(self, x):
        return self.node(('constant', F(x)))

    def affine(self, bias, terms):
        merged = {}
        for weight, node in terms:
            merged[node] = merged.get(node, F(0)) + weight
        clean = tuple((node, weight) for node, weight in sorted(merged.items()) if weight)
        if not clean:
            return self.constant(bias)
        if not bias and len(clean) == 1 and clean[0][1] == 1:
            return clean[0][0]
        return self.node(('affine', F(bias), clean))

    def maximum(self, x, y):
        if x == y:
            return x
        delta = self.affine(0, [(1, x), (-1, y)])
        pos = self.node(('relu', delta))
        return self.affine(0, [(1, y), (1, pos)])

    def minimum(self, x, y):
        if x == y:
            return x
        delta = self.affine(0, [(1, x), (-1, y)])
        pos = self.node(('relu', delta))
        return self.affine(0, [(1, x), (-1, pos)])

    def clipped(self, x, low, high):
        return self.maximum(low, self.minimum(high, x))

    def evaluate(self, alpha, beta):
        assert alpha <= beta
        values = []
        for n in self.nodes:
            if n[0] == 'input':
                value = (alpha, beta)[n[1]]
            elif n[0] == 'constant':
                value = n[1]
            elif n[0] == 'affine':
                value = n[1] + sum(w * values[i] for i, w in n[2])
            elif n[0] == 'relu':
                value = max(F(0), values[n[1]])
            else:
                raise ValueError(n[0])
            values.append(value)
        return values

    def export(self, outputs):
        def encode(x):
            if isinstance(x, F):
                return str(x)
            if isinstance(x, tuple):
                return [encode(y) for y in x]
            return x
        return dict(inputs=['alpha', 'beta'], nodes=[encode(n) for n in self.nodes],
                    outputs=outputs, arithmetic='exact rational affine plus ReLU')


def compile_threshold(law, start_t=0, cell=0, rights=None):
    net = ReluDAG()
    rights = law.resets[start_t] if rights is None else rights

    @lru_cache(None)
    def value(t, cell, left, alpha, beta):
        if t == law.T:
            return net.clipped(net.constant(0), alpha, beta)
        q = scores(t, cell, left, alpha, beta)
        best = q[0][1]
        for _, node in q[1:]:
            best = net.maximum(best, node)
        return best

    def scores(t, cell, left, alpha, beta):
        low = net.clipped(net.constant(-law.K), alpha, beta)
        high = net.clipped(net.constant(law.K), alpha, beta)
        result = []
        for action in law.actions(cell, left):
            terms, bias = [], F(0)
            for z in law.levels[t][cell]:
                reward = law.reward(z, action)
                a = net.affine(-reward / law.gamma, [(1 / law.gamma, low)])
                b = net.affine(-reward / law.gamma, [(1 / law.gamma, high)])
                nxt = value(t + 1, z[3], law.next_rights(t, left, action), a, b)
                bias += z[0] * reward
                terms.append((z[0] * law.gamma, nxt))
            result.append((action, net.affine(bias, terms)))
        return result

    q = scores(start_t, cell, rights, net.alpha, net.beta)
    root = value(start_t, cell, rights, net.alpha, net.beta)
    return net, dict(value=root, scores=q), value.cache_info()._asdict()


def counterexample(production_shape=False):
    first = [(F(1, 3), F(g), F(0), 0) for g in (-2, 0, 4)]
    last = [(F(2, 25), F(399, 100), F(1, 100), 0),
            (F(23, 25), F(-3, 10), F(1, 100), 0)]
    if not production_shape:
        return Law([{0: first}, {0: last}], {0: 1, 1: 1})
    levels = []
    for t in range(8):
        cell = 0 if t in (3, 4) else 4
        nxt = 0 if t + 1 in (3, 4) else 4
        row = first if t == 3 else last if t == 4 else [(F(1), F(0), F(0), nxt)]
        levels.append({cell: [(p, g, k, nxt) for p, g, k, _ in row]})
    return Law(levels, {0: 2, 4: 2}, initial=((4, F(1)),))


def random_fixture(seed, length=4):
    rng = random.Random(seed)
    levels = []
    for _ in range(length):
        level = {}
        for c in (0, 1):
            p = F(rng.choice((1, 2, 3)), 4)
            row = []
            for prob in (p, 1 - p):
                gross = F(rng.choice((-39, -20, -3, 0, 3, 20, 39)), 10)
                row.append((prob, gross, F(1, 10), rng.randrange(2)))
            level[c] = row
        levels.append(level)
    return Law(levels, {0: 1 + seed % 2, length // 2: 1 + (seed // 2) % 2},
               initial=((0, F(1, 2)), (1, F(1, 2))))


def full_budget_fixture():
    return Law([{0: [(F(1), F(1), F(0), 0)]} for _ in range(8)], {0: 2, 4: 2})


def cross_reset_correlation():
    """Same episode marginals, different boundary reward/next-state coupling."""
    second = {
        0: [(F(9, 10), F(1), F(0), 0), (F(1, 10), F(-4), F(0), 0)],
        1: [(F(1, 2), F(4), F(0), 0), (F(1, 2), F(-4), F(0), 0)]}
    original = Law([{0: [(F(1, 2), F(4), F(0), 0),
                        (F(1, 2), F(-4), F(0), 1)]}, second], {0: 1, 1: 1})
    reversed_law = Law([{0: [(F(1, 2), F(4), F(0), 1),
                            (F(1, 2), F(-4), F(0), 0)]}, second], {0: 1, 1: 1})
    for indices in [(1, 2), (3,)]:
        margins = []
        for model in (original, reversed_law):
            m = {}
            for z in model.levels[0][0]:
                key = tuple(z[k] for k in indices)
                m[key] = m.get(key, F(0)) + z[0]
            margins.append(m)
        assert margins[0] == margins[1]
    assert original.levels[1] == reversed_law.levels[1]
    a, _, pa = prefix_solver(original)
    b, _, pb = prefix_solver(reversed_law)
    frozen, _ = evaluate_prefix_policy(original, reversed_law)
    assert a == b == F(15, 16) and b - frozen == F(33, 64)
    assert history_oracle(original)[0] == a and history_oracle(reversed_law)[0] == b
    key = (0, 0, 1, (F(0), F(1), -original.K, original.K))
    return dict(original_optimum=str(a), reversed_boundary_optimum=str(b),
                original_first_action=pa[key], reversed_first_action=pb[key],
                frozen_original_policy_on_reversed_boundary=str(frozen),
                exact_regret=str(b - frozen),
                same_first_payment_marginal=True, same_next_cell_marginal=True,
                identical_second_episode_conditional_laws=True,
                scope='Synthetic boundary-joint-law counterexample; no empirical market independence assertion.')


def check(law):
    prefix, pf, policy = prefix_solver(law)
    threshold, tf, scores, stored, _ = threshold_solver(law)
    history, visits = history_oracle(law)
    local, _, _ = episode_local_policy(law)
    measured, cash = evaluate_prefix_policy(law)
    assert prefix == threshold == history and local[0] <= prefix
    assert measured == prefix
    return dict(global_optimum=str(prefix), episode_local_global_value=str(local[0]),
                episode_local_sum_of_episode_ndu=str(local[1]),
                global_policy_expected_cash=str(cash),
                episode_local_expected_cash=str(local[2]),
                global_advantage=str(prefix - local[0]),
                history_oracle_nodes=visits, prefix_cache=pf.cache_info()._asdict(),
                normalized_cache=stored.cache_info()._asdict())


def main():
    law = counterexample()
    result = check(law)
    assert result['global_optimum'] == '1697/2400'
    root, value, policy = prefix_solver(law)
    initial = (F(0), F(1), -law.K, law.K)
    assert policy[0, 0, 1, initial] == 1
    downstream = []
    for a in (F(-2), F(0), F(4)):
        pref = prefix_update(initial, a, law.K, law.gamma)
        downstream.append(dict(settled_instant=str(a), rights_after_reset=1,
                               global_action=policy[1, 0, 1, pref], episode_local_action=1,
                               root_unit_scores=[[action, str(sum(z[0] * clip(
                                   a + law.gamma * law.reward(z, action), -law.K, law.K)
                                   for z in law.levels[1][0]))] for action in ACTIONS]))
    assert [z['global_action'] for z in downstream] == [-1, 1, 0]
    # At most one trade WITHOUT the boundary reset cannot attain the optimum.
    no_reset = Law(law.levels, {0: 1})
    assert prefix_solver(no_reset)[0] == F(2, 3)
    result.update(first_action=1, next_episode=downstream,
                  no_reset_one_right_optimum='2/3', reset_discards_prefix=False)
    assert result['global_policy_expected_cash'] == '33/50'
    assert F(result['global_policy_expected_cash']) < F(result['episode_local_expected_cash'])
    shaped = check(counterexample(True))
    assert F(shaped['global_optimum']) == law.gamma ** 3 * root
    budget = full_budget_fixture()
    budget_result = check(budget)
    _, budget_value, budget_policy = prefix_solver(budget)
    assert F(budget_result['global_optimum']) == sum(budget.gamma ** t for t in (0, 1, 4, 5))
    prefix, rights, trace = initial, 2, []
    for t in range(8):
        action = budget_policy[t, 0, rights, prefix]
        trace.append(dict(t=t, rights_before=rights, action=action))
        prefix = prefix_update(prefix, F(action), budget.K, budget.gamma)
        rights = budget.next_rights(t, rights, action)
    assert [x['t'] for x in trace if x['action']] == [0, 1, 4, 5]
    budget_result['trace'] = trace
    budget_result['without_reset_two_total_rights'] = str(prefix_solver(Law(budget.levels, {0: 2}))[0])
    fixtures = []
    for seed in range(12):
        row = check(random_fixture(seed)); row['seed'] = seed; fixtures.append(row)
    _, fn, qfn, _, _ = threshold_solver(law)
    result['first_action_scores'] = [[a, str(q)] for a, q in qfn(0, 0, 1, -law.K, law.K)]
    net, outputs, compiler_cache = compile_threshold(law)
    grid = [F(x) for x in (-8, -4, -2, 0, 2, 4, 8)]
    checked = 0
    for a in grid:
        for b in grid:
            if a <= b:
                vals = net.evaluate(a, b)
                assert vals[outputs['value']] == fn(0, 0, 1, a, b)
                for (act, idx), (act2, score) in zip(outputs['scores'], qfn(0, 0, 1, a, b)):
                    assert act == act2 and vals[idx] == score
                checked += 1
    # Feed the actual carried preferences to a separately compiled second-hour head.
    head, heads, _ = compile_threshold(law, start_t=1, rights=1)
    for record in downstream:
        p = prefix_update(initial, F(record['settled_instant']), law.K, law.gamma)
        a, b, low, high = p
        values = head.evaluate((low - a) / b, (high - a) / b)
        action = max(heads['scores'], key=lambda pair: values[pair[1]])[0]
        assert action == record['global_action']
    exported = net.export(outputs)
    digest = sha256(json.dumps(exported, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    out = dict(schema='hepta.wsp.global-ndu-reset.v1', synthetic=True,
               objective='bounded_instant; one nested NDU across every reset',
               K=str(law.K), gamma_per_tick=str(law.gamma),
               minimal_counterexample=result, four_slot_two_right_shape=shaped,
               all_four_reset_rights_used=budget_result,
               boundary_joint_law_counterexample=cross_reset_correlation(),
               independent_random_fixtures=fixtures,
               circuit=dict(nodes=len(net.nodes), relus=sum(n[0] == 'relu' for n in net.nodes),
                            rational_preference_pairs_checked=checked,
                            compiler_cache=compiler_cache, sha256=digest,
                            exported_minimal_network=exported),
               scope='Synthetic exact arithmetic only. Reset modifies rights, not utility history. No fitted cross-hour market law or real-return experiment.',
               complexity='Sufficient-state merging and CPWL/ReLU composition are exact; worst-case state and circuit growth can remain exponential.',
               source_sha256=sha256(Path(__file__).read_bytes()).hexdigest())
    Path(__file__).with_suffix('.json').write_text(json.dumps(out, indent=2) + '\n')
    summary = dict(out)
    summary['circuit'] = {k: v for k, v in out['circuit'].items() if k != 'exported_minimal_network'}
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
