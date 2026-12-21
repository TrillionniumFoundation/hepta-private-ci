"""Synthetic direct-value semantics and the new receipt coverage names only."""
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
import exact_saved_rows as exact
import extend_full_safe_actions as worker
import result_contract


def main():
    output=root/'qualification/execution_v1';output.mkdir()
    started=time.process_time();wall=time.monotonic()
    states=[{'tick':0},{'tick':1},{'tick':1}]
    masks=[[True,True,True,False,True,True],[True,False,False,False,False,False],[True,False,False,False,False,False]]
    base={'posterior':[.5,.5,.5],'terminal_rewards':[[0.,0.,0.,0.,1.,0.],[2.,0.,0.,0.,0.,0.],[4.,0.,0.,0.,0.,0.]],
          'edges':[[[[.2,1,1.],[.6,2,.5]],[[1.,1,3.]],[]],[[],[],[]],[[],[],[]]],'probability_sum_error_max':0.}
    inputs=[];actual=[];counts=dict(law_graphs_parsed=0,all_action_edges_validated=0,new_law_action_rows_started=0,
        new_law_action_rows_completed=0,new_terminal_lookup_rows=0,new_continuation_rows=0,new_continuation_edge_products=0)
    ops=exact.ObservedRationals()
    for second in [False,True]:
        raw=copy.deepcopy(base);values=[F(0),F(2),F(4)]
        if second:
            raw['terminal_rewards'][0][4]=-1.;raw['terminal_rewards'][1][0]=1.;raw['terminal_rewards'][2][0]=1.;values=[F(0),F(1),F(1)]
        inputs.append(dict(raw_law=raw,values=[str(v) for v in values]))
        law=exact.prepare_law_observed(raw,states,masks,counts,ops,'synthetic','learned' if second else 'independent')
        rows=[worker.action_advantage(law,0,a,values,ops,counts) for a in [1,4,5]]
        p=F.from_float(.2)/(F.from_float(.2)+F.from_float(.6))
        expected=[p*(values[1]-1)+(1-p)*(values[2]-F(1,2)),F(-1 if second else 1),F(0)]
        assert rows==expected;actual.append(rows)
    surviving=[a for i,a in enumerate([1,4,5]) if actual[0][i]>=0 and actual[1][i]>=0]
    assert surviving==[1,5]
    assert counts['new_law_action_rows_started']==counts['new_law_action_rows_completed']==6
    assert counts['new_terminal_lookup_rows']==4 and counts['new_continuation_rows']==2 and counts['new_continuation_edge_products']==4
    (output/'SYNTHETIC_INPUTS.json').write_text(json.dumps(dict(states=states,masks=masks,laws=inputs),indent=2)+'\n')
    (output/'SYNTHETIC_ADVANTAGES.json').write_text(json.dumps([[str(v) for v in row] for row in actual])+'\n')
    spec=dict(cases=1,complete_input_groups=1,maximum_new_advantage_rows=2)
    good=dict(scientific_completed=True,exit_code=0,counts=dict(full_safe_extension_started=1,full_safe_extension_completed=1,
        cases_started=1,cases_completed=1,new_law_action_rows_started=2,new_law_action_rows_completed=2,
        all_groups_started=1,all_groups_completed=1))
    assert result_contract.inspect_result(good,spec)==(True,[])
    receipts=[]
    for name,malformed in [('valid',False),('bool_count',True)]:
        case=output/name;source=case/'source';source.mkdir(parents=True)
        value=copy.deepcopy(good)
        if malformed:value['counts']['new_law_action_rows_completed']=True
        for n in ['run_scientific_once.py','durable.py','result_contract.py']:shutil.copyfile(root/'source'/n,source/n)
        (source/'extend_full_safe_actions.py').write_text("import json,sys\nfrom pathlib import Path\nvalue="+repr(value)+"\n(Path(sys.argv[2])/'RESULT_PUBLIC.json').write_text(json.dumps(value)+'\\n')\n")
        protocol=dict(spec,review_complete=True,automatic_retry=False,stage='full_safe_action_extension',
            scientific_key='synthetic-fullsafe-'+name,maximum_solver_calls=0,maximum_candidates=0,shared_inputs={},
            output=str(case/'execution'),resource=dict(cpu_seconds=2,wall_seconds=5,memory_bytes=268435456,max_artifact_bytes=1048576),
            source_pins={p.name:dict(bytes=len(p.read_bytes()),sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in source.glob('*.py')})
        pp=case/'PROTOCOL.json';pp.write_text(json.dumps(protocol,sort_keys=True)+'\n')
        child=subprocess.run([sys.executable,str(source/'run_scientific_once.py'),str(pp)],capture_output=True,timeout=15)
        (case/'STDOUT.log').write_bytes(child.stdout);(case/'STDERR.log').write_bytes(child.stderr)
        assert child.returncode==0
        receipt=json.loads((case/'execution/PARENT_RECEIPT.json').read_bytes())
        assert receipt['child_reaped'] and receipt['exit_code']==0
        expected='unknown_partial_bounded_by_durable_intents_and_protocol' if malformed else 'complete_result_and_durable_intents'
        assert receipt['work_accounting']==expected
        receipts.append(dict(case=name,accounting=expected))
    result=dict(status='PASS_SYNTHETIC_NEW_STAGE_QUALIFICATION',synthetic_advantage_rows=6,
        synthetic_new_edge_products=4,synthetic_common_safe_other_actions=surviving,
        bounded_fake_children=2,receipts=receipts,actual_scientific_input_reads=0,
        actual_checkpoint_advantage_rows=0,model_Actor_head_DP_solver_candidate_calls=0,
        qualification_parent_cpu_seconds=time.process_time()-started,wall_seconds=time.monotonic()-wall)
    (output/'RESULT.json').write_text(json.dumps(result,sort_keys=True,indent=2)+'\n');print(json.dumps(result,sort_keys=True))


if __name__=='__main__':main()
