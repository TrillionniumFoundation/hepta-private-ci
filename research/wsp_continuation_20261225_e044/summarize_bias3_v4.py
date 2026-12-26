"""Read-only reduction of the completed fixed-program experiment."""
from fractions import Fraction as F
import gzip,hashlib,json
from pathlib import Path
B=Path(__file__).resolve().parent;RUN=B/'bias3_v4_local_run';ROOT=RUN/'evaluate/work-bias3-v4-evaluate/experiment'
def load(path):
    raw=path.read_bytes();return json.loads(gzip.decompress(raw) if raw[:2]==b'\x1f\x8b' else raw)
def pin(path):
    raw=path.read_bytes();return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def displays(value):
    if isinstance(value,dict):
        if all(key in value for key in ('display','lower','upper')):return value['display']
        return {k:displays(v) for k,v in value.items()}
    if isinstance(value,list):return list(map(displays,value))
    return value
def compare(candidate,baseline,key):
    if candidate==baseline:return True
    if 'exact' in candidate and 'exact' in baseline:
        a,b=F(candidate['exact']),F(baseline['exact']);return a>=b if key=='mean' else a<=b
    if key=='mean':
        if candidate['lower']>=baseline['upper']:return True
        if candidate['upper']<baseline['lower']:return False
    else:
        if candidate['upper']<=baseline['lower']:return True
        if candidate['lower']>baseline['upper']:return False
    return None

def main():
    p=load(ROOT/'PROTOCOL.json');r=load(ROOT/'RESULT.json');stats=load(ROOT/'STATISTICS.json')
    programs=load(ROOT/'PROGRAMS_COMPLETE.json');seal=load(ROOT/'CANDIDATES_SEALED.json');mat=load(ROOT/'FULL_MATERIALIZATION.json')
    stages={phase:load(RUN/phase/'LOCAL_STAGE_COMPLETE.json') for phase in ('programs','select','materialize','evaluate')}
    for phase,row in stages.items():
        assert row['completed'] and row['CPU_seconds']<45 and row['wall_seconds']<60
        assert row['limits']['RLIMIT_CPU']==[45,46] and row['limits']['RLIMIT_AS']==[1<<30,1<<30]
        assert len(row['affinity'])==1 and row['nice']>=15 and not (RUN/phase/(phase+'.stderr')).read_bytes()
    for label,row in r['rollback'].items():
        assert pin(ROOT/mat['staging'][label]['file'])==row['after']
        assert pin(ROOT/mat['full_checkpoints'][label]['file'])==row['staged_candidate']
        if any(row['finite_test_failed_gates'].values()):assert row['status']=='rejected_and_restored_before_bytes' and row['after']==p['checkpoint']
    records=load(ROOT/'TEST_PMF_RECORDS.private.json.gz');qualifications=load(ROOT/'TEST_QUALIFICATIONS.private.json.gz')
    assert len(records)==len(qualifications)==64
    qsummary={label:{'physical_states_checked':sum(row['qualifications'][label]['checked_physical_states'] for row in qualifications),
        'prefix_failure_states':sum(row['qualifications'][label]['prefix_failures'] for row in qualifications),
        'score_failure_states':sum(row['qualifications'][label]['score_monotonicity_failures'] for row in qualifications),
        'worlds_with_calls_bound':{law:sum(row['calls_bound'][law][label]['prefix_certificate'] is True for row in qualifications) for law in ('learned','independent')}} for label in p['report_all']}
    diagnostic={};gates={}
    for law,groups in r['metrics'].items():
        diagnostic[law]={};gates[law]={}
        for label,m in groups.items():
            values={key:sum((F(row['laws'][law][label][key]) for row in records),F(0))/64 for key in ('mean','fees','completion','calls')}
            values['expected_terminal_reward']=values['mean']+values['fees']
            values['expected_correct_probability']=(values['expected_terminal_reward']+values['completion'])/2
            diagnostic[law][label]={k:{'display':float(v),'exact':str(v)} for k,v in values.items()}
            gates[law][label]={key:compare(m[key],groups['e6'][key],key) for key in ('mean','pooled_CVaR95','calls')}
    identities={label:{'worlds_same_action_bytes_as_e6':sum(row['actions'][label]==row['actions']['e6'] for row in records),
        'worlds_same_outcome_as_e6':{law:sum(row['laws'][law][label]==row['laws'][law]['e6'] for row in records) for law in ('learned','independent')}} for label in p['report_all']}
    assert identities['zero_bias3']['worlds_same_action_bytes_as_e6']==64
    output={'schema':'hepta-bias3-v4-public-evidence-summary','completed':True,'execution_origin':load(B/'BIAS3_V4_EXECUTION_ORIGIN.json'),
        'protocol':pin(ROOT/'PROTOCOL.json'),'seal':pin(ROOT/'CANDIDATES_SEALED.json'),'materialization':pin(ROOT/'FULL_MATERIALIZATION.json'),
        'result_identity':pin(ROOT/'RESULT.json'),'statistics_identity':pin(ROOT/'STATISTICS.json'),'runtime':r['runtime'],'report_all':p['report_all'],
        'gammas':p['gammas'],'selected_label':r['selected_label'],'selection_metrics':displays(seal['selection_metrics']),'selection_gates':seal['decisions'],
        'all_test_metrics':displays(r['metrics']),'all_arm_descriptive_test_gates_not_selection':gates,'registered_test_gates':r['finite_test_gates'],
        'semantic_qualification':qsummary,'statistics':stats,'rollback':r['rollback'],'parameter_receipts':{label:entry['edit'] for label,entry in mat['full_checkpoints'].items()},
        'program_receipt':programs,'counts':{'select':seal['counts'],'materialization_Actor_calls':mat['actual_original_predict_calls'],'test':r['counts']},
        'test_identity_diagnostics':identities,'posthoc_reward_fee_decomposition_not_selection':diagnostic,
        'cost':{'stages':stages,'total_wrapper_CPU_seconds':sum(row['CPU_seconds'] for row in stages.values()),
            'total_wrapper_wall_seconds':sum(row['wall_seconds'] for row in stages.values()),'statistics_CPU_seconds':stats['CPU_seconds'],
            'scope':'four actual scientific stages including source unpack/import/packaging; excludes dispatch, preparation, functional qualifications and independent audit'},
        'parameter_fit_calls':0,'gradient_calls':0,'source_pins':r['source_pins'],'production_adoption':False,
        'selected_quality_improvement_claimed':False,'scope':r['scope']}
    with (B/'BIAS3_V4_RESULT.public.json').open('x') as stream:json.dump(output,stream,sort_keys=True,indent=2);stream.write('\n')
    print(json.dumps({'output':str(B/'BIAS3_V4_RESULT.public.json'),'identity':pin(B/'BIAS3_V4_RESULT.public.json'),'CPU_seconds':output['cost']['total_wrapper_CPU_seconds'],'wall_seconds':output['cost']['total_wrapper_wall_seconds']}))

if __name__=='__main__':main()
