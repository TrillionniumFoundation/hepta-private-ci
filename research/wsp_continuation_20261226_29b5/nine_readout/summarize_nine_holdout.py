"""Read completed immutable nine-arm evidence; no model, sampling or fitting."""
from pathlib import Path
from collections import Counter
from fractions import Fraction as F
import argparse,gzip,hashlib,json,time

def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    cpu,wall=time.process_time(),time.monotonic();manifest=json.loads((a.root/'OUTPUT_MANIFEST.private.json').read_bytes());identities={}
    def read(name):
        raw=(a.root/name).read_bytes();assert pin(raw)==manifest['files'][name],name
        identities[name]=pin(raw);return raw
    result=json.loads(read('RESULT.private.json'));assert result['passed'] and result['worlds']==1024 and result['complete_conditional_PMFs']==18432
    report=json.loads(read('PAIRED_STATISTICS.json'));empirical=json.loads(read('EMPIRICAL_POOLED_ENCLOSURES.json'))
    binding=json.loads(read('STATISTICAL_BINDING.json'));moments=read('MOMENTS.private.json')
    assert report['interval_coordinates']==binding['family_size']==109080 and len(report['summaries'])==216
    baseline=[v for v in empirical['differences'] if v['parent']=='e6']
    comparison=[v for v in empirical['differences'] if (v['candidate'],v['parent']) in (('ball_direct','ball_adam'),('full_mlp_adam','ball_direct'),('joint_b17_q','b17'),('joint_b17_q','naive_q46_b17'),('b17','analytic_terminal'))]
    actions=Counter();scope=Counter();names=sorted(k for k in manifest['files'] if k.startswith('worlds/') and k.endswith('.jsonl.gz'))
    assert len(names)==1024
    for name in names:
        lines=gzip.decompress(read(name)).decode().splitlines();assert len(lines)==1;w=json.loads(lines[0])
        for law,x in w['structural_scope_postchecks'].items():
            for k in ('full_calls_distribution_identical','expected_fees_identical','completion_probability_identical'):assert x[k]
            scope[law+'_worlds']+=1
            scope[law+'_FOSD_failures']+=int(F(x['parent_minus_child_minimum_CDF'])<0)
            scope[law+'_positive_mean_worlds']+=int(F(x['mean_improvement'])>0)
            scope[law+'_negative_mean_worlds']+=int(F(x['mean_improvement'])<0)
        actionname=name.replace('worlds/','actions/',1)
        rows=[json.loads(v) for v in gzip.decompress(read(actionname)).decode().splitlines()]
        indexed={}
        for v in rows:
            key=(v['label'],v['state']['sha256']);assert key not in indexed;indexed[key]=v
        parent={state:v for (label,state),v in indexed.items() if label=='e6'}
        for (label,state),v in indexed.items():
            if label=='e6':continue
            prefix=label+':'
            if state not in parent:actions[prefix+'candidate_only_states']+=1;continue
            original=parent[state];assert original['legal']==v['legal'];actions[prefix+'shared_states']+=1
            x,y=original['action'],v['action']
            if x==y:continue
            actions[prefix+'changed_actions']+=1
            cx=x in (1,2,3);cy=y in (1,2,3)
            kind='continue_to_continue' if cx and cy else 'continue_to_terminal' if cx else 'terminal_to_continue' if cy else 'terminal_to_terminal'
            actions[prefix+kind]+=1
            if x in (4,5) and y in (4,5):actions[prefix+'SUBMIT_side_flip']+=1
    passed=[v for v in report['summaries'] if v['finite_sample_inequalities_pass']]
    payload={'schema':'hepta.wsp.nine-readout-saved-evidence-summary.v1','completed':True,'input_identities':{k:v for k,v in identities.items() if not k.startswith(('worlds/','actions/'))},
        'all_world_and_action_files_verified':2048,'new_worlds':0,'new_Actor_calls':0,'new_training_steps':0,
        'original_experiment':{'pairs':512,'worlds':1024,'PMFs':18432,'Actor_calls':sum(v for k,v in result['counts'].items() if k.endswith('_full_Actor_predict_returns')),
            'entropy_acquisitions':result['entropy_acquisitions'],'all_bound_inputs_unchanged':result['all_bound_input_bytes_and_models_unchanged']},
        'statistical_family':109080,'summaries':216,'strict_quality_passes':len(passed),'passing_groups':passed,
        'empirical_baseline_comparisons':baseline,'empirical_selected_pair_comparisons':comparison,
        'all_pooled_arms':[v for v in empirical['rows'] if v['cohort']=='pooled'],
        'shared_state_action_direction_counts':dict(actions),'analytic_terminal_postchecks':dict(scope),
        'action_counts_are_unweighted_mechanism_diagnostics':True,'same_policy_not_changed_after_holdout':True,
        'statistical_validity_and_external_provenance_not_proved_by_readback':True,
        'readback_CPU_seconds':time.process_time()-cpu,'readback_wall_seconds':time.monotonic()-wall}
    raw=(json.dumps(payload,indent=2,sort_keys=True)+'\n').encode()
    with a.output.open('xb') as f:f.write(raw)
    compact={'summary':pin(raw),'original_experiment':payload['original_experiment'],'strict_quality_passes':len(passed),
        'pooled_vs_E6':[{k:v[k] for k in ('candidate','law','display','empirical_joint_pass')} for v in baseline if v['cohort']=='pooled'],
        'action_directions':dict(actions),'analytic_terminal_postchecks':dict(scope),'readback_CPU_seconds':payload['readback_CPU_seconds']}
    print(json.dumps(compact,sort_keys=True),flush=True)

if __name__=='__main__':main()
