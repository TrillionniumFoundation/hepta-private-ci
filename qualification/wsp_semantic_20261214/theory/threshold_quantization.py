"""Exact query-only threshold quantization for synthetic global NDU.

The carried prefix remains exact. Only the two controller inputs are rounded;
this is a new mathematical wrapper contract, not a claim that an existing HIA
entry already accepts arbitrary real inputs or implements this wrapper.
"""
from fractions import Fraction as F
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import random

from global_reset import (Law, clip, ndu, prefix_update, prefix_solver,
                          threshold_solver, counterexample, random_fixture)


def nearest_integer(x):
    """Exact nearest integer with ties to the even integer, also for negatives."""
    lo = x.numerator // x.denominator
    remainder = x - lo
    if remainder < F(1, 2):
        return lo
    if remainder > F(1, 2):
        return lo + 1
    return lo if lo % 2 == 0 else lo + 1


def round_query(alpha, beta, K, q):
    assert alpha <= beta and q > 0
    if alpha == beta or alpha >= K or beta <= -K:
        return None  # Value is action independent; choose the first legal action.
    alpha, beta = max(-K, alpha), min(K, beta)
    qa, qb = F(nearest_integer(q * alpha), q), F(nearest_integer(q * beta), q)
    assert qa <= qb
    error = max(abs(qa-alpha), abs(qb-beta))
    assert error <= F(1, 2*q)
    return alpha, beta, qa, qb, error


def quantized_rollout(law, q):
    _, oracle, scores, _, _ = threshold_solver(law)
    checked = dict(states=0, nonconstant_choices=0, certified_greedy=0,
                   differing_actions=0, positive_local_regrets=0)
    first = {}

    def choose(t, cell, rights, prefix):
        a, b, low, high = prefix
        alpha, beta = (low-a)/b, (high-a)/b
        legal = law.actions(cell, rights)
        rounded = round_query(alpha, beta, law.K, q)
        exact = dict(scores(t, cell, rights, alpha, beta))
        optimal = max(legal, key=exact.get)
        if len(legal) == 1 or rounded is None:
            selected, error, margin = legal[0], F(0), None
        else:
            ca, cb, qa, qb, error = rounded
            approx = dict(scores(t, cell, rights, qa, qb))
            for action in legal:
                # Canonicalization is exact. The pointwise 1-Lipschitz claim is
                # checked here over the exact numbers actually encountered.
                assert abs(exact[action]-approx[action]) <= error
            selected = max(legal, key=approx.get)
            margin = approx[selected] - max(approx[z] for z in legal if z != selected)
            checked['nonconstant_choices'] += 1
            if margin > 2*error:
                assert exact[selected] == exact[optimal]
                checked['certified_greedy'] += 1
        local = b*(exact[optimal]-exact[selected])
        bound = 2*b*error
        assert F(0) <= local <= bound
        checked['states'] += 1
        checked['differing_actions'] += selected != optimal
        checked['positive_local_regrets'] += local > 0
        if t == 0:
            first[cell] = selected
        return selected, local, bound

    @lru_cache(None)
    def evaluate(t, cell, rights, prefix):
        if t == law.T:
            a, _, low, high = prefix
            return clip(a, low, high), F(0), F(0)
        action, local, bound = choose(t, cell, rights, prefix)
        value, ledger, certificate = F(0), local, bound
        for atom in law.levels[t][cell]:
            reward = law.reward(atom, action)
            result = evaluate(t+1, atom[3], law.next_rights(t, rights, action),
                              prefix_update(prefix, reward, law.K, law.gamma))
            value += atom[0]*result[0]
            ledger += atom[0]*result[1]
            certificate += atom[0]*result[2]
        a, b, low, high = prefix
        optimum = a+b*oracle(t, cell, rights, (low-a)/b, (high-a)/b)
        assert optimum-value == ledger
        assert ledger <= certificate
        return value, ledger, certificate

    start = (F(0), F(1), -law.K, law.K)
    value, regret, certificate = F(0), F(0), F(0)
    for cell, p in law.initial:
        result = evaluate(0, cell, law.resets[0], start)
        value += p*result[0]
        regret += p*result[1]
        certificate += p*result[2]
    optimum, _, _ = prefix_solver(law)
    assert optimum-value == regret
    horizon_bound = sum(law.gamma**t for t in range(law.T))/q
    assert regret <= certificate <= horizon_bound

    # A direct terminal nesting oracle for this selected policy does not use
    # the compressed prefix to calculate terminal utility.
    def history_visit(t, cell, rights, prefix, history):
        if t == law.T:
            return ndu(history, law.K, law.gamma)
        a, b, low, high = prefix
        query = round_query((low-a)/b, (high-a)/b, law.K, q)
        legal = law.actions(cell, rights)
        if len(legal) == 1 or query is None:
            action = legal[0]
        else:
            current = dict(scores(t, cell, rights, query[2], query[3]))
            action = max(legal, key=current.get)
        return sum(atom[0]*history_visit(t+1, atom[3], law.next_rights(t, rights, action),
                    prefix_update(prefix, law.reward(atom, action), law.K, law.gamma),
                    history+(law.reward(atom, action),)) for atom in law.levels[t][cell])
    direct = sum(p*history_visit(0, c, law.resets[0], start, ()) for c,p in law.initial)
    assert direct == value
    return dict(q=q, horizon=law.T, optimum=optimum, quantized_policy_value=value,
                exact_regret=regret, pointwise_accumulated_bound=certificate,
                horizon_geometric_bound=horizon_bound, first_actions=first,
                exact_terminal_history_value=direct, checks=checked)


