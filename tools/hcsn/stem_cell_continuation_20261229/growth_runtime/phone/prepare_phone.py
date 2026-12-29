"""Bind current saved HCSN weights and raw event/metadata grids for Adreno."""
import hashlib
import json
from pathlib import Path
import shutil
import struct
import sys
import zipfile

HERE=Path(__file__).resolve().parent
GROWTH=HERE.parent
sys.path.insert(0,str(GROWTH))
from provider import canonical, parse_envelope


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def bits(value):
    if value is None:value=0.0
    value=float(value)
    if value==0.0:value=0.0
    raw=struct.unpack('>Q',struct.pack('>d',value))[0]
    return [raw>>32,raw&0xffffffff]


def meta(envelope,stage):
    item=parse_envelope(envelope,stage)
    data=envelope['metadata']
    profile={'legacy-v3':0,'timestamped-v1':1,'timed-action-v1':2}[data['profile']]
    return [profile,*bits(data['observation_age_seconds']),*bits(data['remaining_seconds']),*bits(data['action_worst_case_seconds'])]


def main():
    source=json.loads((GROWTH/'run_v1/gpu_bundle/GPU_INPUT.json').read_text())
    target=HERE/'bundle_v1'
    target.mkdir(exist_ok=False)
    profiles=[]
    for p in source['original_input']['profiles']:
        profiles.append(dict(name='original-'+p['name'],stage=0,width=26,source_model_id=p['model_id'],
            weights=p['weights'],cases=[dict(name=c['name'],group=c['group'],expected=c['expected_action'],
                events=c['events'],metadata_words=[[0]*7,[0]*7],reference=c['reference']) for c in p['cases']]))
    for p in source['growth_models']:
        cases=[]
        for c in p['cases']:
            cases.append(dict(name=c['name'] if 'name' in c else c['partition'],group=c['group'],expected=c['expected'],
                events=[f['event'] for f in c['frames']],metadata=[f['metadata'] for f in c['frames']],
                metadata_words=[meta(f['metadata'],p['stage']) for f in c['frames']],reference=c['reference']))
        profiles.append(dict(name='growth-'+str(26+p['stage']),stage=p['stage'],width=26+p['stage'],
            source_model_id=p['source_model_id'],runtime_cpu_model_id=p['runtime_cpu_model_id'],
            runtime_hia_model_id=p['runtime_hia_model_id'],weights=p['weights'],cases=cases))
    boundary=[]
    for i,b in enumerate(source['metadata_boundaries']):
        words=[2,*bits(b['age']),*bits(b['remaining']),*bits(b['cost'])]
        boundary.append(dict(name='binary64-boundary-'+str(i),expected=b['expected'],age=b['age'],remaining=b['remaining'],cost=b['cost'],
            metadata_words=[words,words],events=[dict(risk=0,evidence=1,progress=0,uncertainty=0,budget=1,dt=0)]*2))
    payload=dict(schema='hepta.hcsn.growth-runtime.adreno-input.v1',profiles=profiles,
        metadata_boundaries=boundary,events_per_case=2,output_stride=121,
        event_fields=['risk','evidence','progress','uncertainty','budget','dt'],
        absolute_error_budget=3e-5,metadata_comparison='exact nonnegative binary64 unsigned bit order on GPU',
        independent_task_denominator=dict(declared_new_rules=2,semantic_real_world_tasks=0),
        original_gpu_input_sha256=sha(GROWTH/'run_v1/gpu_bundle/GPU_INPUT.json'),
        optimizer_steps=0,backward_calls=0)
    (target/'INPUT.json').write_bytes(canonical(payload))
    for name in ['growth.comp','GrowthAdreno.java','phone_host.py']:
        shutil.copyfile(HERE/name,target/name)
    for stage,name in [(1,'freshness-model'),(2,'timing-model')]:
        path=Path('/tmp/hcsn_85cbbb4d4f72/feature_growth_probe/run_v1')/name/'weights.npy'
        shutil.copyfile(path,target/f'weights_{26+stage}.npy')
    names=['INPUT.json','growth.comp','GrowthAdreno.java','phone_host.py','weights_27.npy','weights_28.npy']
    manifest=dict(schema='hepta.hcsn.growth-runtime.adreno-manifest.v1',files={name:sha(target/name) for name in names},
        source_model_28=profiles[-1]['source_model_id'],profiles=[dict(name=p['name'],cases=len(p['cases']),raw_events=2*len(p['cases'])) for p in profiles],
        absolute_error_budget=3e-5,optimizer_steps=0,backward_calls=0)
    (target/'MANIFEST.json').write_text(json.dumps(manifest,indent=2)+'\n')
    path=HERE/'PHONE_INPUT_BUNDLE_V1.zip'
    with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED) as z:
        for name in names+['MANIFEST.json']:z.write(target/name,name)
    print(json.dumps(dict(bundle=str(path),bytes=path.stat().st_size,sha256=sha(path),profiles=manifest['profiles'])))


if __name__=='__main__':main()
