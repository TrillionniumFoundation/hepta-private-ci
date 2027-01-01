"""Exact development mixture tails and paired descriptive comparisons."""
from fractions import Fraction as F
import common as c
import root_eval as re


def cvar(payoff):
    assert sum(payoff.values(), F(0)) == 1 and all(v >= 0 for v in payoff.values())
    remain, total = F(1, 20), F(0)
    for reward, mass in sorted(payoff.items()):
        take = min(remain, mass)
        total -= reward*take
        remain -= take
        if not remain:
            assert abs(total.numerator).bit_length() <= 500000
            assert total.denominator.bit_length() <= 500000
            return total*20
    raise ArithmeticError('incomplete mixture tail')


def scalar(value):
    return dict(exact=str(value), display=float(value))


def summarize(rows, mixtures, selection, out):
    laws = ('learned', 'independent')
    arms = list(rows[0]['laws']['learned'])
    pooled = {law: {arm: cvar(mixtures[law][arm]) for arm in arms} for law in laws}
    adam = selection['selections']['adam_anchor_occupancy']['candidate']
    output, exact = {}, {}
    for law in laws:
        output[law], exact[law] = {}, {}
        for arm in arms:
            values = [row['laws'][law][arm] for row in rows]
            own_risks = [F(x['cvar95']) for x in values]
            mean_risk = sum(own_risks, F(0))/len(rows)
            assert pooled[law][arm] >= mean_risk, 'mixture CVaR dominates mean conditional CVaR'
            item = dict(pooled_CVaR95=re.record_mean([pooled[law][arm]]),
                        mean_per_world_CVaR95=re.record_mean(own_risks),
                        comparisons={})
            exact[law][arm] = dict(pooled_CVaR95=str(pooled[law][arm]),
                                   mean_per_world_CVaR95=str(mean_risk))
            for base in dict.fromkeys(('e6', 'r3', adam)):
                old = [row['laws'][law][base] for row in rows]
                diff = {key: [F(a[key])-F(b[key]) for a, b in zip(values, old)]
                        for key in ('value', 'calls', 'cvar95')}
                risk_delta = pooled[law][arm]-pooled[law][base]
                item['comparisons'][base] = dict(
                    mean_gain=re.record_mean(diff['value']),
                    mean_calls_delta=re.record_mean(diff['calls']),
                    mean_per_world_CVaR95_delta=re.record_mean(diff['cvar95']),
                    pooled_CVaR95_delta=re.record_mean([risk_delta]),
                    positive_roots=sum(x > 0 for x in diff['value']),
                    negative_roots=sum(x < 0 for x in diff['value']),
                    zero_roots=sum(x == 0 for x in diff['value']),
                    worst_root_gain=scalar(min(diff['value'])),
                    worst_root_loss=scalar(max(F(0), -min(diff['value']))),
                    maximum_per_world_CVaR95_increase=scalar(max(diff['cvar95'])),
                    roots_with_CVaR95_increase=sum(x > 0 for x in diff['cvar95']))
            item['root_gates_both_baselines'] = sum(
                F(row['laws'][law][arm]['value']) >= max(F(row['laws'][law][b]['value'])
                    for b in ('e6', 'r3')) for row in rows)
            item['first_divergence'] = {
                key: re.record_mean([F(x[key]) for x in values])
                for key in ('terminal_first', 'continuation_first', 'first_mass',
                            'terminal_advantage', 'continuation_advantage')}
            output[law][arm] = item
    c.save(out/'EXACT_POOLED_RISK.json.gz', exact)
    primary = selection['selections']['anchor_occupancy']['candidate']
    return dict(laws=output,
                primary_both_laws_positive_mean_vs_e6=all(F(output[law][primary][
                    'comparisons']['e6']['mean_gain']['lower_exact']) > 0 for law in laws),
                candidate_reselection=False, confirmation_worlds=0,
                NDU_scope='fixed development177; Delta mean - gamma Delta pooled CVaR95 - c Delta calls',
                production_risk_and_cost_binding_available=False,
                production_adoption=False)
