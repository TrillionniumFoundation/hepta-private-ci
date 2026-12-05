"""Independent compact-record arithmetic audit; no producer imports or forward calls."""
from pathlib import Path
from fractions import Fraction as Q
from collections import Counter
import hashlib,json,time
HERE=Path(__file__).resolve().parent
TARGET=Path('/tmp/neuron_audit_joint_native_20261205_v1/RESULT.json')
def sha(b):return hashlib.sha256(b).hexdigest()
def main():
    start=time.perf_counter();plan_raw=(HERE/'PLAN.json').read_bytes();plan=json.loads(plan_raw)
    source=Path(__file__).read_bytes();raw=TARGET.read_bytes()
    assert sha(raw)==plan['result_sha256'] and sha(source)==plan['source_sha256']
    x=json.loads(raw);checks=0
    def ck(value):
        nonlocal checks
        checks+=1;assert value,checks
    def exact(v):
        n=int(v['numerator_hex'],16);d=v['denominator_u64'];e=v['binary_exponent']
        ck(type(d) is int and d>0 and type(e) is int)
        return Q(n*(1<<max(e,0)),d*(1<<max(-e,0)))
    def band(v):return exact(v['lo']),exact(v['hi'])
    ck(x['status']=='COMPARISON_COMPLETED' and x['inputs_unchanged'])
    ck(x['original_sha256']=='608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937')
    ck(x['candidate_sha256']=='1baf14262fae5adb2bfdbfe4e8dca6332492b644612ac4f97cf29fd1b6ed1ead')
    ck(x['environment_reference_sha256']=='776d8403bf00e8ed36c9b9d64a4826818e8f37c455b6f364b40ecdc87edcb6b7')
    ck(sha((TARGET.parent/'PLAN.json').read_bytes())==x['plan_sha256'])
    ck(x['native_model_calls']==64 and x['linear_model_calls']==x['ndu_model_calls']==32)
    ck(len(x['calls'])==64 and Counter(c['kind'] for c in x['calls'])=={'linear':32,'ndu':32})
    for i in range(32):
        for kind in ('linear','ndu'):
            rows=[c for c in x['calls'] if c['kind']==kind and c['ordinals']==[2*i,2*i+1]]
            ck(len(rows)==1);c=rows[0]
            ck(c['first_error'] is None and c['cleanup']['reaped'] and c['cleanup']['returncode']==0 and not c['cleanup']['errors'])
    ck([w['ordinal'] for w in x['worlds']]==list(range(64)))
    linear=[];ndu=[];native=[];changed=states=aug=0;lsigns=Counter();nsigns=Counter()
    for w in x['worlds']:
        a=tuple(map(Q,w['independent_root_gain']));b=tuple(map(Q,w['ndu_independent']['root_gain_exact']))
        n=tuple(Q.from_float(w['native_quality']['root_gross_gain'][k]) for k in ('lo','hi'))
        ck(a[0]<=a[1] and b[0]<=b[1] and max(a[0],n[0])<=min(a[1],n[1]))
        ck(band(w['ndu_native_quality']['root_cost_only_ndu_gain'])==b)
        for k in ('environment_graph_sha256','fee_conversion_sha256','policy_score_action_words_sha256','canonical_augmented_values_sha256'):
            ck(w['ndu_independent'][k]==w['ndu_native_quality'][k])
        ck(w['ndu_independent']['native_states']==w['ndu_native_quality']['native_states']==w['states'])
        ck(w['ndu_independent']['augmented_states']==w['ndu_native_quality']['augmented_states'])
        ck(w['native_quality']['all_state_gross_noninferiority'] and not w['semantic_failures'])
        c=w['independent_state_signs'];ck(c['negative']==c['unresolved']==0 and c['nonnegative']==w['states'])
        for key,total in [('all_augmented_states',w['ndu_independent']['augmented_states']),('zero_cost_states',w['states'])]:
            c=w['ndu_independent'][key];ck(c==w['ndu_native_quality'][key])
            ck(c['total']==total and c['strict_negative']==c['unresolved']==0 and c['nonnegative']==total and c['all_nonnegative'])
            ck(c['strict_positive']+c['exact_zero']+c['nonnegative_boundary']==total)
        ck(w['actual_changed_actions']==w['native_quality']['changed_actions'])
        for bins,v in [(lsigns,a),(nsigns,b)]:bins['positive' if v[0]>0 else 'zero' if v==(Q(0),Q(0)) else 'other']+=1
        linear.append(a);ndu.append(b);native.append(n)
        changed+=w['actual_changed_actions'];states+=w['states'];aug+=w['ndu_independent']['augmented_states']
    ck(changed==1311 and states==29215 and aug==199931==x['ndu_augmented_states'])
    means={}
    for key,rows,field in [('linear',linear,'independent_mean_gain'),('ndu',ndu,'ndu_mean_gain'),('linear_native',native,'native_mean_gain')]:
        v=tuple(sum((r[j] for r in rows),Q())/64 for j in range(2));ck(v==tuple(map(Q,x[field])));ck(v[0]>0);means[key]=list(map(str,v))
    ck(lsigns=={'positive':24,'zero':40} and nsigns=={'positive':24,'zero':40})
    t=x['selected_root'];ck(t['ordinal']==7 and t['action']==4 and t['state']==3164)
    for rows,field,claim in [(linear,'selected_root_gain','linear_lower'),(ndu,'selected_root_ndu_gain','ndu_c0_lower')]:
        ck(rows[7]==tuple(map(Q,x[field])) and rows[7][0]>=Q(t[claim]))
        ck(sum((r[0] for r in rows),Q())/64>=Q(t[claim])/64)
    for k in ('unsafe_actual_actions','native_margin_failures','actual_roundoff_bound_failures','independent_negative_states','independent_unresolved_states','native_negative_states','native_unresolved_states','ndu_negative_states','ndu_unresolved_states','ndu_zero_cost_negative_states','ndu_zero_cost_unresolved_states','optimizer_calls','new_draws'):ck(x[k]==0)
    for k in ('production_adoption','fresh64_accessed','blind256_accessed','candidate_selection_changed','full_runtime_owner_qualified'):ck(x[k] is False)
    for k in ('target_actual_action_matched','exact_policy_improvement_lower_bound_verified','ndu_improvement_lower_bound_verified','linear_native_quality_qualified','ndu_native_quality_qualified','joint_finite_TRAIN_reference_qualified'):ck(x[k] is True)
    ck(TARGET.read_bytes()==raw and Path(__file__).read_bytes()==source and (HERE/'PLAN.json').read_bytes()==plan_raw)
    result={'status':'PASS','scope':'compact exact aggregate and provenance-field readback only; full graph proof and model forward not replayed','checks':checks,'result_sha256':sha(raw),'source_sha256':sha(source),'plan_sha256':sha(plan_raw),'worlds':64,'native_states':states,'augmented_states':aug,'changed_actions':changed,'linear_root_signs':dict(lsigns),'ndu_root_signs':dict(nsigns),'means_exact':means,'means_display':{k:list(map(lambda q:float(Q(q)),v)) for k,v in means.items()},'new_model_calls':0,'new_optimization':0,'new_samples':0,'wall_seconds':time.perf_counter()-start}
    with (HERE/'RESULT.json').open('x') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
    print(json.dumps(result,sort_keys=True))
if __name__=='__main__':main()
