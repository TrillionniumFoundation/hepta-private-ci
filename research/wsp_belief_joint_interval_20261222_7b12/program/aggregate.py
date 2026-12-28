"""Pooled outcome CVaR is evaluated on mixtures, never averaged world CVaRs."""
from fractions import Fraction as F
import gzip
from experiment_base import ARMS, canonical, save
from directed_mixture_512 import envelopes, compare


def linear_bounds(values):
    scale = 1<<128
    low,high = 0,0
    for text in values:
        value = F(text)*scale
        low += value.numerator//value.denominator
        high += -((-value.numerator)//value.denominator)
    return [str(F(low,scale*len(values))),str(F(high,scale*len(values)))]


def aggregate(results,out):
    group_specs = [('all',lambda r:True),('iid',lambda r:r['split']=='iid'),('ood',lambda r:r['split']=='ood')]
    group_specs += [(f'group_{i}',lambda r,i=i:r['block']==i) for i in range(4)]
    summary = {'groups':{},'confirmation_worlds':len(results),'arms':list(ARMS),
        'production_NDU_claimed':False,'automatic_promotion':False,
        'quality_objective':'expected terminal return minus public path fees; pooled loss CVaR95 reported separately',
        'conditional_risk_utility':'mixture_mean - kappa * mixture_loss_CVaR95; kappa in {0,.25,1,4}; physical compute unpriced',
        'brier':'root expected binary Brier, separate from return and risk utility',
        'main_comparison':['lp49','adam49'],'guard_arms_are_controllers_not_pure_weight_edits':True}
    cohort = []
    for law in ('learned','independent'):
        summary['groups'][law] = {}
        for group,select in group_specs:
            subset = [r for r in results if select(r)]
            identities = [r['world_id'] for r in subset]
            pooled = {}
            for name in ARMS:
                records = [r['laws'][law]['arms'][name] for r in subset]
                pooled[name] = envelopes([r['payoff'] for r in records],identities)
                pooled[name]['linear_means'] = {field:linear_bounds([r[field] for r in records])
                    for field in ('calls','fees','completion','brier')}
                pooled[name]['worst_payoff'] = str(min(F(r['worst_payoff']) for r in records))
                gains = [(F(r['laws'][law]['arms'][name]['mean'])-F(r['laws'][law]['arms']['parent']['mean']),r['world_id']) for r in subset]
                worst = min(gains)
                pooled[name]['worst_world_mean_gain'] = {'value':str(worst[0]),'world_id':worst[1]}
            for name in ARMS:
                pooled[name]['vs_parent'] = compare(pooled[name],pooled['parent'])
            pooled['lp49']['vs_adam49'] = compare(pooled['lp49'],pooled['adam49'])
            covs = [r['laws'][law]['coverage'] for r in subset]
            summary['groups'][law][group] = {'arms':pooled,'coverage':{
                key:sum(r[key] for r in covs) for key in ('all_states','covered_all_states',
                    'parent_structural_states','covered_parent_structural_states')}}
            summary['groups'][law][group]['coverage']['maximum_abs_bank_posterior_difference'] = max(
                r['maximum_abs_bank_posterior_difference'] for r in covs)
        for r in results:
            baseline = r['laws'][law]['arms']['parent']
            for name in ARMS:
                if name=='parent': continue
                candidate = r['laws'][law]['arms'][name]
                cohort.append(dict(world_id=r['world_id'],block_id=r['world_id'],reporting_group=r['block'],
                    law=law,split=r['split'],arm=name,baseline_valid=baseline['valid'],candidate_valid=candidate['valid'],
                    baseline_return=float(F(baseline['mean'])),candidate_return=float(F(candidate['mean'])),
                    baseline_cvar95=float(F(baseline['cvar95'])),candidate_cvar95=float(F(candidate['cvar95'])),
                    baseline_brier=float(F(baseline['brier'])),candidate_brier=float(F(candidate['brier'])),
                    value_is_return_component_not_full_nonlinear_NDU=True))
    save(out/'cohort_rows.jsonl.gz',gzip.compress(('\n'.join(canonical(r) for r in cohort)+'\n').encode(),mtime=0))
    save(out/'quality_summary.json',summary)
    return summary
