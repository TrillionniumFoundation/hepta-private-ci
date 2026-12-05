"""Seal existing identities and source, without opening feature/graph streams."""
from datetime import datetime, timezone
from pathlib import Path
import base64
import hashlib
import io
import json
import tarfile

HERE = Path(__file__).resolve().parent
REMOTE = Path('/home/qian-qi/.local/state/wsp-train64-joint-safe-q-20261205-v1')
OLD = Path('/tmp/neuron_audit_safe_action_20261204_archive')
NDU = Path('/workspace/scratch/119312d02645/runtime_wsp/reference-ndu-owner/qualification/fit53-reference-ndu-20261205/safe79-train64')
NDU_REMOTE = Path('/home/qian-qi/work/wsp-safe79-train64-ndu-20261205-v1')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    old_raw = (OLD/'PLAN.json').read_bytes()
    assert sha(old_raw) == 'f234351fb2c71e0b549f4b5db3ab199a9c66c753f7845f66b0f7ee9270d3c1e4'
    old = json.loads(old_raw)
    ndu_plan_raw = (NDU/'PLAN.json').read_bytes()
    ndu_result_raw = (NDU/'RESULT.json').read_bytes()
    assert sha(ndu_plan_raw) == '87f6cbcd548195c86bcd6c8ab62ee7736ee9e3ae57b83aefdc96c54110e3a7a0'
    assert sha(ndu_result_raw) == 'a08557127b4fac0558bf01df70d2c4232f2c848cbe2bc0a22be98ee4b5ebd935'
    ndu_plan = json.loads(ndu_plan_raw)
    ndu_result = json.loads(ndu_result_raw)
    assert ndu_result['status']=='PASS' and ndu_result['inputs_and_compiled_sources_unchanged']
    assert ndu_result['native_invocations']==32 and ndu_result['aggregate']['native_states']==29215
    assert ndu_result['aggregate']['augmented_states']==199931
    controls = json.loads((HERE/'CONTROL_RESULT.json').read_bytes())
    assert controls['status']=='PASS' and controls['benchmark_inputs_read']==controls['optimizer_calls']==controls['model_calls']==controls['new_draws']==0
    pins = {}
    def add(e):
        e = {k:e[k] for k in ('path','bytes','sha256')}
        assert e['path'].startswith('/') and 'blind256' not in e['path'] and 'fresh64' not in e['path']
        if e['path'] in pins:
            assert pins[e['path']]==e
        pins[e['path']] = e
    for e in old['inputs'] + ndu_plan['inputs'] + ndu_plan['sources']:
        add(e)
    add({'path':str(NDU_REMOTE/'PLAN.json'),'bytes':len(ndu_plan_raw),'sha256':sha(ndu_plan_raw)})
    add({'path':str(NDU_REMOTE/'output/RESULT.json'),'bytes':len(ndu_result_raw),'sha256':sha(ndu_result_raw)})
    assert len(ndu_plan['cases']) == len(ndu_result['cases']) == 32
    for i, case in enumerate(ndu_plan['cases']):
        assert case['ordinals'] == [2*i,2*i+1]
        row = ndu_result['cases'][case['label']]
        assert row['ordinals']==case['ordinals'] and row['exit_code']==0 and row['independent']['status']=='PASS'
        add({'path':str(NDU_REMOTE/'output'/f"{case['label']}.response.json"),
             'bytes':row['response_bytes'],'sha256':row['response_sha256']})
    names = ['compile_once.py','derive_compiler.py','prior_compile_once.py','COMPILER_DERIVATION.patch',
             'safe_algebra.py','independent_graph.py','independent_ndu.py','joint_ndu.py','math_controls.py',
             'CONTROL_PLAN.json','CONTROL_RESULT.json','CONTROL_EXECUTION_RECEIPT.json','PARAMETER_DOMAIN.json',
             'THEOREM.md','PLAN.md','PRESEAL_REVIEW.md','prepare_plan.py']
    sources = []
    for name in names:
        b = (HERE/name).read_bytes()
        if name.endswith('.py'):
            compile(b,str(HERE/name),'exec')
        sources.append({'path':str(REMOTE/name),'bytes':len(b),'sha256':sha(b)})
    assert not set(pins).intersection(x['path'] for x in sources)
    plan = {'schema':'hepta.train64.joint-safe-q-plan.v1','status':'SEALED_BEFORE_SAFE_ENUMERATION',
            'frozen_utc':datetime.now(timezone.utc).isoformat(),'remote_directory':str(REMOTE),
            'inputs':[pins[k]for k in sorted(pins)],'sources':sources,
            'prerequisite_ndu_readback_status':'PASS','prerequisite_ndu_result_sha256':sha(ndu_result_raw),
            'prerequisite_ndu_plan_sha256':sha(ndu_plan_raw),'expected_native_states':29215,
            'expected_augmented_states':199931,'warm_start':'none; original 608e only',
            'prior_325a_read_for_retained_evidence_validation_only':True,
            'optimizer_calls_maximum':1,'new_draws':0,'model_calls_in_compilation':0,
            'fresh64_accessed':False,'blind256_accessed':False,
            'limits':{'parent_cpu_soft_seconds':360,'parent_cpu_hard_seconds_including_cleanup':380,
                      'wall_seconds':420,'outer_timeout_seconds':450,
                      'address_space_bytes':2147483648,'threads':1,'solver_time_seconds':60,
                      'initial_free_bytes':268435456,'output_cap_bytes':134217728,
                      'final_receipt_reserve_bytes':16777216,'filesystem_reserve_bytes':67108864},
            'final_delta':'1/1048576','internal_delta':'1/524288','per_Q_roundoff':'1/34359738368',
            'Linf_budget':16,'L1_budget':128,
            'target_selection':'highest exact min(linear lower,NDU c0 lower) among strict-positive joint-safe roots; tie ordinal/action ascending',
            'no_target_behavior':'retain every root legal action interval and exclusion reason; no solve/forward',
            'native_dispatch_only_if':'EXACT_PROPOSAL_REQUIRES_NATIVE and eligible_for_native and exact gate and unchanged inputs'}
    b = (json.dumps(plan,sort_keys=True,indent=2)+'\n').encode()
    with (HERE/'PLAN.json').open('xb') as f:
        f.write(b)
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer,mode='w:gz') as archive:
        for name in names+['PLAN.json']:
            raw = (HERE/name).read_bytes();info=tarfile.TarInfo(name)
            info.size=len(raw);info.mode=0o600;info.mtime=0
            archive.addfile(info,io.BytesIO(raw))
    packed=buffer.getvalue()
    with (HERE/'source.tar.gz').open('xb') as f:f.write(packed)
    stage={'remote':str(REMOTE),'files':names+['PLAN.json'],'bytes':len(packed),'sha256':sha(packed),
           'base64':base64.b64encode(packed).decode(),'plan_sha256':sha(b)}
    with (HERE/'STAGE.json').open('x') as f:f.write(json.dumps(stage,sort_keys=True)+'\n')
    print(json.dumps({k:v for k,v in stage.items()if k!='base64'},sort_keys=True))
    print(json.dumps({'input_count':len(pins),'source_count':len(sources),
                      'safe_sets_enumerated':False,'target_selected':False,'optimizer_calls':0,'model_calls':0}))


if __name__=='__main__':
    main()
