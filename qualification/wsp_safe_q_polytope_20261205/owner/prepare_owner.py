"""Freeze one independent full-owner task; no MCP or model call in preparation."""
from datetime import datetime,timezone
from pathlib import Path
import base64
import hashlib
import io
import json
import tarfile

HERE=Path(__file__).resolve().parent
LOCAL=HERE.parent
REMOTE=Path('/home/qian-qi/.local/state/wsp-train64-safe-action-owner-20261204-v1')
OWNER=Path('/home/qian-qi/work/wsp-fit53-reference-owner-20261204-v1')
FEATURE=Path('/home/qian-qi/.local/state/wsp-train64-features-20261204-v3')
COMPILED=Path('/home/qian-qi/.local/state/wsp-train64-safe-action-q-20261204-v1')
NATIVE=Path('/home/qian-qi/.local/state/wsp-train64-safe-action-native-20261204-v1')


def sha(raw):return hashlib.sha256(raw).hexdigest()


def main():
    prior_plan=json.loads((LOCAL/'native_qualification/PLAN.json').read_bytes())
    native_raw=(LOCAL/'native_qualification/RESULT.json').read_bytes()
    assert sha(native_raw)=='0e9d4518b737c27c7b7c38fcc6f1760d52b85aa0e8039bd1cb4e47e2ce732290'
    native=json.loads(native_raw);assert native['native_quality_qualified'] and native['inputs_unchanged']
    known={p['path']:p for p in prior_plan['inputs']}
    inputs=[]
    for path in [FEATURE/'artifacts/TRAINED_MODEL.json',FEATURE/'artifacts/ENVIRONMENT_REFERENCE.json',COMPILED/'output/PROPOSAL_MODEL.json']:
        inputs.append(known[str(path)])
    for ordinal in range(64):inputs.append(known[str(FEATURE/f'artifacts/TRAIN64_PUBLIC/train_fit53_{ordinal:04d}_PUBLIC.json')])
    inputs.append({'path':str(NATIVE/'output/RESULT.json'),'bytes':len(native_raw),'sha256':sha(native_raw)})
    owner_plan_raw=(HERE/'PRIOR_STDIO_PLAN_V1.json').read_bytes();owner_plan=json.loads(owner_plan_raw)
    inputs.append({'path':str(OWNER/'STDIO_PLAN_V1.json'),'bytes':len(owner_plan_raw),'sha256':sha(owner_plan_raw)})
    inputs.append({'path':owner_plan['binary_path'],'bytes':owner_plan['binary_bytes'],'sha256':owner_plan['binary_sha256']})
    for entry in json.loads((HERE/'OWNER_INPUT_METADATA.json').read_bytes()):
        inputs.append({k:entry[k] for k in ('path','bytes','sha256')})
    assert len(inputs)==len({p['path'] for p in inputs})
    names=['owner_once.py','mcp_transport.py','mcp_transport_prior.py','TRANSPORT_TIMEOUT.patch','owned_cleanup.py','PLAN.md','prepare_owner.py',
           'PRIOR_STDIO_PLAN_V1.json','PRIOR_IMPLEMENTATION_IDENTITY_V2.json','OWNER_INPUT_METADATA.json']
    sources=[]
    for name in names:
        raw=(HERE/name).read_bytes()
        if name.endswith('.py'):compile(raw,str(HERE/name),'exec')
        sources.append({'path':str(REMOTE/name),'bytes':len(raw),'sha256':sha(raw)})
    plan={'schema':'hepta.train64.safe-action-full-owner-plan.v1','frozen_utc':datetime.now(timezone.utc).isoformat(),
          'remote':str(REMOTE),'inputs':inputs,'sources':sources,'worlds':64,'states_expected':29215,
          'owner_tool_calls':1,'model_refits':0,'new_draws':0,'fresh64_accessed':False,
          'limits':{'cpu_quota_percent':100,'memory_bytes':2147483648,'parent_cpu_seconds':600,'wall_seconds':600,
                    'outer_timeout_seconds':660,'non_tool_rpc_timeout_seconds':45,'tool_rpc_timeout_seconds':420,
                    'maximum_pre_effect_elapsed_seconds':120,'owner_numerical_budget_seconds':30,'owner_compensation_window_seconds':360},
          'production_adoption':False,'live_pointer_changed':False}
    raw=(json.dumps(plan,indent=2,sort_keys=True)+'\n').encode()
    with (HERE/'PLAN.json').open('xb') as stream:stream.write(raw)
    memory=io.BytesIO()
    with tarfile.open(fileobj=memory,mode='w:gz') as archive:
        for name in names+['PLAN.json']:
            data=(HERE/name).read_bytes();entry=tarfile.TarInfo(name);entry.size=len(data);entry.mode=0o600;entry.mtime=0
            archive.addfile(entry,io.BytesIO(data))
    blob=memory.getvalue()
    with (HERE/'source.tar.gz').open('xb') as stream:stream.write(blob)
    stage={'remote':str(REMOTE),'files':names+['PLAN.json'],'bytes':len(blob),'sha256':sha(blob),
           'plan_sha256':sha(raw),'base64':base64.b64encode(blob).decode()}
    with (HERE/'STAGE.json').open('x') as stream:stream.write(json.dumps(stage,sort_keys=True)+'\n')
    print(json.dumps({k:v for k,v in stage.items() if k!='base64'},sort_keys=True))


if __name__=='__main__':main()
