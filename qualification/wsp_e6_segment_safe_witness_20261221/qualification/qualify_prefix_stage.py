"""Pure synthetic affine/tie predicates and bounded receipt/control checks."""
import copy
import hashlib
import json
import shutil
import subprocess
import sys
import time
from fractions import Fraction as F
from pathlib import Path
root=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(root/'source'))
import affine_dominance
import result_contract


def main():
    if not __debug__ or sys.flags.optimize != 0:
        raise RuntimeError('qualification assertions required')
    frozen=json.loads((root/'qualification/PROTOCOL_FROZEN.json').read_text())
    for name,pin in frozen['source_pins'].items():
        raw=(root/'source'/name).read_bytes();assert len(raw)==pin['bytes'] and hashlib.sha256(raw).hexdigest()==pin['sha256']
    raw=Path(__file__).read_bytes();pin=frozen['qualification_source']
    assert len(raw)==pin['bytes'] and hashlib.sha256(raw).hexdigest()==pin['sha256']
    output=root/'qualification/execution_v1';output.mkdir()
    started,wall=time.process_time(),time.monotonic()
    cases=[
        dict(name='lower_index_zero_tie_passes',b=1,allowed=[2],left=[0,0,0,0,0,0],right=[0,0,0,0,0,0],want=True),
        dict(name='higher_index_zero_tie_fails',b=2,allowed=[1],left=[0,0,0,0,0,0],right=[0,0,0,0,0,0],want=False),
        dict(name='strict_both_endpoints_pass',b=3,allowed=[1,2],left=[0,0,1,2,0,0],right=[0,-1,0,1,0,0],want=True),
        dict(name='one_endpoint_crossing_fails',b=3,allowed=[1],left=[0,0,0,-1,0,0],right=[0,0,0,2,0,0],want=False),
        dict(name='other_unsafe_higher_is_irrelevant',b=2,allowed=[0,1],left=[0,0,1,7,0,0],right=[0,0,1,8,0,0],want=True),
        dict(name='tail_only_strict_passes',b=2,allowed=[1],left=[0,0,-1,0,0,0],right=[0,0,1,0,0,0],lower='3/4',want=True),
        dict(name='closed_lower_strict_zero_fails',b=2,allowed=[1],left=[0,0,-1,0,0,0],right=[0,0,1,0,0,0],lower='1/2',want=False)]
    outcomes=[]
    for case in cases:
        left={i:F(x) for i,x in enumerate(case['left'])};right={i:F(x) for i,x in enumerate(case['right'])}
        got=affine_dominance.unsafe_dominates_allowed(left,right,F(case.get('lower','0')),F(1),case['allowed'],case['b'])
        assert got['excludes_every_allowed_winner'] is case['want']
        assert got['endpoint_comparisons']==2*len(case['allowed'])
        outcomes.append(dict(case=case['name'],result=got))
    (output/'AFFINE_CASES_AND_RESULTS.json').write_text(json.dumps(dict(cases=cases,outcomes=outcomes),indent=2)+'\n')
    spec=dict(maximum_groups_checked=16,states=76984,complete_input_groups=48139)
    counts=dict(witness_analysis_started=1,witness_analysis_completed=1,group_checks_started=1,group_checks_completed=1,
        exact_Q_endpoint_forms_started=6,exact_Q_endpoint_forms_completed=6,exact_Q_product_terms=294,
        metadata_rows_joined=76984,complete_groups_validated=48139,safe_action_pairs_started=1,safe_action_pairs_completed=1,endpoint_margin_comparisons=2)
    good=dict(scientific_completed=True,exit_code=0,counts=counts,witness_found=True,first_witness_prefix_position=0,status='EXACT_REAL_PROTECTED_LINE_EXCLUDED')
    assert result_contract.inspect_result(good,spec)==(True,[])
    inconclusive=copy.deepcopy(good)
    for name in ['group_checks_started','group_checks_completed','exact_Q_endpoint_forms_started','exact_Q_endpoint_forms_completed',
                 'exact_Q_product_terms','safe_action_pairs_started','safe_action_pairs_completed','endpoint_margin_comparisons']:
        inconclusive['counts'][name]*=16
    inconclusive.update(witness_found=False,status='FROZEN_PREFIX_INCONCLUSIVE');inconclusive.pop('first_witness_prefix_position')
    assert result_contract.inspect_result(inconclusive,spec)==(True,[])
    (output/'VALID_INCONCLUSIVE_RESULT.json').write_text(json.dumps(inconclusive,indent=2)+'\n')
    schema_cases=[]
    mutations=[('bool_count','counts.group_checks_completed',True),('negative_count','counts.exact_Q_product_terms',-1),
               ('string_completion','scientific_completed','true'),('bool_exit','exit_code',False),
               ('missing_forms','counts.exact_Q_endpoint_forms_completed',None),('bool_witness','witness_found',1),
               ('bad_position','first_witness_prefix_position',1),('short_inconclusive','witness_found',False),
               ('bad_status','status','PASS'),('excess_groups','counts.group_checks_completed',17),
               ('unmatched_extra_intent','counts.extra_started',1)]
    for name,key,value in mutations:
        item=copy.deepcopy(good);parts=key.split('.');target=item if len(parts)==1 else item[parts[0]];target[parts[-1]]=value
        try:complete,unmatched=result_contract.inspect_result(item,spec);assert not complete or unmatched;outcome='unknown_by_unmatched_intent'
        except ValueError as exc:outcome='rejected: '+str(exc)
        schema_cases.append(dict(case=name,input=item,outcome=outcome))
    (output/'SCHEMA_CASES_AND_RESULTS.json').write_text(json.dumps(schema_cases,indent=2)+'\n')
    receipts=[]
    for name,malformed in [('valid',False),('bool_count',True)]:
        case=output/name;source=case/'source';source.mkdir(parents=True);value=copy.deepcopy(good)
        if malformed:value['counts']['group_checks_completed']=True
        for n in ['run_scientific_once.py','durable.py','result_contract.py']:shutil.copyfile(root/'source'/n,source/n)
        (source/'check_segment_safe_prefix.py').write_text("import json,sys\nfrom pathlib import Path\nvalue="+repr(value)+"\n(Path(sys.argv[2])/'RESULT_PUBLIC.json').write_text(json.dumps(value)+'\\n')\n")
        protocol=dict(spec,review_complete=True,automatic_retry=False,stage='segment_safe_prefix_witness',
            scientific_key='synthetic-prefix-'+name,maximum_solver_calls=0,maximum_candidates=0,shared_inputs={},
            output=str(case/'execution'),resource=dict(cpu_seconds=2,wall_seconds=5,memory_bytes=268435456,max_artifact_bytes=1048576),
            source_pins={p.name:dict(bytes=len(p.read_bytes()),sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in source.glob('*.py')})
        pp=case/'PROTOCOL.json';pp.write_text(json.dumps(protocol,sort_keys=True)+'\n')
        child=subprocess.run([sys.executable,str(source/'run_scientific_once.py'),str(pp)],capture_output=True,timeout=15)
        (case/'STDOUT.log').write_bytes(child.stdout);(case/'STDERR.log').write_bytes(child.stderr)
        assert child.returncode==0
        receipt=json.loads((case/'execution/PARENT_RECEIPT.json').read_bytes())
        assert receipt['child_reaped'] is True and receipt['exit_code']==0
        expected='unknown_partial_bounded_by_durable_intents_and_protocol' if malformed else 'complete_result_and_durable_intents'
        assert receipt['work_accounting']==expected;receipts.append(dict(case=name,accounting=expected))
    result=dict(status='PASS_SYNTHETIC_PREFIX_STAGE_QUALIFICATION',synthetic_affine_cases=len(cases),malformed_schema_cases=len(schema_cases),
        bounded_fake_children=2,receipts=receipts,actual_scientific_input_reads=0,actual_Q_forms=0,
        Actor_head_argmax_DP_solver_candidate_advantage_calls=0,
        qualification_parent_cpu_seconds=time.process_time()-started,wall_seconds=time.monotonic()-wall)
    (output/'RESULT.json').write_text(json.dumps(result,sort_keys=True,indent=2)+'\n');print(json.dumps(result,sort_keys=True))


if __name__=='__main__':main()
