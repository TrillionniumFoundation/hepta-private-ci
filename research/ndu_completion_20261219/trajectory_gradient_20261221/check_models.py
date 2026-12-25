"""Exact finite checks with independent integrated objectives and negative controls."""
from fractions import Fraction as Q
from itertools import product
from finite_models import (add, batch_rows, cancellation_rows, coupled_rows, dot,
                           integrated, mean, scale, stencil, surrogate_derivative)

PLAN = dict(coupled_cells=27, coupled_leaves=216, surrogate_coordinates=432,
            constant_baseline_comparisons=189, cancellation_cases=5,
            batch_settings=20, ordered_batches=150, loo_settings=15, zero_score_comparisons=5)


class Checks:
    def __init__(self):
        self.assertions = 0
        self.scope = 'startup'

    def need(self, condition, message):
        self.assertions += 1
        if not condition:
            raise ValueError(f'{self.scope}: {message}')


def expectation(rows, function):
    values = [dict(prob=r['prob'], result=function(r)) for r in rows]
    return mean(values, 'result')


def moments(rows, baseline):
    avg = expectation(rows, lambda r: add(r['path'], scale(r['value']-baseline, r['score'])))
    second = expectation(rows, lambda r: dot(add(r['path'], scale(r['value']-baseline, r['score'])),
                                            add(r['path'], scale(r['value']-baseline, r['score']))))
    return dict(mean=avg, second=second, variance=second-dot(avg, avg))


def coupled(check, write):
    count, leaf_count, derivatives, baseline_count = 0, 0, 0, 0
    for theta, phi, fee in product((Q(1, 4), Q(1, 2), Q(3, 4)),
                                   (Q(1, 4), Q(1, 2), Q(3, 4)), (Q(0), Q(1, 32), Q(1, 16))):
        check.scope = f'coupled {theta} {phi} {fee}'
        rows = coupled_rows(theta, phi, fee)
        value, gradient = integrated(theta, phi, fee)
        check.need(sum(r['prob'] for r in rows) == 1, 'Total probability')
        check.need(mean(rows, 'score') == (0, 0), 'Zero total score')
        check.need(mean(rows, 'value') == value, 'Independent integrated value')
        check.need(mean(rows, 'gradient') == gradient, 'Independent integrated gradient')
        check.need(stencil(lambda t: integrated(t, phi, fee)[0], theta) == gradient[0]
                   and stencil(lambda p: integrated(theta, p, fee)[0], phi) == gradient[1], 'Exact objective polynomial derivative')
        for r in rows:
            check.need(0 < r['prob'] < 1 and 0 < r['rho'] < 1 and 0 <= r['quality'] <= 1, 'Finite legal model domain')
            direct = tuple(surrogate_derivative(theta, phi, fee, r, value, k) for k in (0, 1))
            expected = add(r['path'], scale(r['value']-value, r['score']))
            check.need(direct == expected, 'Frozen-coefficient ratio surrogate derivative')
            r['surrogate_gradient'] = direct
            derivatives += 2
        for e, token in product((0, 1), repeat=2):
            local = [r for r in rows if (r['e'], r['token']) == (e, token)]
            check.need(expectation(local, lambda r: r['actor_score']) == (0, 0), 'Conditional actor score')
        predicted = expectation(rows, lambda r: add(r['path'], add(
            scale(r['value']-Q(r['e'], 9)-theta/7, r['token_score']),
            scale(r['value']-r['payload']/5-Q(r['token'], 7), r['actor_score']))))
        check.need(predicted == gradient, 'Predictable baselines')
        delta = theta/3-2*fee
        lost_actor = (delta*theta/2, Q(0))
        lost_token = (Q(3, 8)+delta*(2*theta-Q(7, 8))/8, Q(0))
        no_actor = expectation(rows, lambda r: add(r['path'], scale(r['value'],
            (r['token_score'][0], r['actor_score'][1]))))
        no_token = expectation(rows, lambda r: add(r['path'], scale(r['value'], r['actor_score'])))
        no_path = expectation(rows, lambda r: scale(r['value'], r['score']))
        wrong_baseline = expectation(rows, lambda r: add(r['gradient'], scale(-r['token'], r['token_score'])))
        check.need(add(no_actor, lost_actor) == gradient and no_actor != gradient, 'Missing theta actor-state negative control')
        check.need(add(no_token, lost_token) == gradient and no_token != gradient, 'Missing token-score negative control')
        check.need(add(no_path, mean(rows, 'path')) == gradient and no_path != gradient, 'Missing pathwise negative control')
        check.need(add(wrong_baseline, (Q(1), Q(0))) == gradient, 'Current-token baseline bias')
        denominator = expectation(rows, lambda r: dot(r['score'], r['score']))
        numerator = expectation(rows, lambda r: dot(r['gradient'], r['score']))
        check.need(denominator > 0, 'Nondegenerate joint score')
        optimum = numerator/denominator
        best, comparisons = moments(rows, optimum), []
        for b in (Q(0), value, optimum, optimum-Q(1, 2), optimum+Q(1, 2), optimum-1, optimum+1):
            m = moments(rows, b)
            check.need(m['mean'] == gradient and m['variance'] >= 0, 'Baseline mean/variance')
            check.need(m['variance']-best['variance'] == denominator*(b-optimum)**2, 'Joint optimal baseline square identity')
            comparisons.append(dict(baseline=b, **m))
            baseline_count += 1
        write(dict(kind='coupled', theta=theta, phi=phi, fee=fee, value=value, gradient=gradient,
                   optimum=optimum, denominator=denominator, baselines=comparisons, leaves=rows,
                   missing_actor=no_actor, missing_token=no_token, missing_path=no_path,
                   invalid_current_token_baseline=wrong_baseline, predictable=predicted))
        count, leaf_count = count+1, leaf_count+len(rows)
    return dict(coupled_cells=count, coupled_leaves=leaf_count,
                surrogate_coordinates=derivatives, constant_baseline_comparisons=baseline_count)