def loss_fixture():
    gamma = F(15,16)
    first = [(F(1), F(4)-gamma/F(29), F(0), 0)]
    second = [(F(61,62), F(4), F(0), 0), (F(1,62), F(-4), F(0), 0)]
    return Law([{0:first}, {0:second}], {0:1,1:1})


def encode(x):
    if isinstance(x, F):
        return str(x)
    if isinstance(x, dict):
        return {str(k):encode(v) for k,v in x.items()}
    if isinstance(x, (tuple,list)):
        return [encode(v) for v in x]
    return x


def main():
    # Every half-grid tie in this range, plus a monotonic fine rational sweep.
    for q in (15,240,2400,160000):
        for n in range(-40,41):
            point=F(2*n+1,2*q)
            got=nearest_integer(q*point)
            assert got in (n,n+1) and got%2 == 0
        rounded=[nearest_integer(F(n,29)*q) for n in range(-120,121)]
        assert rounded == sorted(rounded)
    fixture = loss_fixture()
    bad = quantized_rollout(fixture,15)
    assert bad['optimum'] == F(1841,464)
    assert bad['exact_regret'] == F(825,28768)
    assert bad['pointwise_accumulated_bound'] == F(7,116)
    assert bad['first_actions'] == {0:1}
    results=[]
    for name,law in [('positive_loss',fixture),('two_episode',counterexample()),
                     ('eight_slot',counterexample(True))]:
        for q in (15,240):
            results.append(dict(name=name,**quantized_rollout(law,q)))
    for seed in range(12):
        for q in (15,240):
            results.append(dict(name=f'random_{seed}',**quantized_rollout(random_fixture(seed),q)))
    # Direct exact threshold perturbation checks also cover states not reached
    # by the selected controller, without claiming finite sampling is a proof.
    rng=random.Random(20261214)
    _,_,score,_,_=threshold_solver(counterexample())
    pair_checks=0
    for _ in range(128):
        aa,bb=sorted(F(rng.randrange(-270,271),29) for _ in range(2))
        cc,dd=sorted(F(rng.randrange(-270,271),31) for _ in range(2))
        delta=max(abs(aa-cc),abs(bb-dd))
        for t in (0,1):
            left,right=dict(score(t,0,1,aa,bb)),dict(score(t,0,1,cc,dd))
            for action in left:
                assert abs(left[action]-right[action]) <= delta
                pair_checks += 1
    result=dict(schema='hepta.wsp.global-threshold-query-quantization.v1',
                source_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
                dependencies={name:sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
                              for name in ['global_reset.py']},
                arithmetic='Exact Fraction; no machine rounding is hidden in these comparisons.',
                contract='Exact carried prefix, fixed finite conditional law, monotone nearest query rounding only. Resets alter rights but not global discount.',
                existing_HIA_scope='Existing machine tests cover a fixed 1/15 lattice. This new arbitrary-rational query wrapper has not been deployed in that entry.',
                gamma='15/16', q_values=[15,240], rollout_cases=results,
                nonzero_regret_cases=sum(z['exact_regret']>0 for z in results),
                lipschitz_action_pair_checks=pair_checks,
                uniform_bound='(sum_{t=0}^{T-1} gamma^t)/q <= 16/q; strong margin > 2*query_error certifies the greedy action.',
                planning=[dict(q=q,arbitrary_horizon_discounted_query_bound=str(F(16,q)))
                          for q in (15,240,2400,160000)],
                limits=['Finite-law value, not a market profitability or distribution-confidence bound.',
                        'No bound for erroneous prefix carry is claimed without an additional threshold-error estimate.',
                        'A bounded geometric error sum does not construct an infinite-horizon circuit or solve long-history representation size.',
                        'Small grid loss is not mathematically monotone in q for every state or policy.'])
    path=Path(__file__).with_suffix('.json')
    path.write_text(json.dumps(encode(result),indent=2,allow_nan=False)+'\n')
    print(json.dumps(encode(dict(output=str(path),cases=len(results),
        nonzero=result['nonzero_regret_cases'],lipschitz_checks=pair_checks,positive_example=bad)),allow_nan=False))


if __name__=='__main__':
    main()
