"""Finite-census effects and the original independent-cluster admission check."""
from pathlib import Path
from fractions import Fraction as F
import json,sys,importlib.util,hashlib
from family import NAMES,canonical,sha,require
from compile_one import freeze

ARMS=['00','01','10','11']
PROTO='877b89eeada32f4086a130d9e6616ae7b6e32937'


def load(path):
    b=path.read_bytes()
    require(hashlib.sha1(b'blob %d\0'%len(b)+b).hexdigest()==PROTO,'original admission API')
    spec=importlib.util.spec_from_file_location('original_check',path)
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def summarize(vals):
    v=sum(vals)/len(vals)
    loo=[(sum(vals)-t)/(len(vals)-1) for t in vals]
    return dict(mean=float(v),mean_exact=str(v),omit=[float(min(loo)),float(max(loo))],
                helps=sum(x>0 for x in vals),harms=sum(x<0 for x in vals),unchanged=sum(x==0 for x in vals))


def report(children,results,original):
    api=load(original)
    dev={k:json.loads((children/k/'development.json').read_bytes()) for k in ARMS}
    measured={k:json.loads((results/('evaluation_'+k+'.json')).read_bytes()) for k in ARMS}
    spec=dict(quality_lower=0,quality_upper=1,costs={'mac':{'weight':'1/10000000000000000','cap':10**12}})
    objects={}
    for k in ARMS:
        d,r=dev[k],measured[k]
        require(r['sample']==measured['00']['sample'] and r['windows']==357,'matching population')
        require(r['program_sha256']==d['program_sha256'] and d['data_sha256']==dev['00']['data_sha256'],'same dev')
        require(r['development_mac']==d['dense_mac'] and r['arm']==k,'accounting')
        require(r['outcomes']['reset']==measured[k[0]+'0']['outcomes']['normal'],'same reset')
        for stage in (children,results):
            t=json.loads((stage/('timing_'+k+'.json')).read_bytes())
            require(not t['exit'] and not t['timeout'] and t['elapsed']<=900,'cost cap')
        objects[k]=dict(measured_mac=r['dense_mac'],build_mac=d['dense_mac'],arm=k,
                        changed=r['changed'],mse=r['outcomes']['normal']['mse'])
    request=dict(schema='hepta.improver-factorial.fixed-family.v1',estimand_scope='fixed_offspring_tasks',
                 candidate_test_index=None,global_ordinal_unknown=True,alpha='1/20',fixed_blocks=21,
                 assumptions=dict(sampling='complete_named_finite_census',
                 all_arms_frozen_before_final_feedback=True,isolated_forks_without_cross_arm_state=True,
                 declared_cost_scope_complete=False),utility_spec=spec,blocks=[],
                 parent_ids=[dev['00']['parent'],dev['10']['parent']],
                 improver_ids=['fixed empirical selection','conditional selection'],
                 training_budget_id='16 banks, 102 old windows, one thread, 900s per stage',
                 evaluation_law_id='DAVIS 2016 locked 21 train captures',previously_used_final_batches=[],
                 contrasts={k:dict(alpha_weight='1/3',minimum_effect='1/100000') for k in (
                     'improver_at_parent0','improver_at_parent1','interaction')})
    values={k:[] for k in api.CONTRASTS}
    for name in NAMES:
        b=dict(id=name,evaluation_batch_id='daviscapture/'+name,training_data_id=dev['00']['data_sha256'],
               training_budget_id=request['training_budget_id'],evaluation_law_id=request['evaluation_law_id'],arms={})
        u=[]
        for k in ARMS:
            row=measured[k]
            val=F(1)-F(row['outcomes']['normal']['capture_mse'][name])
            cost=F(row['dense_mac']+row['development_mac'],21)
            a=dict(quality=str(val),costs=dict(mac=dict(value=str(cost),status='measured')),
                   parent_id=dev[k]['parent'],child_frozen_id=dev[k]['program_sha256'],
                   improver_id=request['improver_ids'][int(k[1])],training_data_id=dev[k]['data_sha256'],
                   improvement_run_id='child/'+k+'/'+dev[k]['program_sha256'])
            b['arms'][k]=a
            u.append(api.measured_utility(a,spec))
        for key,v in values.items():v.append(api.contrast_value(api.CONTRASTS[key],u))
        request['blocks'].append(b)
    try:api.evaluate_family(request)
    except ValueError as e:
        reason=str(e)
        require(reason=='candidate index/sample count','unexpected first rejection')
    else:raise ValueError('missing candidate index must fail')
    try:api.evaluate_family(dict(request,candidate_test_index=1,diagnostic_ordinal_only=True))
    except ValueError as e:
        sampling_reason=str(e)
        require('sampling' in sampling_reason,'unexpected protocol path')
    else:raise ValueError('unjustified statistical admission')
    effects={k:summarize(v) for k,v in values.items()}
    limits={}
    for i in ('0','1'):
        a=i+'1'
        result=measured[a]['outcomes']
        loss=result['normal']['capture_mse']
        before=dev[i+'0']['retain']['capture_mse']
        after=dev[a]['retain']['capture_mse']
        drift={k:after[k]-before[k] for k in before}
        comparison={c:summarize([F(q['capture_mse'][n])-F(loss[n]) for n in NAMES])
                    for c,q in result.items() if c!='normal'}
        primary=effects['improver_at_parent'+i]
        ok=measured[a]['changed']>0 and max(drift.values())<=.0001 and primary['mean']>1e-5 and primary['omit'][0]>0
        limits[i]=dict(retention_mse_change=drift,controls=comparison,finite_effect=ok,
                       backbone=ok and all(t['mean']>0 and t['omit'][0]>0 for t in comparison.values()))
    out=dict(arms=objects,effects=effects,limits=limits,finite_joint=all(v['finite_effect'] for v in limits.values()),
             backbone_joint=all(v['backbone'] for v in limits.values()),admission_rejection=reason,
             diagnostic_only_if_local_ordinal_one=sampling_reason,
             population_only=True,adoption_authority=False,rsi_established=False,global_candidate_index_known=False)
    return out,request


if __name__=='__main__':
    target=Path(sys.argv[2])
    result,request=report(Path(sys.argv[1]),target,Path(sys.argv[3]))
    for name,data in [('EFFECTS.json',result),('REQUEST.json',request)]:
        freeze(target/name,canonical(data),sys.argv[4:]==['--check'])
    print(result['arms'],result['finite_joint'],result['backbone_joint'],result['admission_rejection'])
