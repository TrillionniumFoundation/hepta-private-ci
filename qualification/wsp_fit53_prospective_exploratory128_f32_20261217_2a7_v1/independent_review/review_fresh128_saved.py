"""Independent audit of saved exploratory128 values and summaries; no DP."""
from pathlib import Path
from fractions import Fraction as F
from io import BytesIO
import gzip,hashlib,json,math,tarfile,time,traceback
import numpy as np

ROOT=Path('/tmp/hepta-fresh-next-design-2a7-v1')
OUT=Path('/tmp/hepta-literature-postcutoff-20261217/fresh128_saved_review')
LEDGER={}
def raw(rel):
    b=(ROOT/rel).read_bytes();LEDGER[rel]={'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()};return b
def get(rel):return json.loads(raw(rel))
def fraction(x):
    assert len(x)==2 and int(x[1],16)>0
    return F(int(x[0],16),int(x[1],16))
def ff(x):return F.from_float(float(x))
def arrays(b):
    with np.load(BytesIO(b),allow_pickle=False) as z:return {k:z[k].copy() for k in z.files}
def compare_stats(values,claim):
    n=len(values);mean=sum(values,F(0))/n;var=sum(((v-mean)**2 for v in values),F(0))/(n-1)
    assert fraction(claim['mean_exact'])==mean and fraction(claim['sample_variance_exact'])==var
    assert fraction(claim['minimum_exact'])==min(values) and fraction(claim['maximum_exact'])==max(values)
    for field,val in [('n',n),('mean',float(mean)),('minimum',float(min(values))),('maximum',float(max(values))),
        ('negative_roots',sum(v<0 for v in values)),('positive_roots',sum(v>0 for v in values)),('zero_roots',sum(v==0 for v in values))]:assert claim[field]==val
    assert claim['descriptive_standard_error']==math.sqrt(float(var/n))
    assert claim['alpha_allocated']=='0' and not claim['statistical_test'] and not claim['confidence_or_simultaneous_coverage']
    return {'mean':float(mean),'minimum':float(min(values)),'maximum':float(max(values)),
        'negative_roots':sum(v<0 for v in values),'positive_roots':sum(v>0 for v in values),'zero_roots':sum(v==0 for v in values)}

def compare_delta(delta,root,claim):
    assert fraction(claim['root_delta_exact'])==delta[root] and claim['root_delta']==float(delta[root])
    assert claim['negative_states']==sum(v<0 for v in delta) and claim['positive_states']==sum(v>0 for v in delta)
    assert claim['minimum_state_delta']==float(min(delta)) and claim['maximum_state_delta']==float(max(delta))

def saved_parent_action_value(raw_law,stored_parent_values,i,a,mask,states):
    # One-step substitution into SAVED parent values, no recursive value construction.
    assert 0<=a<6 and mask[i,a]
    if a in (0,4,5):return ff(raw_law['terminal_rewards'][i][a])
    edges=raw_law['edges'][i][a-1];assert edges
    weights=[ff(edge[0]) for edge in edges];total=sum(weights,F(0));assert total>0 and all(p>=0 for p in weights)
    answer=F(0)
    for p,(_,child,fee) in zip(weights,edges):
        assert i<child<len(stored_parent_values) and states[child]['tick']==states[i]['tick']+1
        assert fee>=0
        answer+=(p/total)*(stored_parent_values[child]-ff(fee))
    return answer

def main():
    began=time.perf_counter();OUT.mkdir(exist_ok=False);res=get('run/RESULT.json');protocol=get('PROTOCOL_FROZEN.json');agg=get('run/WORLD_AGGREGATES.private.json')
    assert LEDGER['run/RESULT.json']['sha256']=='409882e76318e02aaab035f1e2d327da94d0761c119468728c9af952bafc2006'
    assert LEDGER['PROTOCOL_FROZEN.json']['sha256']==res['protocol_sha256']
    for path,expected in res['source_pins'].items():assert hashlib.sha256(raw(path)).hexdigest()==expected
    for item in get('INPUT_MANIFEST.json')['files']:
        b=raw(item['path']);assert len(b)==item['bytes'] and hashlib.sha256(b).hexdigest()==item['sha256']
    assert LEDGER['INPUT_MANIFEST.json']['sha256']==res['input_manifest_sha256']
    assert len(agg)==128 and len({(w['split'],w['index']) for w in agg})==128 and len({w['signature_sha256'] for w in agg})==128
    checkpoints=res['checkpoint_arms'];arms=res['reported_arms'];laws=['independent','learned']
    assert len(checkpoints)==5 and len(arms)==6 and set(arms)-set(checkpoints)=={'robust_duallaw_gate'}
    pinned={x['path']:x for x in res['world_archives']};counters={'saved_legal_argmax_checks':0,'saved_state_value_comparisons':0,'saved_pairwise_state_comparisons':0,'known_law_candidate_advantage_checks':0,'belief_metric_checks':0};total=0
    for row in agg:
        rel=f"run/worlds/{row['split']}_{row['index']:02d}.tar.gz";b=raw(rel);pin=pinned[rel[4:]]
        assert len(b)==pin['bytes'] and hashlib.sha256(b).hexdigest()==pin['sha256']
        with tarfile.open(fileobj=BytesIO(b),mode='r:gz') as tar:
            assert all(x.isfile() for x in tar.getmembers())
            read=lambda name:tar.extractfile(name).read()
            manifest=json.loads(read('WORLD_CONTENT_MANIFEST.json'))
            assert len(tar.getmembers())==len(manifest['files'])+1==6
            for file in manifest['files']:
                member=read(file['path']);assert len(member)==file['bytes'] and hashlib.sha256(member).hexdigest()==file['sha256']
            assert json.loads(read('WORLD_RESULT.private.json'))==row
            world=json.loads(gzip.decompress(read('INPUTS.private.json.gz')))
            table=list(map(fraction,json.loads(gzip.decompress(read('EXACT_VALUE_TABLE.private.json.gz')))['table']))
            indices=arrays(read('EXACT_VALUE_INDICES.private.npz'));forward=arrays(read('FULL_FORWARD.private.npz'))
        n=row['states'];root=row['root'];total+=n;mask=np.asarray(world['masks'],dtype=bool)
        assert n==len(world['states']) and root==world['root'];np.testing.assert_array_equal(mask,forward['legal_masks'])
        values={key:[table[int(i)] for i in index] for key,index in indices.items()}
        for arm in checkpoints:
            q=forward[arm+'__q'];assert q.shape==(n,6) and np.isfinite(q).all()
            np.testing.assert_array_equal(np.where(mask,q,-np.inf).argmax(1),forward[arm+'__actions']);counters['saved_legal_argmax_checks']+=n
        assert len(indices)==12 and set(indices)=={a+'__'+l for a in arms for l in laws}
        assert all(index.shape==(n,) and int(index.max())<len(table) for index in indices.values())
        base_actions=forward['parent__actions'];candidate_actions=forward['robust_f32__actions'];gate_actions=forward['robust_duallaw_gate__actions']
        for arm in arms:
            report=row['arms'][arm];actions=forward[arm+'__actions'];assert actions.shape==(n,)
            assert mask[np.arange(n),actions].all()
            assert report['changed_actions']==int(np.sum(actions!=base_actions))
            negatives=[]
            for law in laws:
                claim=report['laws'][law];v=values[arm+'__'+law];base=values['parent__'+law]
                delta=[a-b for a,b in zip(v,base)];compare_delta(delta,root,claim)
                assert fraction(claim['root_value_exact'])==v[root]
                lower=F(1)-(F(101,40) if row['split']=='iid' else F(61,20))-F(1,2**48)
                assert all(lower<=x<=1 for x in v)
                counters['saved_state_value_comparisons']+=n;negatives.append(any(x<0 for x in delta))
                if arm in checkpoints:
                    belief=forward[arm+'__belief'];target=np.asarray(world['raw_laws'][law]['posterior'],float)
                    assert belief.shape==target.shape==(n,) and np.isfinite(belief).all()
                    assert np.all((belief>=0)&(belief<=1)) and np.all((target>=0)&(target<=1))
                    brier=float(np.mean((belief-target)**2+target*(1-target)))
                    assert claim['expected_brier_uniform_states']==brier
                    infinite=bool(np.any((belief==0)&(target>0)) or np.any((belief==1)&(target<1)))
                    if infinite:assert claim['expected_logloss_uniform_states'] is None
                    else:
                        terms=[-(float(t)*math.log(float(p)) if t else 0.)-((1-float(t))*math.log1p(-float(p)) if t<1 else 0.) for p,t in zip(belief,target)]
                        assert claim['expected_logloss_uniform_states']==float(np.mean(terms))
                    assert claim['logloss_infinite']==infinite;counters['belief_metric_checks']+=1
                else:
                    original=row['arms']['robust_f32']['laws'][law]
                    for name in ('expected_brier_uniform_states','expected_logloss_uniform_states','logloss_infinite'):assert claim[name]==original[name]
                    assert claim['belief_metrics_reused_from_unchanged_robust_actor']
            assert report['any_law_any_state_regression']==any(negatives)
        for label,pair in row['pairwise'].items():
            for law in laws:
                delta=[a-b for a,b in zip(values[pair['first']+'__'+law],values[pair['second']+'__'+law])]
                compare_delta(delta,root,pair['laws'][law]);counters['saved_pairwise_state_comparisons']+=n
        proposed=overridden=retained=checks=0
        for i,(parent,candidate,selected) in enumerate(zip(base_actions,candidate_actions,gate_actions)):
            if parent==candidate:assert selected==parent;continue
            proposed+=1
            advantages=[saved_parent_action_value(world['raw_laws'][law],values['parent__'+law],i,int(candidate),mask,world['states'])-values['parent__'+law][i] for law in laws]
            checks+=2
            keep=all(x>=0 for x in advantages)
            assert selected==(candidate if keep else parent)
            retained+=int(keep);overridden+=int(not keep)
        mechanism=row['arms']['robust_duallaw_gate']['mechanism']
        for key,value in {'candidate_different_actions':proposed,'overridden_to_parent':overridden,'retained_different_actions':retained,'exact_advantage_checks':checks,'source_candidate':'robust_f32','baseline':'parent','fixed_threshold':'0','new_checkpoint_or_actor':False,'uses_complete_known_laws_and_parent_state_values':True,'implemented_unknown_environment_runtime_guarantee':False}.items():assert mechanism[key]==value
        counters['known_law_candidate_advantage_checks']+=checks
        assert not row['arms']['robust_duallaw_gate']['any_law_any_state_regression']
    assert total==res['complete_states']==57981
    assert counters['saved_legal_argmax_checks']==res['new_actor_calls']==289905
    assert counters['saved_state_value_comparisons']==695772
    assert counters['saved_pairwise_state_comparisons']==463848
    summary={}
    for split in ('iid','ood'):
        subset=[w for w in agg if w['split']==split];assert len(subset)==64
        summary[split]={'arms':{},'planned_pairwise':{}}
        for arm in arms:
            claim=res['summary'][split]['arms'][arm];counts=sum(w['arms'][arm]['any_law_any_state_regression'] for w in subset)
            assert claim['any_law_any_state_regression_worlds']==counts and claim['confidence_or_admission_claim'] is False
            assert claim['changed_actions']==sum(w['arms'][arm]['changed_actions'] for w in subset)
            result={'any_law_any_state_regression_worlds':counts,'changed_actions':claim['changed_actions'],'laws':{}}
            for law in laws:
                rows=[w['arms'][arm]['laws'][law] for w in subset];stat=claim['laws'][law]
                got=compare_stats([fraction(w['root_delta_exact']) for w in rows],stat)
                for field,source in [('all_state_negative_count','negative_states'),('all_state_positive_count','positive_states')]:
                    assert stat[field]==sum(w[source] for w in rows);got[field]=stat[field]
                assert stat['mean_world_brier']==sum(w['expected_brier_uniform_states'] for w in rows)/64
                losses=[w['expected_logloss_uniform_states'] for w in rows];mean_loss=None if any(v is None for v in losses) else sum(losses)/64
                assert stat['mean_world_logloss']==mean_loss
                got.update(mean_world_brier=stat['mean_world_brier'],mean_world_logloss=mean_loss)
                result['laws'][law]=got
            if arm=='robust_duallaw_gate':
                assert claim['overridden_to_parent']==sum(w['arms'][arm]['mechanism']['overridden_to_parent'] for w in subset)
                assert claim['known_complete_law_mechanism_only'];result['overridden_to_parent']=claim['overridden_to_parent']
            summary[split]['arms'][arm]=result
        for label,claim in res['summary'][split]['planned_pairwise'].items():
            result={'first':claim['first'],'second':claim['second'],'laws':{}}
            for law in laws:
                rows=[w['pairwise'][label]['laws'][law] for w in subset];stat=claim['laws'][law]
                got=compare_stats([fraction(w['root_delta_exact']) for w in rows],stat)
                for field,source in [('all_state_negative_count','negative_states'),('all_state_positive_count','positive_states')]:
                    assert stat[field]==sum(w[source] for w in rows);got[field]=stat[field]
                assert stat['any_negative_state_worlds']==sum(w['negative_states']>0 for w in rows);got['any_negative_state_worlds']=stat['any_negative_state_worlds']
                result['laws'][law]=got
            summary[split]['planned_pairwise'][label]=result
    gate_losses={law:sum(summary[split]['planned_pairwise']['gate_minus_robust']['laws'][law]['all_state_negative_count'] for split in summary) for law in laws}
    assert gate_losses=={'independent':16,'learned':21}
    assert res['native_ndu_admission_or_deployment'] is False and res['selection_or_weight_adjustment_on_holdout'] is False
    status={'status':'PASS','method':'Independent standard-library Fraction arithmetic and NumPy reads of stored arrays; no project module execution',
        'input_result_sha256':LEDGER['run/RESULT.json']['sha256'],'protocol_sha256':res['protocol_sha256'],
        'review_source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'worlds':128,'states':total,
        'checks':counters,'descriptive_exact_summary_groups':40,'summary':summary,'gate_vs_raw_robust_negative_states':gate_losses,
        'new_actor_calls':0,'new_dynamic_programming_value_passes':0,'new_value_recursions':0,'new_training_steps':0,
        'new_solver_calls':0,'new_worlds':0,'new_entropy_calls':0,
        'known_law_gate_proof_scope':'Two fully known finite DAG laws with exact parent values. Parent continuation advantages are checked by direct one-step substitution into saved values; all-state guarantee is relative to parent, not to raw robust. No unknown-environment/native-runtime guarantee.',
        'numeric_scope':'Five F32 stored checkpoints evaluated by the original F64 Actor; this audit reads the saved F64 outputs and does not establish native F32 arithmetic equivalence.',
        'statistical_scope':'Frozen prospective exploratory128 panel; alpha=0, no inferential qualification or parameter selection. Exact saved values compared; original value recurrence is not rerun.',
        'wall_seconds':time.perf_counter()-began}
    (OUT/'REVIEW.json').write_text(json.dumps(status,indent=2,sort_keys=True)+'\n')
    (OUT/'READ_LEDGER.json').write_text(json.dumps(LEDGER,indent=2,sort_keys=True)+'\n')
    print(json.dumps({k:status[k] for k in ['status','worlds','states','checks','gate_vs_raw_robust_negative_states','wall_seconds']},sort_keys=True))

if __name__=='__main__':
    try:main()
    except BaseException:
        if OUT.exists():
            (OUT/'FAILURE.txt').write_text(traceback.format_exc())
            (OUT/'READ_LEDGER.json').write_text(json.dumps(LEDGER,indent=2,sort_keys=True)+'\n')
        raise
