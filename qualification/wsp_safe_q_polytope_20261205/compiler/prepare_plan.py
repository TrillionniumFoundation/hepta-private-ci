"""Seal source and existing provenance only; never open actual graph responses."""
from datetime import datetime, timezone
from pathlib import Path
import base64
import hashlib
import io
import json
import tarfile

HERE = Path(__file__).resolve().parent
WORK = HERE.parents[1]
FEATURE = Path('/home/qian-qi/.local/state/wsp-train64-features-20261204-v3')
REMOTE = Path('/home/qian-qi/.local/state/wsp-train64-safe-action-q-20261204-v1')


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    original = WORK/'wsp_train64_representation_20261204/extraction_evidence_v3'
    feature_freeze_raw = (original/'EXECUTION_FREEZE.json').read_bytes()
    feature_result_raw = (original/'RESULT.json').read_bytes()
    feature_freeze = json.loads(feature_freeze_raw)
    feature_result = json.loads(feature_result_raw)
    assert digest(feature_result_raw) == '0cd5ee7a7988fd7426732e3ef8a939ef8f9495b3921d14198a7386776a10bbb5'
    assert feature_result['freeze']['sha256'] == digest(feature_freeze_raw)
    assert feature_freeze['source_identity']['implementation_sha256'] == '052673d78d67935a838974e5716b99763188de4f244746ad9a9d17fa4d2ebeb1'
    charge = HERE.parent/'train64_charge_independent_20261204'
    predecessor_raw = (charge/'RESULT.json').read_bytes()
    assert digest(predecessor_raw) == 'ab3cdf70fc25dd41fc39637d2075829c5ad972a3546e944157a38f6e5a8acd3a'
    predecessor = json.loads(predecessor_raw)
    assert predecessor['status'] == 'PASS' and predecessor['inputs_unchanged']
    original_charge_freeze = json.loads((charge/'original_metadata/EXECUTION_FREEZE.json').read_bytes())
    pins = {}
    def add(value):
        value = {k:value[k] for k in ('path','bytes','sha256')}
        assert value['path'].startswith('/')
        if value['path'] in pins:
            assert pins[value['path']] == value
        pins[value['path']] = value
    for entry in original_charge_freeze['inputs']:
        add(entry)
    for name,raw in [('EXECUTION_FREEZE.json',feature_freeze_raw),('RESULT.json',feature_result_raw)]:
        add({'path':str(FEATURE/'extraction'/name),'bytes':len(raw),'sha256':digest(raw)})
    for entry in feature_freeze['schedules']+[feature_freeze['binary'],feature_freeze['model'],feature_freeze['reference'],feature_freeze['stage_plan']]:
        add(entry)
    for entry in feature_freeze['source_identity']['files']:
        add({**entry,'path':str(FEATURE/'reader-stage'/entry['path'])})
    for call in feature_result['calls']:
        for key in ('request','response'):
            add(call[key])
    predecessor_pin = {'path':'/home/qian-qi/.local/state/wsp-train64-charge-independent-20261204-v1/RESULT.json',
                       'bytes':len(predecessor_raw),'sha256':digest(predecessor_raw)}
    add(predecessor_pin)
    names = ['compile_once.py','safe_algebra.py','independent_graph.py','math_controls.py','CONTROL_PLAN.json','CONTROL_RESULT.json',
             'THEOREM.md','PROTOCOL_DRAFT.md','PARAMETER_DOMAIN_DRAFT.json','PLAN.md','PRESEAL_REVIEW.md','prepare_plan.py']
    sources = []
    for name in names:
        raw = (HERE/name).read_bytes()
        if name.endswith('.py'):
            compile(raw,str(HERE/name),'exec')
        sources.append({'path':str(REMOTE/name),'bytes':len(raw),'sha256':digest(raw)})
    assert not set(pins).intersection(x['path'] for x in sources)
    plan = {'schema':'hepta.train64.safe-action-q-plan.v1','status':'SEALED_BEFORE_SAFE_ENUMERATION',
            'frozen_utc':datetime.now(timezone.utc).isoformat(),'remote_directory':str(REMOTE),
            'inputs':[pins[k] for k in sorted(pins)],'sources':sources,
            'prerequisite_charge_audit_status':'PASS','prerequisite_charge_audit':predecessor_pin,
            'optimizer_calls':1,'warm_start':'none','new_draws':0,'fresh64_accessed':False,
            'limits':{'parent_cpu_seconds':180,'wall_seconds':240,'outer_timeout_seconds':270,
                      'address_space_bytes':2147483648,'threads':1,'solver_time_seconds':60},
            'final_delta':'1/1048576','internal_delta':'1/524288','per_Q_roundoff':'1/34359738368',
            'Linf_budget':16,'L1_budget':128,'target_selection':'largest exact positive baseline-advantage root lower; tie ordinal, action',
            'native_dispatch_only_if':'EXACT_PROPOSAL_REQUIRES_NATIVE and eligible_for_native and exact gate and unchanged inputs'}
    plan_raw = (json.dumps(plan,indent=2,sort_keys=True)+'\n').encode()
    with (HERE/'PLAN.json').open('xb') as stream:
        stream.write(plan_raw)
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer,mode='w:gz') as archive:
        for name in names+['PLAN.json']:
            raw = (HERE/name).read_bytes()
            entry = tarfile.TarInfo(name)
            entry.size = len(raw)
            entry.mode = 0o600
            entry.mtime = 0
            archive.addfile(entry,io.BytesIO(raw))
    package = buffer.getvalue()
    with (HERE/'source.tar.gz').open('xb') as stream:
        stream.write(package)
    stage = {'remote':str(REMOTE),'files':names+['PLAN.json'],'bytes':len(package),'sha256':digest(package),
             'base64':base64.b64encode(package).decode(),'plan_sha256':digest(plan_raw)}
    with (HERE/'STAGE.json').open('x') as stream:
        stream.write(json.dumps(stage,sort_keys=True)+'\n')
    print(json.dumps({k:v for k,v in stage.items() if k!='base64'},sort_keys=True))
    print(json.dumps({'input_count':len(pins),'source_count':len(sources),'model_calls':0,'optimizer_calls':0,
                      'safe_sets_enumerated':False,'target_selected':False},sort_keys=True))


if __name__ == '__main__':
    main()
