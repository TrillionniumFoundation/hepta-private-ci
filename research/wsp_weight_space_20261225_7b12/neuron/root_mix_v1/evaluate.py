"""One exact finite-family solve and a separately computed selected PMF check."""
from fractions import Fraction as F
import struct
import core
import codec
from qualification import merge,independent_stats
from io_helpers import persist

def actual(data,protocol,folder,result,phase):
    labels=('learned_exact','archived_independent');models=[]
    for law in labels:
        parent,left,right=[data[law+'_'+x+'.bin'] for x in ('e6','safe','global')]
        m=core.law_model(parent,left,right);models.append(m)
        assert parent[1]==right[1]==7 and left[1]==1
        assert m['global']['CVaR']>m['parent']['CVaR']
        assert core.gates(m,F(0))['all_four'] and len(m['lines'])<=4
    phase('real_exact_interval_optimization',[0,1])
    solved=core.solve(models,1<<48)
    result['real_optimization_invocation_bound']=[1,1]
    k=solved['grid_optimum_integer'];t=F(k,1<<48)
    raw=struct.pack('<d',float(k));assert int(struct.unpack('<d',raw)[0])==k
    parameter=persist(folder/'MIX_Q48.f64le',raw,binary=True)
    result['control_parameter_artifacts_completed']=1
    candidate={'schema':'hepta-root-mixture-control-parameter-v1','integer_k':k,'scale_bits':48,
        'one_draw_per_root':True,'policy_hashes':protocol['policy_hashes'],'parameter':parameter,
        'parent_k':0,'rollback_parent':'support_safe, not E6','same_parameter_under_both_laws':True}
    result['candidate']=persist(folder/'CANDIDATE.private.json',candidate)
    certificate=[]
    for entry in solved['segments']:
        row={'eta_indices':entry['eta_indices'],'feasible':entry['bounds'] is not None}
        if row['feasible']:
            row['bounds_fraction_hex']=[codec.fraction_bytes(x).hex() for x in entry['bounds']]
            row['grid_endpoints']=entry['grid_endpoints']
        certificate.append(row)
    result['interval_certificate']=persist(folder/'INTERVAL_CERTIFICATE.private.json',certificate)
    phase('selected_joint_distribution_validation',[1,1])
    outcome={}
    for law,m in zip(labels,models):
        left,right=data[law+'_safe.bin'],data[law+'_global.bin']
        pm=merge(left,right,t);calls=(1-t)*left[1]+t*right[1]
        result['joint_distribution_constructions_completed']=result.get('joint_distribution_constructions_completed',0)+1
        values=independent_stats(pm,calls)
        assert values==core.evaluate(m,t) and core.gates(m,t)['all_four']
        continuum=core.evaluate(m,solved['continuous_optimum'])
        outcome[law]={'parent':{x:codec.record(y) for x,y in m['parent'].items()},
            'safe':{x:codec.record(y) for x,y in m['safe'].items()},
            'global':{x:codec.record(y) for x,y in m['global'].items()},
            'selected':{x:codec.record(y) for x,y in values.items()},
            'continuous_optimum':{x:codec.record(y) for x,y in continuum.items()},
            'deltas_vs_E6':{x:codec.record(values[x]-m['parent'][x]) for x in values},
            'deltas_vs_safe':{x:codec.record(values[x]-m['safe'][x]) for x in values},
            'risk_budget_slack':codec.record(m['parent']['CVaR']-values['CVaR']),
            'gates':core.gates(m,t),'mixture_atoms':len(pm)}
    result.update(completed=True,phase='completed',metrics=outcome,
        nonzero_edit_from_safe=k!=0,probability_display=round(float(t),12),
        exact_probability_sha256=codec.sha(codec.fraction_bytes(t)),
        continuum_probability_display=round(float(solved['continuous_optimum']),12),
        threshold_pair_intersections=len(solved['segments']),
        feasible_threshold_pairs=len(solved['segments'])-solved['infeasible_segments'],
        unique_continuous_endpoints=len(solved['continuous_points']),
        unique_Q48_endpoints=len(solved['grid_points']),
        continuous_minus_Q48_primary_J=codec.record(core.evaluate(models[0],solved['continuous_optimum'])['J']-core.evaluate(models[0],t)['J']),
        new_joint_distribution_constructions=2,new_f64_control_parameter_artifacts=1,
        optimum_scope='all common Q48 root mixtures of two fixed policies under both known laws three budgets; learned J objective',
        not_full_CVaR_policy_optimum=True,not_original_deterministic_Actor_class=True)
