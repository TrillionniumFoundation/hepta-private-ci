"""Complete paired descriptive summaries on development177 only."""
import time
START=time.monotonic()
import argparse,json,resource,signal,sys,traceback
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path
import qp_common_v1 as c
sys.set_int_max_str_digits(0)

def bounds(values):
    scale=10**18;n=len(values)
    lower=sum(x.numerator*scale//x.denominator for x in values)
    upper=sum(-((-x.numerator*scale)//x.denominator) for x in values)
    return dict(lower_exact=str(F(lower,scale*n)),upper_exact=str(F(upper,scale*n)),
        display=sum(map(float,values))/n)

def scalar(x):return dict(exact=str(x),display=float(x))

def tail(mixture):
    assert sum(mixture.values(),F(0))==1 and all(m>=0 for m in mixture.values())
    remain=F(1,20);loss=F(0)
    for reward,mass in sorted(mixture.items()):
        take=min(remain,mass);loss-=reward*take;remain-=take
        if not remain:return loss*20
    raise AssertionError('incomplete pooled PMF')

def main():
    ap=argparse.ArgumentParser();ap.add_argument('protocol');ap.add_argument('sha256');args=ap.parse_args()
    c.limits(90,120);p,np=c.protocol(args.protocol,args.sha256)
    root=Path(p['output_root'])
    result=dict(completed=False,protocol_sha256=args.sha256,new_worlds=0,
        confirmation_worlds_read=0,parameter_updates=0,descriptive_development_only=True)
    try:
        barrier=c.load(root/'EVALUATION_COMPLETE.json')
        assert barrier['worlds']==177 and barrier['all_batches_complete']
        rows=[c.load(root/entry['file'],entry) for entry in barrier['records']]
        assert len(rows)==177 and len({r['name'] for r in rows})==177
        tentative=c.load(root/'TENTATIVE_BARRIER.json')
        target_by_id={x['id']:x for x in tentative['candidates']}
        output={};exact={};candidate_gates={}
        for name,target in target_by_id.items():
            checks=[row['gates'][name] for row in rows]
            designated=[x for x in checks if x['designated_root_checked']]
            assert len(designated)==1
            passed=all(not any(x['bad_counts'].values()) and x['cached_actions_equal'] for x in checks)
            passed=passed and designated[0]['designated_root_matches']
            passed=passed and all(g['root_gain_nonnegative'] and not g['reachable_bad_advantages']
                for x in checks for g in x['exact_law_gates'].values())
            passed=passed and all(g['designated_lower_bound_passed']
                for g in designated[0]['exact_law_gates'].values())
            candidate_gates[name]=dict(full_Actor_all_state_mean_safety=bool(passed),
                designated_root=designated[0],bad_counts={law:sum(x['bad_counts'][law] for x in checks)
                    for law in ('learned','independent')},
                all_cached_actions_equal=all(x['cached_actions_equal'] for x in checks),
                root_gain_negative_count={law:sum(not x['exact_law_gates'][law]['root_gain_nonnegative'] for x in checks)
                    for law in ('learned','independent')})
        for law in ('learned','independent'):
            names=list(rows[0]['laws'][law]);items={};values={};means={};calls={};risks={}
            for name in names:
                values[name]=[r['laws'][law][name] for r in rows]
                means[name]=sum((F(x['value']) for x in values[name]),F(0))/177
                calls[name]=sum((F(x['calls']) for x in values[name]),F(0))/177
                mixture=defaultdict(F)
                for x in values[name]:
                    for atom in x['pmf']:mixture[F(atom['payoff'])]+=F(atom['mass'])/177
                risks[name]=tail(mixture)
            exact[law]={name:dict(mean=str(means[name]),calls=str(calls[name]),pooled_CVaR95_loss=str(risks[name])) for name in names}
            for name in names:
                vals=values[name];comparisons={}
                for base in p['comparison_baselines']+(['C_independent'] if law=='independent' else []):
                    before=values[base]
                    changes={key:[F(x[key])-F(y[key]) for x,y in zip(vals,before)] for key in ('value','calls','cvar95')}
                    comparison=dict(mean_delta=bounds(changes['value']),calls_delta=bounds(changes['calls']),
                        pooled_CVaR95_loss_delta=scalar(risks[name]-risks[base]),
                        mean_per_world_CVaR95_loss_delta=bounds(changes['cvar95']),
                        positive_roots=sum(x>0 for x in changes['value']),negative_roots=sum(x<0 for x in changes['value']),
                        zero_roots=sum(x==0 for x in changes['value']),
                        worst_root_delta=scalar(min(changes['value'])),
                        roots_with_per_world_CVaR95_increase=sum(x>0 for x in changes['cvar95']),
                        maximum_per_world_CVaR95_increase=scalar(max(changes['cvar95'])),
                        NDU_delta=dict(mean=str(means[name]-means[base]),risk=str(risks[name]-risks[base]),calls=str(calls[name]-calls[base]),
                            formula='Delta mean - gamma*Delta pooled loss CVaR95 - c*Delta calls; gamma,c>=0'))
                    comparisons[base]=comparison
                items[name]=dict(mean=bounds([F(x['value']) for x in vals]),calls=bounds([F(x['calls']) for x in vals]),
                    pooled_CVaR95_loss=scalar(risks[name]),comparisons=comparisons,
                    first_divergence={key:bounds([F(x[key]) for x in vals]) for key in ('terminal_first','continuation_first','first_mass')})
            output[law]=items
        eligible=[]
        for name,gate in candidate_gates.items():
            safe=gate['full_Actor_all_state_mean_safety']
            gate['both_laws_pooled_risk_and_calls_nonincrease_vs_E6']=all(
                F(exact[law][name]['pooled_CVaR95_loss'])<=F(exact[law]['e6']['pooled_CVaR95_loss'])
                and F(exact[law][name]['calls'])<=F(exact[law]['e6']['calls'])
                for law in ('learned','independent'))
            gate['both_laws_positive_mean_vs_E6']=all(F(exact[law][name]['mean'])>F(exact[law]['e6']['mean'])
                for law in ('learned','independent'))
            if safe and gate['both_laws_pooled_risk_and_calls_nonincrease_vs_E6'] and gate['both_laws_positive_mean_vs_E6']:
                eligible.append(name)
        def rank(name):
            gain=min(F(exact[law][name]['mean'])-F(exact[law]['e6']['mean']) for law in ('learned','independent'))
            return (-gain,F(target_by_id[name]['norm_squared_exact']),name)
        choice=min(eligible,key=rank) if eligible else None
        exact_entry=c.save(root,'EXACT_POOLED_AND_MEANS.json.gz',exact)
        summary_entry=c.save(root,'ALL_DESCRIPTIVE_COMPARISONS.json.gz',output)
        result.update(completed=True,candidate_count=len(target_by_id),candidate_gates=candidate_gates,
            full_Actor_qualified=[name for name,g in candidate_gates.items() if g['full_Actor_all_state_mean_safety']],
            eligible_for_later_new_confirmation=eligible,development_selected=choice,
            selection_rule=p['selection_rule'],comparisons=summary_entry,exact_quantities=exact_entry,
            BP_information_boundary='Prior real Adam used own-law targets; this QP uses both-law exact safety information. Comparison is not information-matched.',
            production_adoption=False,confirmation_claim=False,
            C_capacity_boundary='C_own and C_independent are graph planners, not 147-parameter peers or NDU-global-optimality certificates')
    except BaseException as error:result.update(error=repr(error),traceback=traceback.format_exc())
    finally:
        signal.alarm(0);result.update(CPU_seconds=time.process_time(),wall_seconds=time.monotonic()-START,
            peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        c.save(root,'STATISTICS_RESULT.json',result)
        print(c.encoded({k:result[k] for k in ('completed','CPU_seconds','wall_seconds')}).decode(),end='',flush=True)
    return 0 if result['completed'] else 1

if __name__=='__main__':raise SystemExit(main())

