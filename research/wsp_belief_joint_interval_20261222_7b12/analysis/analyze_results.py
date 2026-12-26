"""Verify every completed world/arm and emit bounded public metrics."""
import argparse
from fractions import Fraction as F
import gzip
import hashlib
import json
from pathlib import Path
from exact_fit_bound import analyze as exact_bound

ARMS=('parent','old49','old_gradient49','lp49','adam49','brier_only','stopping_only',
      'joint_no_sign','joint','joint_gradient','unknown_joint','analytic_joint')

def midpoint(values):
    return float((F(values[0])+F(values[1]))/2)

def verify_record(record):
    atoms=[(F(r['payoff']),F(r['mass'])) for r in record['payoff']]
    assert len({r for r,p in atoms})==len(atoms) and all(p>0 for r,p in atoms)
    assert sum(p for r,p in atoms)==1
    assert sum(r*p for r,p in atoms)==F(record['mean'])
    remaining,risk=F(1,20),F(0)
    for reward,probability in sorted(atoms):
        take=min(remaining,probability); risk-=20*take*reward; remaining-=take
        if remaining==0: break
    assert remaining==0 and risk==F(record['cvar95'])
    assert min(r for r,p in atoms)==F(record['worst_payoff'])

def analyze(evidence,destination):
    source=evidence/'summary.json'; summary=json.loads(source.read_bytes())
    assert summary['status']=='completed'
    worlds=[json.loads(gzip.decompress(p.read_bytes())) for p in (evidence/'confirmation').rglob('world_result.json.gz')]
    worlds.sort(key=lambda r:r['world_index'])
    assert [r['world_index'] for r in worlds]==list(range(128))
    assert len({r['world_id'] for r in worlds})==128
    equality={law:{arm:0 for arm in ARMS} for law in ('learned','independent')}
    metrics=[]
    for world in worlds:
        assert set(world['laws'])=={'learned','independent'}
        for law,data in world['laws'].items():
            assert set(data['arms'])==set(ARMS)
            for arm,record in data['arms'].items():
                verify_record(record); base=data['arms']['parent']
                equal=record['payoff']==base['payoff']; equality[law][arm]+=int(equal)
                metrics.append({'world_id':world['world_id'],'world_index':world['world_index'],
                    'reporting_group':world['block'],'split':world['split'],'law':law,'arm':arm,
                    **{k:float(F(record[k])) for k in ('mean','cvar95','calls','fees','completion','brier')},
                    'mean_delta':float(F(record['mean'])-F(base['mean'])),
                    'cvar95_delta':float(F(record['cvar95'])-F(base['cvar95'])),
                    'first_hit_probability':float(F(record['first_hit_vs_parent'])),
                    'payoff_distribution_identical_to_parent':equal})
    finish(evidence,destination,source,summary,metrics,equality)

def finish(evidence,destination,source,summary,world_metrics,equality):
    table=[]
    for law,groups in summary['quality']['groups'].items():
        for group,data in groups.items():
            for arm,record in data['arms'].items():
                comparison=record['vs_parent']
                utility=next(r for r in comparison['fixed_risk_utility_grid'] if r['kappa']=='1')
                table.append({'law':law,'group':group,'arm':arm,
                    'implementation':'weight_body' if arm in ARMS[:5] else 'online_controller',
                    'mean':midpoint(record['reward_mean_interval']),'cvar95':midpoint(record['cvar95_interval']),
                    'mean_delta':midpoint(comparison['mean_delta_interval']),
                    'cvar95_delta':midpoint(comparison['cvar95_delta_interval']),
                    'conditional_risk_utility_kappa1_delta':midpoint(utility['gain_interval']),
                    'worst_payoff':float(F(record['worst_payoff'])),
                    'worst_world_mean_gain':float(F(record['worst_world_mean_gain']['value'])),
                    **{k:midpoint(v) for k,v in record['linear_means'].items()},
                    'mean_delta_interval':comparison['mean_delta_interval'],
                    'cvar95_delta_interval':comparison['cvar95_delta_interval']})
    bounds=exact_bound(evidence); destination.mkdir(parents=True,exist_ok=True)
    public={'source_summary_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),
        'complete_worlds':128,'laws':2,'arms':12,'exact_PMF_moment_checks':len(world_metrics),
        'metrics':table,'coverage':{law:{group:data['coverage'] for group,data in groups.items()}
            for law,groups in summary['quality']['groups'].items()},'identical_payoff_worlds':equality,
        'new_weight_contracts':{arm:{k:v for k,v in summary['fit']['arms'][arm].items() if k!='actual_producer_validation'} for arm in ('lp49','adam49')},
        'actual_producer_contracts':{arm:{k:v for k,v in summary['fit']['arms'][arm]['actual_producer_validation'].items() if k!='witnesses'} for arm in ('lp49','adam49')},
        'exact_fit_bounds':{k:v for k,v in bounds.items() if k!='clipped_duals'},'cost':summary['cost'],
        'fit_cost':{k:v for k,v in summary['fit'].items() if k in ('common_constraint_preparation','development_preparation_including_all_forwards','adam','box','states','constraints','float_feasibility_prescreen')},
        'lp_solver_cost':{k:v for k,v in summary['fit']['lp'].items() if k!='inequality_dual_marginals'},
        'production_NDU_claimed':False,'production_changes':0,'no_new_forward_or_fitting_in_this_analysis':True}
    for name,data in [('RESULT_SUMMARY_PUBLIC.json',public),('WORLD_METRICS_PUBLIC.json',world_metrics),('EXACT_FIT_BOUND_PRIVATE.json',bounds)]:
        with (destination/name).open('x') as stream: json.dump(data,stream,sort_keys=True,indent=2); stream.write('\n')
    print(json.dumps({'all_worlds_and_arms_verified':len(world_metrics),
        'overall':[{k:r[k] for k in ('law','arm','mean','cvar95','mean_delta','cvar95_delta','calls','fees','brier')} for r in table if r['group']=='all'],
        'fit':bounds['arms'],'producer_contracts':public['actual_producer_contracts']},indent=2))

if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('evidence',type=Path); parser.add_argument('destination',type=Path)
    args=parser.parse_args(); analyze(args.evidence,args.destination)
