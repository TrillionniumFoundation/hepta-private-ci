"""Seal this selected candidate and native qualification; metadata only."""
from datetime import datetime,timezone
import ast,base64,gzip,hashlib,io,json
from pathlib import Path
import tarfile

HERE=Path(__file__).resolve().parent
PRIMARY=Path('/tmp/neuron_audit_joint_safe_20261205_v1')
MAP=Path('/tmp/neuron_audit_joint_target_map_20261205_v2')
REMOTE='/home/qian-qi/.local/state/wsp-train64-joint-safe-native-20261205-v1'
REMOTE_PRIMARY='/home/qian-qi/.local/state/wsp-train64-joint-safe-q-20261205-v1'
REMOTE_MAP='/home/qian-qi/.local/state/wsp-train64-joint-target-map-20261205-v2'


def sha(raw):return hashlib.sha256(raw).hexdigest()
def pin(path,remote):
    raw=path.read_bytes();return {'path':remote,'bytes':len(raw),'sha256':sha(raw)}
def save(name,value):
    raw=(json.dumps(value,sort_keys=True,separators=(',',':'))+'\n').encode()
    with (HERE/name).open('xb') as f:f.write(raw)
    return raw


def main():
    primary=json.loads((PRIMARY/'PLAN.json').read_bytes());seal=json.loads((PRIMARY/'SAFE_SET_AND_TARGET_SEAL.json').read_bytes())
    mp=json.loads((MAP/'PLAN.json').read_bytes());result=json.loads((MAP/'RESULT.json').read_bytes())
    assert sha((MAP/'RESULT.json').read_bytes())=='85a53ead6e462a9de2226b3237ba2d9ec1cf861dec7e71290475aa162d4e34c9'
    assert result['status']=='COMPLETE_EXACT_PROPOSAL_REQUIRES_NATIVE' and result['inputs_unchanged'] and result['native_eligible']
    assert result['new_optimizer_calls']==24 and len(result['targets'])==25
    selected=result['targets'][result['selected_target_index']]
    assert selected==[r for r in result['targets'] if r['status']=='EXACT_PROPOSAL_REQUIRES_NATIVE'][0]
    assert selected['candidate']['sha256']=='1baf14262fae5adb2bfdbfe4e8dca6332492b644612ac4f97cf29fd1b6ed1ead'
    inputs={}
    for p in primary['inputs']+primary['sources']+mp['inputs']+mp['sources']+seal['safe_actions']:
        if p['path'] in inputs:assert p==inputs[p['path']]
        inputs[p['path']]=p
    additional=[pin(PRIMARY/'PLAN.json',REMOTE_PRIMARY+'/PLAN.json'),pin(PRIMARY/'RESULT.json',REMOTE_PRIMARY+'/output/RESULT.json'),
                pin(PRIMARY/'SAFE_SET_AND_TARGET_SEAL.json',REMOTE_PRIMARY+'/output/SAFE_SET_AND_TARGET_SEAL.json'),
                pin(MAP/'PLAN.json',REMOTE_MAP+'/PLAN.json'),pin(MAP/'RESULT.json',REMOTE_MAP+'/output/RESULT.json'),
                result['selection'],result['target_map_seal'],selected['candidate'],selected['target_constraints'],selected['exact_slacks']]
    for p in additional:
        if p['path'] in inputs:assert p==inputs[p['path']]
        inputs[p['path']]=p
    names=['PLAN.md','PRESEAL_REVIEW.md','native_once.py','derive_native.py','prior_linear_native_once.py','NATIVE_DERIVATION.patch',
           'independent_graph.py','independent_ndu.py','joint_ndu.py','owned_cleanup.py','prepare_plan.py']
    for name in names:
        if name.endswith('.py'):ast.parse((HERE/name).read_text())
    plan={'schema':'hepta.joint-safe.selected-candidate-native-plan.v1','status':'SEALED_BEFORE_NATIVE',
          'frozen_utc':datetime.now(timezone.utc).isoformat(),'remote_directory':REMOTE,
          'complete_map_plan_sha256':sha((MAP/'PLAN.json').read_bytes()),'complete_map_result_sha256':sha((MAP/'RESULT.json').read_bytes()),
          'selected_target_index':selected['index'],'selected_target':selected['target'],'candidate':selected['candidate'],
          'candidate_changed_words':91,'protected_neural_words':4177,'linear_calls':32,'NDU_calls':32,'native_states':29215,'augmented_states':199931,
          'new_optimizer_calls':0,'new_draws':0,'fresh64_accessed':False,'blind256_accessed':False,
          'candidate_switch_after_native_result':False,'full_runtime_owner_qualified':False,
          'inputs':sorted(inputs.values(),key=lambda p:p['path']),
          'sources':[pin(HERE/name,REMOTE+'/'+name) for name in names],
          'limits':{'parent_CPU_soft_seconds':360,'parent_CPU_hard_seconds_including_cleanup':390,'wall_seconds':450,
                    'external_timeout_seconds':480,'parent_address_space_bytes':2*1024**3,
                    'child_CPU_seconds_each':35,'child_wall_seconds_each':40,'child_address_space_bytes':1024**3,
                    'child_output_file_bytes_each':8*1024**2,'initial_free_bytes':512*1024**2,
                    'evidence_bytes':256*1024**2,'per_call_final_reserve_bytes':64*1024**2}}
    raw=save('PLAN.json',plan)
    stream=io.BytesIO()
    with tarfile.open(fileobj=stream,mode='w') as tar:
        for name in names+['PLAN.json']:
            b=(HERE/name).read_bytes();m=tarfile.TarInfo(name);m.size=len(b);m.mode=0o600;m.mtime=0;tar.addfile(m,io.BytesIO(b))
    archive=gzip.compress(stream.getvalue(),mtime=0);(HERE/'source.tar.gz').write_bytes(archive)
    stage={'remote':REMOTE,'plan_sha256':sha(raw),'bytes':len(archive),'sha256':sha(archive),'files':names+['PLAN.json'],
           'base64':base64.b64encode(archive).decode()}
    save('STAGE.json',stage)
    print(json.dumps({k:v for k,v in stage.items() if k!='base64'},sort_keys=True))
    print('input_pins',len(inputs),'input_bytes',sum(p['bytes'] for p in inputs.values()))


if __name__=='__main__':main()
