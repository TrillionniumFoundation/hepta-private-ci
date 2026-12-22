"""Development-only paired variance planning; no new-world draw or evaluation."""
from collections import defaultdict
from fractions import Fraction as F
from statistics import NormalDist
import math
import time
import numpy as np
import common as c
from audit_summary import cvar


def payment(row):
    return {F(x['payoff']): F(x['mass']) for x in row['payoff']}


def threshold(pmfs):
    mixture = defaultdict(F)
    for pmf in pmfs:
        for value, mass in pmf.items():
            mixture[value] += mass/F(len(pmfs))
    remain = F(1, 20)
    for reward, mass in sorted(mixture.items()):
        remain -= min(remain, mass)
        if not remain:
            eta = -reward
            break
    scores = [eta+20*sum((mass*max(-reward-eta, F(0))
                         for reward, mass in pmf.items()), F(0)) for pmf in pmfs]
    risk = cvar(mixture)
    assert sum(scores, F(0))/len(scores) == risk
    below = sum((mass for reward, mass in mixture.items() if -reward < eta), F(0))
    at_or_below = sum((mass for reward, mass in mixture.items() if -reward <= eta), F(0))
    return scores, dict(eta_exact=str(eta), loss_CVaR95=float(risk),
                        loss_CDF_below_eta=float(below), loss_CDF_at_eta=float(at_or_below),
                        strict_quantile_atom=below < F(95, 100) < at_or_below)


def main():
    wall, cpu = time.monotonic(), time.process_time()
    selection = c.load(c.HERE/'SELECTED.json')['selections']
    primary = selection['anchor_occupancy']['candidate']
    adam = selection['adam_anchor_occupancy']['candidate']
    paths = sorted((c.HERE/'audit_v1/worlds').glob('*.json.gz'))
    identities = {str(p.relative_to(c.HERE)): c.pin(p.read_bytes()) for p in paths}
    c.save(c.HERE/'DESIGN_INPUTS.json', dict(files=identities,
        selected=c.pin((c.HERE/'SELECTED.json').read_bytes()),
        source=c.pin((c.HERE/'design_confirmation.py').read_bytes()),
        frozen_candidate_selection_unchanged=True, fresh_worlds=0))
    rows = [c.load(p) for p in paths]
    rows = [row for row in rows if row['split'] in ('iid', 'ood')]
    assert len(rows) == 144 and all(sum(r['split'] == s for r in rows) == 72 for s in ('iid', 'ood'))
    z = NormalDist().inv_cdf(1-.05/(2*8))
    result = dict(schema='hepta.root-policy-edit.confirmation-design.v1',
        target='equal mixture of original IID/OOD PCG64-seed proposal laws, conditional on frozen history exclusion',
        development_worlds=144, iid=72, ood=72, new_worlds=0,
        variance_is_development_plugin_not_population_guarantee=True,
        planning_is_after_development_selection=True,
        simultaneous_interval_family_size=8, family_alpha=.05, normal_planning_quantile=z,
        mean_halfwidth_design_goal=.006, assumed_mean_effect_for_power=.01,
        confirmatory_population_superiority_claim_requires_declared_uncertainty=True,
        chosen_total_sample=1024, maximum_sample=1024, samples_per_domain=512,
        optional_stopping=False, contrasts={})
    for law in ('learned', 'independent'):
        arms = (primary, adam, 'e6')
        risks, etas = {}, {}
        for arm in arms:
            risks[arm], etas[arm] = threshold([payment(row['laws'][law][arm]) for row in rows])
        for baseline in ('e6', adam):
            data = np.array([[float(F(row['laws'][law][primary]['value'])-F(row['laws'][law][baseline]['value'])),
                              float(risks[primary][i]-risks[baseline][i]),
                              float(F(row['laws'][law][primary]['calls'])-F(row['laws'][law][baseline]['calls']))]
                             for i, row in enumerate(rows)])
            strata = {s: data[[i for i, row in enumerate(rows) if row['split'] == s]]
                      for s in ('iid', 'ood')}
            covs = {s: np.cov(x, rowvar=False, ddof=1) for s, x in strata.items()}
            effective = (covs['iid']+covs['ood'])/2
            means = data.mean(axis=0)
            plans = {}
            for n in (512, 1024):
                se = np.sqrt(np.maximum(np.diag(effective), 0)/n)
                plans[str(n)] = dict(per_domain=n//2, standard_errors=se.tolist(),
                    simultaneous_normal_halfwidths=(z*se).tolist(),
                    assumed_0_01_mean_effect_power=NormalDist().cdf(.01/se[0]-z),
                    development_mean_plugin_power=NormalDist().cdf(means[0]/se[0]-z))
            key = law+'/'+('primary_minus_e6' if baseline == 'e6' else 'primary_minus_adam')
            result['contrasts'][key] = dict(order=['Delta mean utility', 'Delta CVaR95 loss', 'Delta inclusive calls'],
                means=means.tolist(), strata={s: dict(n=len(x), means=x.mean(axis=0).tolist(),
                    covariance=covs[s].tolist()) for s, x in strata.items()},
                effective_covariance=effective.tolist(), planning=plans,
                required_n_for_mean_halfwidth_0_006=math.ceil(z*z*effective[0, 0]/.006**2),
                risk_influence_thresholds={'primary': etas[primary], 'baseline': etas[baseline]},
                risk_variance_scope='fixed development-optimal eta influence approximation; atoms/threshold movement audited separately')
    audit = c.load(c.HERE/'audit_v1/RESULT.json')
    result['cost_projection'] = {str(n): dict(
        full_paired_PMF_CPU_seconds=audit['CPU_seconds']*n/177,
        generation_CPU_seconds_from_prior_generation_only=51.719026862999996*n/64,
        generation_wall_seconds_from_prior_generation_only=92.991472402*n/64,
        generated_graph_storage_MiB_estimate=2.3*n/64,
        excludes_new_Actor_forward_and_statistical_analysis=True) for n in (512, 1024)}
    result.update(CPU_seconds=time.process_time()-cpu, wall_seconds=time.monotonic()-wall)
    c.save(c.HERE/'CONFIRMATION_DESIGN.json', result)
    print(dict(chosen_total_sample=1024, new_worlds=0, CPU_seconds=result['CPU_seconds']))


if __name__ == '__main__':
    main()
