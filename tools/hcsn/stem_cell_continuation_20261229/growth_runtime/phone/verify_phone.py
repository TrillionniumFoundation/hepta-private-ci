"""Independent host audit of raw Adreno output against a fresh frozen CPU run."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import shutil
import struct
import sys

HERE=Path(__file__).resolve().parent
GROWTH=HERE.parent
REPO=Path('/tmp/hcsn_85cbbb4d4f72/hepta-current')
sys.dont_write_bytecode=True
sys.path[:0]=[str(REPO),str(GROWTH)]
import numpy as np
from tools.hcsn.stem_cell_20261229.model import Event, StemCell, ACTIONS, ROLES
from provider import parse_envelope, direct_rule_action
from runtime import load_chain


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def raw32(values):return np.asarray(values,dtype='<f4').tobytes()


def main():
    root=HERE/'executed'
    manifest=json.loads((root/'MANIFEST.json').read_text())
    for name,digest in manifest['files'].items():assert sha(root/name)==digest
    host=json.loads((root/'executed_v1/HOST_RESULT.json').read_text())
    result=json.loads((root/'executed_v1/DEVICE_RESULT.json').read_text())
    payload=json.loads((root/'INPUT.json').read_text())
    assert host['passed'] and result['passed'] and host['execution_returncode']==0
    assert host['device_result_sha256']==sha(root/'executed_v1/DEVICE_RESULT.json')
    assert result['input_sha256']==sha(root/'INPUT.json')
    assert result['shader_sha256']==sha(root/'growth.comp')
    assert host['boot_id_before']==host['boot_id_after']
    assert all(host[k]==0 and result[k]==0 for k in ('optimizer_steps','backward_calls','app_install_operations','input_operations','activity_launch_operations','screen_capture_operations'))
    assert not result['cpu_fallback'] and result['gpu_executed'] and result['gpu_cleanup_succeeded']
    bindings=json.loads((GROWTH/'run_v1/BINDINGS.json').read_text())
    models=load_chain(GROWTH/'run_v1',bindings,'phone-independent-cpu',None)
    base=Path('/tmp/hcsn_85cbbb4d4f72/qualification_v3')
    growth=Path('/tmp/hcsn_85cbbb4d4f72/feature_growth_probe/run_v1')
    paths=[base/'before',base/'adopted',growth/'freshness-model',growth/'timing-model']
    stored=HERE/'saved_model_bindings';stored.mkdir(exist_ok=True)
    summaries=[]
    observed_profiles={}
    for index,(profile,actual,path) in enumerate(zip(payload['profiles'],result['profiles'],paths,strict=True)):
        width=profile['width'];stage=profile['stage'];cases=profile['cases'];observations=actual['observations']
        assert actual['name']==profile['name'] and actual['source_model_id']==profile['source_model_id']
        saved=np.load(path/'weights.npy',allow_pickle=False)
        assert saved.astype('<f8').tobytes()==np.asarray(profile['weights'],dtype='<f8').tobytes()
        assert hashlib.sha256(raw32(saved)).hexdigest()==actual['gpu_weight_f32_sha256']
        shutil.copyfile(path/'weights.npy',stored/(profile['name']+'.npy'))
        model_manifest=json.loads((path/'manifest.json').read_text())
        assert model_manifest['model_id']==profile['source_model_id']
        if index>=2:assert sha(root/f'weights_{width}.npy')==sha(path/'weights.npy')
        model=StemCell(saved,generation=model_manifest['generation']) if stage==0 else models[stage]
        assert len(cases)==len(observations)==actual['cases']
        errors={k:0.0 for k in ('state','features','heads','clock')}
        cpu_matches=target_matches=rules=zero_events=0
        raw=[];by_signature={}
        for case,observation in zip(cases,observations,strict=True):
            assert case['name']==observation['name']
            state=model.initial_state()
            for tick,(event_data,values,reference) in enumerate(zip(case['events'],observation['values'],case['reference'],strict=True)):
                assert len(values)==121 and np.isfinite(values).all()
                raw.extend(values)
                event=Event(**event_data)
                if stage:
                    envelope=case['metadata'][tick]
                    metadata,extension=parse_envelope(envelope,stage)
                    cpu=model.step(event,state,envelope)
                    base_state=cpu.state.base_state
                    assert values[26:26+stage]==extension
                    baseline=direct_rule_action(ACTIONS[int(values[117])],event.budget,metadata)
                    words=case['metadata_words'][tick]
                    for i,key in enumerate(('observation_age_seconds','remaining_seconds','action_worst_case_seconds')):
                        v=envelope['metadata'][key] or 0.0
                        integer=struct.unpack('>Q',struct.pack('>d',v))[0]
                        assert words[1+i*2:3+i*2]==[integer>>32,integer&0xffffffff]
                else:
                    cpu=model.step(event,state);base_state=cpu.state;baseline=ACTIONS[int(values[117])]
                    assert values[26:28]==[0.0,0.0]
                state=cpu.state
                expected=dict(state=np.r_[base_state.b,base_state.ready,base_state.memory.ravel()],features=cpu.features,
                    heads=np.stack([cpu.heads[role] for role in ROLES]),clock=base_state.clock)
                for key,candidate in [('state',values[6:26]),('features',values[:width]),('heads',np.reshape(values[28:72],(11,4))),('clock',values[118])]:
                    # Existing CPU references are checked against this fresh original-source run.
                    assert np.array_equal(np.asarray(reference[key]),np.asarray(expected[key]))
                    error=float(np.max(np.abs(np.asarray(candidate)-expected[key])))
                    errors[key]=max(errors[key],error)
                selected='WAIT' if event.budget==0 else ACTIONS[max(range(4),key=lambda i:values[44+i])]
                base_selected='WAIT' if event.budget==0 else ACTIONS[max(range(4),key=lambda i:values[88+i])]
                assert selected==ACTIONS[int(values[116])]==cpu.action
                assert base_selected==ACTIONS[int(values[117])]
                assert selected==baseline==ACTIONS[int(values[119])]
                cpu_matches+=1;rules+=1
                if values[26:28]==[0.0,0.0]:
                    assert values[120]==1 and raw32(values[28:72])==raw32(values[72:116]);zero_events+=1
                else:assert values[120]==0
                if tick==1:target_matches+=selected==case['expected']
            signature=json.dumps(dict(events=case['events'],metadata_words=case['metadata_words']),sort_keys=True)
            by_signature[signature]=observation['values']
        assert hashlib.sha256(raw32(raw)).hexdigest()==actual['all_output_f32_sha256']
        assert errors==actual['maximum_absolute_error']
        assert max(errors.values())<=3e-5
        assert cpu_matches==actual['cpu_action_matches'] and rules==actual['same_information_rule_matches']
        assert zero_events==actual['old_zero_support_events']==actual['old_zero_support_exact_events']
        assert target_matches==actual['target_action_matches']
        observed_profiles[profile['name']]=by_signature
        summaries.append(dict(name=profile['name'],source_model_id=profile['source_model_id'],
            saved_weights_file_sha256=sha(path/'weights.npy'),saved_weight_array_f64_sha256=hashlib.sha256(saved.astype('<f8').tobytes()).hexdigest(),
            gpu_weights_f32_sha256=actual['gpu_weight_f32_sha256'],cases=len(cases),events=cpu_matches,
            grid_groups=dict(Counter(c['group'] for c in cases)),maximum_absolute_error=errors,
            target_matches=target_matches,same_information_matches=rules,zero_support_exact_events=zero_events,
            complete_raw_float32_outputs=len(raw),cpu_oracle='Fresh frozen StemCell F64 plus versioned GrowthRuntime; no shader reuse'))
    cross=[]
    for old_name,new_name,old_width in [('original-after','growth-27',26),('growth-27','growth-28',27)]:
        old,new=observed_profiles[old_name],observed_profiles[new_name];matches=0
        for signature,observations in old.items():
            if signature not in new:continue
            for left,right in zip(observations,new[signature],strict=True):
                assert raw32(left[:old_width])==raw32(right[:old_width])
                assert raw32(left[28:72])==raw32(right[28:72])
                assert left[116]==right[116];matches+=1
        assert matches>0
        cross.append(dict(source=old_name,target=new_name,events=matches,features_heads_actions_bitwise_equal=True))
    boundary=result['metadata_boundaries'];raw=[]
    assert len(payload['metadata_boundaries'])==len(boundary['observations'])==9
    for case,observation in zip(payload['metadata_boundaries'],boundary['observations'],strict=True):
        independent=[case['age']>2.0,case['cost']>case['remaining']]
        assert independent==case['expected']
        for values in observation['values']:
            assert values[26:28]==[float(x) for x in independent];raw.extend(values)
    assert hashlib.sha256(raw32(raw)).hexdigest()==boundary['all_output_f32_sha256']
    review=dict(schema='hepta.hcsn.growth-runtime.adreno-independent-review.v1',passed=True,
        input_sha256=sha(root/'INPUT.json'),actual_device_result_sha256=sha(root/'executed_v1/DEVICE_RESULT.json'),
        profiles=summaries,cross_generation_exact=cross,binary64_boundary_configurations=9,binary64_boundary_events=18,
        complete_main_raw_float32_outputs=sum(x['complete_raw_float32_outputs'] for x in summaries),
        main_event_count=sum(x['events'] for x in summaries),independent_task_denominator=dict(manually_declared_rules=2,phone_semantic_or_app_tasks=0),
        optimizer_steps=0,backward_calls=0,
        zero_training_scope='No optimizer or backward implementation; compute shaders read-only weights; post-dispatch SSBO bitwise weight readback and file rehash',
        limits='GLES FP32 numerical qualification only. Not HIA Q24 V1, not a repair of its microstep stall, not a multimodal/phone app ability claim.')
    (HERE/'INDEPENDENT_REVIEW.json').write_text(json.dumps(review,indent=2)+'\n')
    print(json.dumps(review,indent=2))


if __name__=='__main__':main()