def cancellation(check, write):
    count = 0
    for cost in (Q(0), Q(1, 8), Q(1, 4), Q(3, 8), Q(1, 2)):
        check.scope = f'cancellation {cost}'
        rows = cancellation_rows(cost)
        for r in rows:
            r['gradient'] = add(r['path'], scale(r['value'], r['score']))
        denominator = expectation(rows, lambda r: dot(r['score'], r['score']))
        optimum = expectation(rows, lambda r: dot(r['gradient'], r['score']))/denominator
        zero, value, best = moments(rows, Q(0)), moments(rows, Q(1, 2)-cost), moments(rows, optimum)
        check.need(mean(rows, 'score') == (0,) and mean(rows, 'gradient') == (0,), 'True derivative at theta=1/2')
        check.need(optimum == -cost and denominator == 4, 'Optimal joint cancellation baseline')
        check.need((zero['variance'], value['variance'], best['variance']) == (4*cost**2, 1, 0), 'Exact variance counterexample')
        check.need(value['variance'] > zero['variance'] if cost < Q(1, 2) else value['variance'] == zero['variance'], 'Strict worsening range')
        write(dict(kind='cancellation', cost=cost, optimum=optimum, leaves=rows,
                   no_baseline=zero, value_baseline=value, optimal_baseline=best))
        count += 1
    fixed = [dict(prob=Q(1), value=Q(1, 3), path=(Q(1), Q(2)), score=(Q(0), Q(0)))]
    check.scope = 'zero score deterministic model'
    check.need(expectation(fixed, lambda r: dot(r['score'], r['score'])) == 0, 'Zero denominator')
    results = []
    for b in (Q(0), Q(1, 3), Q(-1), Q(1), Q(2)):
        result = moments(fixed, b)
        check.need(result == dict(mean=(Q(1), Q(2)), second=Q(5), variance=Q(0)), 'Baseline has no effect when score is zero')
        results.append(dict(baseline=b, **result))
    write(dict(kind='zero_score', leaves=fixed, comparisons=results))
    return dict(cancellation_cases=count, zero_score_comparisons=len(results))


def batches(check, write):
    settings, total, loo_settings = 0, 0, 0
    for theta, n in product((Q(1, 4), Q(1, 3), Q(1, 2), Q(2, 3), Q(3, 4)), (1, 2, 3, 4)):
        check.scope = f'batch {theta} {n}'
        rows = batch_rows(theta, n)
        true_gradient, path_mean, score_mean = 4*theta-2, 2*theta-1, 2*theta-1
        check.need(sum(r['prob'] for r in rows) == 1 and len(rows) == 2**n, 'Ordered IID batch law')
        self_mean = mean(rows, 'self_including')
        check.need(mean(rows, 'path') == path_mean, 'Pathwise part unaffected')
        check.need(self_mean == path_mean+Q(n-1, n)*score_mean == true_gradient-score_mean/n, 'Exact self-including bias')
        loo_mean = None
        if n > 1:
            loo_mean = mean(rows, 'loo')
            check.need(loo_mean == true_gradient and all(r['loo'] == r['corrected_score'] for r in rows), 'LOO equals correction of score alone')
            wrong = mean(rows, 'incorrectly_scaled_all')
            check.need(wrong == Q(n, n-1)*path_mean+score_mean, 'Wrong whole-gradient correction formula')
            check.need(wrong != true_gradient if theta != Q(1, 2) else wrong == true_gradient, 'Nonzero pathwise correction error')
            loo_settings += 1
        else:
            check.need(all(r['loo'] is None for r in rows), 'No n=1 LOO')
        if theta == Q(1, 3) and n == 2:
            expected = [(Q(1, 9), Q(1), Q(1)), (Q(2, 9), -Q(3, 8), -Q(3, 4)),
                        (Q(2, 9), -Q(3, 8), -Q(3, 4)), (Q(4, 9), Q(-1), Q(-1))]
            check.need([(r['prob'], r['self_including'], r['loo']) for r in rows] == expected, 'Four explicit counterexample batches')
            check.need(self_mean == -Q(1, 2) and loo_mean == -Q(2, 3)
                       and mean(rows, 'incorrectly_scaled_all') == -1, 'Counterexample expectations')
        write(dict(kind='batch', theta=theta, n=n, gradient=true_gradient, self_mean=self_mean,
                   loo_mean=loo_mean, ordered_batches=rows))
        settings, total = settings+1, total+len(rows)
    return dict(batch_settings=settings, ordered_batches=total, loo_settings=loo_settings)
