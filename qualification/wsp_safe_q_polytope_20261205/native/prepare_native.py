"""Freeze the one existing accepted proposal and the native runner source."""
from datetime import datetime, timezone
from pathlib import Path
import base64
import hashlib
import io
import json
import tarfile

HERE=Path(__file__).resolve().parent
LOCAL=HERE.parent
COMPILED=Path('/home/qian-qi/.local/state/wsp-train64-safe-action-q-20261204-v1')
REMOTE=Path('/home/qian-qi/.local/state/wsp-train64-safe-action-native-20261204-v1')


def sha(raw):return hashlib.sha256(raw).hexdigest()


def main():
    compilation_raw=(LOCAL/'COMPILE_RESULT.json').read_bytes()
    plan_raw=(LOCAL/'PLAN.json').read_bytes()
    target_raw=(LOCAL/'SAFE_SET_AND_TARGET_SEAL.json').read_bytes()
    assert sha(compilation_raw)=='4e9ad6088d312ba13144a2745500a2fd30aa9ad8bec4ac133f4ba8512f15c39f'
    assert sha(plan_raw)=='f234351fb2c71e0b549f4b5db3ab199a9c66c753f7845f66b0f7ee9270d3c1e4'
    assert sha(target_raw)=='87994bc07557e60bff25a635397c7314484cafe330885293ef3babd83037b3b1'
    compilation=json.loads(compilation_raw);previous=json.loads(plan_raw);target=json.loads(target_raw)
    assert compilation['status']=='EXACT_PROPOSAL_REQUIRES_NATIVE' and compilation['eligible_for_native'] is True
    assert compilation['final_exact_gate']['pass'] is True and compilation['inputs_unchanged'] is True
    assert compilation['new_model_calls']==0 and compilation['optimizer_calls']==1
    assert compilation['proposal']['model']['sha256']=='325a1392ac45edc45319a6640c38d3257ecba695388550850fb529d6a618d747'
    assert sha((HERE/'native_once.py').read_bytes())=='9d24d252ac4074cb4a5ef795528d8c4b7c1553ee139ee87b869631a9412567a2'
    pins={}
    def add(value):
        value={k:value[k] for k in ('path','bytes','sha256')}
        assert value['path'].startswith('/')
        if value['path'] in pins:assert pins[value['path']]==value
        pins[value['path']]=value
    for item in previous['inputs']+previous['sources']:add(item)
    for path,raw in [(COMPILED/'PLAN.json',plan_raw),(COMPILED/'output/RESULT.json',compilation_raw),
                     (COMPILED/'output/SAFE_SET_AND_TARGET_SEAL.json',target_raw)]:
        add({'path':str(path),'bytes':len(raw),'sha256':sha(raw)})
    for item in [compilation['proposal']['model'],compilation['target_seal'],compilation['full_solver_output'],
                 compilation['numerical_lp'],compilation['exact_slacks'],target['descriptions'],target['hidden']]+target['safe_actions']:
        add(item)
    names=['native_once.py','independent_graph.py','owned_cleanup.py','PLAN.md','prepare_native.py']
    sources=[]
    for name in names:
        raw=(HERE/name).read_bytes()
        if name.endswith('.py'):compile(raw,str(HERE/name),'exec')
        sources.append({'path':str(REMOTE/name),'bytes':len(raw),'sha256':sha(raw)})
    assert not set(pins).intersection(x['path'] for x in sources)
    final={'schema':'hepta.train64.safe-action-native-plan.v1','frozen_utc':datetime.now(timezone.utc).isoformat(),
           'inputs':[pins[k] for k in sorted(pins)],'sources':sources,'remote':str(REMOTE),
           'candidate_sha256':compilation['proposal']['model']['sha256'],'target':target['target'],
           'native_calls':32,'worlds':64,'states_expected':29215,'optimizer_calls':0,'new_draws':0,'fresh64_accessed':False,
           'limits':{'parent_cpu_seconds':120,'parent_wall_seconds':180,'outer_timeout_seconds':210,
                     'parent_address_space_bytes':1073741824,'child_cpu_seconds':35,'child_wall_seconds':35,
                     'child_address_space_bytes':1073741824,'child_stream_limit_bytes':8388608,
                     'output_directory_budget_bytes':536870912,'final_reserve_bytes':67108864,'threads':1},
           'qualification_requires':'Complete64; all native states nonnegative and mean strictly positive; independently reconstructed safe policy/target, exact constraints and DP gates.'}
    raw=(json.dumps(final,indent=2,sort_keys=True)+'\n').encode()
    with (HERE/'PLAN.json').open('xb') as stream:stream.write(raw)
    memory=io.BytesIO()
    with tarfile.open(fileobj=memory,mode='w:gz') as archive:
        for name in names+['PLAN.json']:
            data=(HERE/name).read_bytes();entry=tarfile.TarInfo(name);entry.size=len(data);entry.mode=0o600;entry.mtime=0
            archive.addfile(entry,io.BytesIO(data))
    blob=memory.getvalue()
    with (HERE/'source.tar.gz').open('xb') as stream:stream.write(blob)
    stage={'remote':str(REMOTE),'bytes':len(blob),'sha256':sha(blob),'files':names+['PLAN.json'],
           'base64':base64.b64encode(blob).decode(),'plan_sha256':sha(raw)}
    with (HERE/'STAGE.json').open('x') as stream:stream.write(json.dumps(stage,sort_keys=True)+'\n')
    print(json.dumps({k:v for k,v in stage.items() if k!='base64'},sort_keys=True))
    print(json.dumps({'inputs':len(pins),'sources':len(sources),'forward_calls_started':0},sort_keys=True))


if __name__=='__main__':main()
