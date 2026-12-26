"""Focused synthetic-only schema and endpoint-consumption review regression."""
import json
import os
from pathlib import Path
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.dont_write_bytecode=True
denied=[ROOT/n for n in ('inputs','common_inputs','common_inputs_v2','retained_protected2271','library_inputs','execution_v1')]
attempts=[]
def audit(event,args):
    if event=='open' and args and isinstance(args[0],(str,bytes,os.PathLike)):
        p=Path(os.fsdecode(args[0])).resolve()
        if any(p.is_relative_to(q) for q in denied):
            attempts.append(str(p));raise PermissionError('synthetic control test denies actual inputs')
sys.addaudithook(audit)
sys.path.insert(0,str(ROOT/'source'))
import matched_io as io
import run_once
import verify_worker

def main():
    pp=ROOT/'qualification/REVIEW_CONTROL_PROTOCOL_FROZEN.json'
    frozen=json.loads(pp.read_bytes())
    io.need(io.file_pin(__file__)==frozen['test_source'],'frozen focused test')
    for name,item in frozen['source_pins'].items():io.checked({'path':str(ROOT/'source'/name),**item})
    out=ROOT/'qualification/review_control_execution_v1';out.mkdir();io.sync_dir(out.parent)
    io.save(out/'CLAIM.json',{'key':frozen['key'],'protocol_sha256':io.file_pin(pp)['sha256']})
    checks=[];started=time.monotonic();cpu=time.process_time();children=0;fixtures=0;opaque_artifacts=0
    def check(value,name):io.need(value,name);checks.append(name)
    valid={'scientific_completed':True,'exit_code':0,'counts':{'work_started':1,'work_completed':1}}
    check(run_once.result_schema(valid)==[],'valid integral counts accepted')
    cases=[[],{**valid,'counts':[]},{**valid,'counts':{'x':-1}},{**valid,'counts':{'x':True}},
        {**valid,'counts':{'x':1.5}},{**valid,'counts':{1:2}},{**valid,'scientific_completed':1},{**valid,'exit_code':False}]
    for i,value in enumerate(cases):
        try:run_once.result_schema(value)
        except ValueError:checks.append('invalid RESULT/counts schema rejected '+str(i))
        else:raise AssertionError('schema accepted malformed case '+str(i))
    partial={**valid,'counts':{'work_started':1,'work_completed':0}}
    check(run_once.result_schema(partial)==['work_started'],'valid unmatched counters remain incomplete')

    # One actual fake child exercises the formerly misclassified success case.
    process_root=out/'schema_child';process_root.mkdir()
    worker=process_root/'FAKE_WORKER.py'
    worker.write_text("import json,sys\nfrom pathlib import Path\np=Path(sys.argv[-1])\n(p/'RESULT.json').write_text(json.dumps({'scientific_completed':True,'exit_code':0,'counts':[]}))\n")
    p={'scientific_key':frozen['key']+'-child','CPU_affinity':min(os.sched_getaffinity(0)),
       'resources':{'direct':{'cpu_soft_seconds':2,'cpu_hard_seconds':3,'memory_bytes':256<<20,'wait_timeout_seconds':5}},
       'work_bounds':{'direct':{'synthetic_child_upper_bound':1,'actual_model_training_solver_calls':0}}}
    path=process_root/'PROTOCOL.json';io.save(path,p)
    receipt=run_once.run_stage(p,'direct',process_root,path,io.file_pin(path)['sha256'],worker_file=worker)
    children+=1
    check(receipt['child_reaped'] and receipt['exit_code']==0,'fake schema child genuinely exited and reaped')
    check(receipt['complete'] is False and receipt['result_parse_error'] is not None
          and receipt['work_accounting']=='unknown_partial_bounded_by_intents_and_protocol','schema exception never becomes complete')
    check(json.loads((process_root/'direct/PARENT_STAGE.json').read_bytes())==receipt,'schema failure parent receipt persisted')

    def fixture(name,arm,change=None):
        nonlocal fixtures,opaque_artifacts
        fixtures+=1
        folder=out/name;folder.mkdir();a=folder/arm;a.mkdir()
        key=frozen['key']+'-'+name;sha='0'*64;protocol={'output':str(folder),'scientific_key':key}
        claim={'key':key,'protocol_sha256':sha,'stage':arm}
        pairs={'conic_construction':1,'conic_solve':1} if arm=='direct' else {
            'bp_step':1000,'surrogate_forward':1001,'neural_backward':1000,'adam_update':1000,'projection':1000,'projection_norm':2000}
        counts={k+s:v for k,v in pairs.items() for s in ('_started','_completed')}
        counts.update(storage_coordinate_started=49,storage_coordinate_completed=49,
                      complete_parameter_candidates=1,candidate_checkpoints_written=1)
        candidate=b'synthetic opaque bytes; no tensor was generated or decoded'
        cp={'name':'QUARANTINED_CANDIDATE.safetensors',**io.pin(candidate)}
        result={'scientific_key':key,'protocol_sha256':sha,'arm':arm,'scientific_completed':True,'exit_code':0,
            'counts':counts,'new_real_weight_candidates':1,'candidate':cp,'geometry':{'geometry_pass':True},
            'solver_terminal':{'status':'Solved'},'status':'STORED_ENDPOINT_GEOMETRY_PASSED'}
        parent={'key':key,'protocol_sha256':sha,'stage':arm,'no_retry':True,'complete':True,'child_reaped':True,
            'exit_code':0,'timed_out':False,'failure':None,'cleanup_errors':[],'result_parse_error':None,
            'unmatched_started_completed':[],'work_accounting':'complete_result_and_durable_intents'}
        if change:change(claim,parent,result)
        artifacts=[io.save(a/'STAGE_CLAIM.json',claim),io.save(a/'RESULT.json',result)]
        if 'candidate' in result:
            artifacts.append(io.write(a/cp['name'],candidate));opaque_artifacts+=1
        parent['artifacts']=artifacts;io.save(a/'PARENT_STAGE.json',parent)
        return protocol,sha,candidate

    for arm in ('direct','bp'):
        p,sha,raw=fixture('accepted_'+arm,arm)
        got,admit=verify_worker.arm_endpoint(p,arm,sha)
        check(got==raw and admit['available'],'complete '+arm+' identity/budget consumed')
    invalid=[
        ('claim_stage','direct',lambda c,p,r:c.update(stage='bp')),
        ('claim_protocol','direct',lambda c,p,r:c.update(protocol_sha256='f'*64)),
        ('not_reaped','direct',lambda c,p,r:p.update(child_reaped=False)),
        ('parse_error','direct',lambda c,p,r:p.update(result_parse_error='retained schema error')),
        ('timeout','direct',lambda c,p,r:p.update(timed_out=True)),
        ('unmatched','direct',lambda c,p,r:p.update(unmatched_started_completed=['work_started'])),
        ('missing_terminal','direct',lambda c,p,r:p.pop('failure')),
        ('direct_extra_solve','direct',lambda c,p,r:r['counts'].update(conic_solve_started=2,conic_solve_completed=2)),
        ('bp_early_endpoint','bp',lambda c,p,r:r['counts'].update(bp_step_started=999,bp_step_completed=999)),
        ('bp_norm_intent_missing','bp',lambda c,p,r:r['counts'].pop('projection_norm_started')),
        ('bool_candidate_count','direct',lambda c,p,r:r.update(new_real_weight_candidates=True)),
    ]
    for name,arm,change in invalid:
        p,sha,_=fixture('rejected_'+name,arm,change)
        try:verify_worker.arm_endpoint(p,arm,sha)
        except ValueError:checks.append('endpoint rejected '+name)
        else:raise AssertionError('endpoint accepted '+name)
    p,sha,_=fixture('incomplete_unavailable','direct',lambda c,p,r:p.update(complete=False))
    got,admit=verify_worker.arm_endpoint(p,'direct',sha)
    check(got is None and not admit['available'],'incomplete arm remains unavailable')
    def unsolved(c,p,r):
        r.update(new_real_weight_candidates=0,status='NO_SOLVED_DIRECT_ENDPOINT',solver_terminal={'status':'PrimalInfeasible'})
        r.pop('candidate');r.pop('geometry')
        for k in ('complete_parameter_candidates','candidate_checkpoints_written','storage_coordinate_started','storage_coordinate_completed'):
            r['counts'].pop(k)
    p,sha,_=fixture('unsolved_unavailable','direct',unsolved)
    got,admit=verify_worker.arm_endpoint(p,'direct',sha)
    check(got is None and not admit['available'],'unsolved direct arm without storage remains unavailable')
    check(not attempts,'no real scientific input accesses')
    result={'status':'PASS','key':frozen['key'],'checks':checks,'fake_python_children_started':children,
        'synthetic_endpoint_fixtures':fixtures,'opaque_synthetic_candidate_artifacts':opaque_artifacts,
        'real_weight_candidates':0,'scientific_inputs_read':0,
        'model_head_solver_autograd_calls':0,'real_training_steps':0,'original_numeric_qualification_repeated':False,
        'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-started}
    io.save(out/'RESULT.json',result);print(json.dumps(result,sort_keys=True))

if __name__=='__main__':main()
