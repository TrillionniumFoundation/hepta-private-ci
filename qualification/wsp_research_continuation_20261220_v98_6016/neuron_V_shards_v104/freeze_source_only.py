"""Freeze V algorithm/control preparation only; actual E union is still required."""
from pathlib import Path
import ast,hashlib,json,os
HERE=Path(__file__).resolve().parent
EBASE=Path('/tmp/wsp601614-neuron-shards-v103')
PARENT=Path('/workspace/scratch/601614ff46a5/neuron_runtime_image_contract_v102_owned_r2/source_candidate')
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def save(p,x):
    b=x if isinstance(x,bytes) else (json.dumps(x,sort_keys=True,indent=2)+'\n').encode()
    with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
    assert p.read_bytes()==b
def main():
    eraw=(EBASE/'PROTOCOL_FROZEN.json').read_bytes()
    assert pin(eraw)=={'bytes':21044,'sha256':'0241005af3677db985c31adb4ee8d3d584c00aa921fec2be0d66e87f2f29a112'}
    ep=json.loads(eraw);raw=(PARENT/'PROTOCOL_FROZEN.json').read_bytes()
    assert pin(raw)==ep['parent_protocol'];original=json.loads(raw)
    own={}
    for name,expected in original['own_source_members'].items():
        original_bytes=(PARENT/name).read_bytes();assert pin(original_bytes)==expected
        p=HERE/'source'/name
        if name=='verify_once.py':value=p.read_bytes()
        else:value=original_bytes;save(p,value)
        ast.parse(value);own[name]=pin(value)
    for name in ('verification_scope.py','shard_contract.py'):
        b=(HERE/'source'/name).read_bytes();ast.parse(b);own[name]=pin(b)
    assert len(own)==12
    template=(EBASE/'CLOUD_TEMPLATE.py').read_bytes();save(HERE/'CLOUD_TEMPLATE.py',template)
    caps=json.loads((HERE/'CAPS_SOURCE_ONLY.json').read_bytes())
    assert sum(caps['slice_caps']['exact_basic_operations'])+caps['summary_exact_operations_reserved']==5000000
    for key in ('terminal_contributions','forward_cost_mass_contributions','created_state_cost_buckets'):
        assert sum(caps['slice_caps'][key])==2000000
    names=['BOOT.json','RUNTIME_BEFORE.json','RUNTIME_AFTER.json','RESULT.json','FINALIZATION.json',
        'IMAGE_FD_BEFORE.jsonl','IMAGE_FD_AFTER.jsonl']
    names+=['VERIFICATION_PART_%02d.bin'%i for i in range(8)]+['VERIFICATION_INDEX.json','SHARD_ROOT_METRICS.json.zlib']
    assert len(names)==17
    protocol={'schema':'fresh64-whole-world-V-successor-v104-v1','namespace':'wsp601614/fixed5520-v104-world-V',
        'original_protocol':pin(raw),'E_protocol':pin(eraw),'G_upstream':ep['G_upstream'],
        'model_pins':ep['model_pins'],'history_pin':ep['history_pin'],
        'world_partition_canonical_sha256':ep['world_partition_canonical_sha256'],
        'original_source_members':ep['original_source_members'],'own_source_members':own,
        'runtime_image_contract_id':ep['runtime_image_contract_id'],'budgets_per_shard':ep['budgets_per_shard'],
        'statistics_unchanged':ep['statistics_unchanged'],'caps':caps,'artifact_names':names,
        'V_shard_keys':['wsp601614-fresh64-v104-three-v-%02d'%i for i in range(6)],
        'requires_complete_actual_E_union':True,'V_DP_total':384,'V_PMF_total':384,
        'V_combined_attribution_total':128,'new_Actor_entropy_solver_calls':0,
        'confirmation_statistics_calls_per_V_shard':0,'complete64_summary_calls_after_all_V':1,
        'same_original_world_frame_schema':True,'no_failed_E_prefix_or_partial_cohort_adoption':True,
        'source_preparation_only':True,'actual_upstream_binding_not_yet_available':True}
    save(HERE/'PROTOCOL_FROZEN.json',protocol)
    files=[]
    for p in sorted(HERE.rglob('*')):
        if not p.is_file() or p.is_symlink():continue
        parts=p.relative_to(HERE).parts
        if parts[0].startswith('pre_') or '__pycache__' in parts or p.name in ('SOURCE_FREEZE.json','READY_SOURCE_REVIEW.json'):continue
        if p.suffix=='.py':ast.parse(p.read_bytes())
        files.append({'name':str(p.relative_to(HERE)),**pin(p.read_bytes())})
    save(HERE/'SOURCE_FREEZE.json',{'schema':'V104-pending-actual-input-source-freeze-v1','files':files,
        'new_Actor_DP_entropy_calls':0,'actual_V_source_or_requests_generated':False})
    save(HERE/'READY_SOURCE_REVIEW.json',{'schema':'V104-algorithm-and-binding-source-ready-v1',
        'source_freeze':pin((HERE/'SOURCE_FREEZE.json').read_bytes()),'protocol':pin((HERE/'PROTOCOL_FROZEN.json').read_bytes()),
        'pending':'all six qualified E shards, one E union and actual private input/source request binding',
        'no_placeholder_actual_inputs':True,'no_scientific_execution':True})
    print(json.dumps({'source_files':len(files),'bytes':sum(x['bytes'] for x in files),'V_DP_Actor_calls':0,
        'ready':pin((HERE/'READY_SOURCE_REVIEW.json').read_bytes())},sort_keys=True))
if __name__=='__main__':main()
