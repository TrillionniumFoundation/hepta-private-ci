"""A separate synthetic-only qualification, including actual bounded fake children."""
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
import affine_interval
import result_contract


def main():
    output=root/'qualification/synthetic_v2';output.mkdir()
    started=time.process_time();wall=time.monotonic()
    cases=[([],True,'0','1'),([(0,-1,1)],True,'1/2','1'),
           ([(0,1,-1)],True,'0','1/2'),([(0,-1,-1)],False,'0','1'),
           ([(0,-3,1),(1,1,-3)],False,'3/4','1/4'),
           ([(0,-1,1),(1,1,-1)],True,'1/2','1/2'),
           ([(0,0,0),(1,0,1)],True,'0','1')]
    (output/'INTERVAL_CASES.json').write_text(json.dumps(cases)+'\n')
    for rows,ok,lo,hi in cases:
        r=affine_interval.intersect_closed(rows)
        assert (r['nonempty'],r['lower_exact'],r['upper_exact'])==(ok,lo,hi)
    spec={'original_active_rows':2,'maximum_constraint_dot_products':4}
    good={'scientific_completed':True,'exit_code':0,'counts':{
        'endpoint_analysis_started':1,'endpoint_analysis_completed':1,
        'shared_problem_load_started':1,'shared_problem_load_completed':1,
        'original_active_rows_started':2,'original_active_rows_completed':2,
        'exact_constraint_dot_products':4}}
    assert result_contract.inspect_result(good,spec)==(True,[])
    malformed=[]
    for field,value in [('counts',None),('counts',[]),('counts',{'x':True}),
                        ('counts',{'x':-1}),('counts',{'x':0.5}),('counts',{'x':'1'}),
                        ('scientific_completed',1),('exit_code',False)]:
        r=copy.deepcopy(good);r[field]=value;malformed.append(r)
    malformed += [[],{},dict(scientific_completed=True,exit_code=0,counts={})]
    for value in malformed:
        try:result_contract.inspect_result(value,spec)
        except ValueError:pass
        else:raise AssertionError('malformed receipt incorrectly accepted')
    (output/'MALFORMED_CASES.json').write_text(json.dumps(malformed)+'\n')
    fixture=[('valid',good,'complete_result_and_durable_intents'),
             ('counts_null',malformed[0],'unknown_partial_bounded_by_durable_intents_and_protocol'),
             ('count_boolean',malformed[2],'unknown_partial_bounded_by_durable_intents_and_protocol'),
             ('exit_boolean',malformed[7],'unknown_partial_bounded_by_durable_intents_and_protocol')]
    partial=copy.deepcopy(good);partial['counts']['synthetic_started']=1
    fixture.append(('unmatched_started',partial,'unknown_partial_bounded_by_durable_intents_and_protocol'))
    receipts=[]
    for name,value,expected in fixture:
        case=output/name;source=case/'source';source.mkdir(parents=True)
        for n in ['durable.py','result_contract.py','run_scientific_once.py']:
            shutil.copyfile(root/'source'/n,source/n)
        # The child only writes this fixture. It never imports scientific code or reads real inputs.
        child="import json,sys\nfrom pathlib import Path\nvalue="+repr(value)+"\n(Path(sys.argv[2])/'RESULT_PUBLIC.json').write_text(json.dumps(value)+'\\n')\n"
        (source/'check_original_segment.py').write_text(child)
        protocol=dict(spec,review_complete=True,automatic_retry=False,stage='original_endpoint_segment',
            scientific_key='synthetic-segment-receipt-v2-'+name,maximum_solver_calls=0,maximum_candidates=0,
            output=str(case/'execution'),shared_inputs={},resource=dict(cpu_seconds=2,wall_seconds=5,memory_bytes=268435456,max_artifact_bytes=1048576),
            source_pins={p.name:dict(bytes=len(p.read_bytes()),sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in source.glob('*.py')})
        pp=case/'PROTOCOL.json';pp.write_text(json.dumps(protocol,sort_keys=True)+'\n')
        actual=subprocess.run([sys.executable,str(source/'run_scientific_once.py'),str(pp)],capture_output=True,timeout=15)
        (case/'QUALIFICATION_PARENT_STDOUT.log').write_bytes(actual.stdout)
        (case/'QUALIFICATION_PARENT_STDERR.log').write_bytes(actual.stderr)
        assert actual.returncode==0
        receipt=json.loads((case/'execution/PARENT_RECEIPT.json').read_bytes())
        assert receipt['child_reaped'] and receipt['exit_code']==0 and receipt['work_accounting']==expected
        if name not in ('valid','unmatched_started'):
            assert receipt['result_parse_error'] and not receipt['result_claims_complete_success']
        if name=='unmatched_started':assert receipt['unmatched_started_completed']
        receipts.append(dict(case=name,observed_accounting=receipt['work_accounting'],exit_code=actual.returncode))
    result=dict(status='PASS_SYNTHETIC_INTERVAL_AND_STRICT_RECEIPT_QUALIFICATION',
        interval_cases=7,malformed_schema_cases=len(malformed),actual_synthetic_child_cases=5,
        actual_scientific_inputs_read=0,actual_endpoint_constraint_products=0,
        model_head_solver_DP_candidates=0,receipts=receipts,
        qualification_parent_CPU_seconds=time.process_time()-started,wall_seconds=time.monotonic()-wall)
    (output/'RESULT.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    print(json.dumps(result,sort_keys=True))


if __name__=='__main__':main()
