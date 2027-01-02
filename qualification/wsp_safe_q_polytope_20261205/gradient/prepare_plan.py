"""Seal the first comparator execution; no candidate or gradient is computed."""
import hashlib
import json
from datetime import datetime,timezone
from pathlib import Path

HERE=Path(__file__).resolve().parent
SAFE=Path('/home/qian-qi/.local/state/wsp-train64-safe-action-q-20261204-v1')
FEATURE=Path('/home/qian-qi/.local/state/wsp-train64-features-20261204-v3')


def pin(p):
    b=p.read_bytes();return {'path':str(p),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}


def main():
    target=SAFE/'output/SAFE_SET_AND_TARGET_SEAL.json'
    seal=json.loads(target.read_text())
    assert pin(target)['sha256']=='87994bc07557e60bff25a635397c7314484cafe330885293ef3babd83037b3b1'
    numerical=pin(SAFE/'output/NUMERICAL_LP.npz')
    assert numerical['sha256']=='f668ed350a8af339f2212ad9fcc96e32397b0e1a9cd50f24a1f1ad55c581bd80'
    assert numerical['bytes']==5369436
    expected=[seal['descriptions'],seal['hidden']]
    for e in expected:assert pin(Path(e['path']))==e
    original=pin(FEATURE/'artifacts/TRAINED_MODEL.json')
    assert original['sha256']=='608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937'
    extraction_path=FEATURE/'extraction/RESULT.json';extraction=json.loads(extraction_path.read_text())
    assert pin(extraction_path)['sha256']=='0cd5ee7a7988fd7426732e3ef8a939ef8f9495b3921d14198a7386776a10bbb5'
    responses=[]
    for call in extraction['calls']:
        e=call['response'];assert pin(Path(e['path']))==e;responses.append(e)
    assert len(responses)==32
    inputs=[pin(target),numerical,*expected,original,pin(extraction_path),*responses]
    sources=[pin(HERE/name) for name in ('PLAN.md','train_once.py','math_controls.py','CONTROL_RESULT.json','prepare_plan.py','math_controls_v1.py','CONTROL_FAILURE_V1.json','math_controls_v2.py','CONTROL_FAILURE_V2.json','CONTROL_RESULT_PRE_BYTE_BINDING.json')]
    control=json.loads((HERE/'CONTROL_RESULT.json').read_text())
    assert control['status']=='PASS' and control['source_sha256']==pin(HERE/'train_once.py')['sha256']
    value={'schema':'hepta.safe-q.matched-training-plan.v1','status':'SEALED_BEFORE_FIRST_TRAINING_STEP',
        'created_utc':datetime.now(timezone.utc).isoformat(),'inputs':inputs,'sources':sources,
        'source_of_training_labels':'previously frozen safe baseline-advantage system, original TRAIN64',
        'lp_solution_candidate_and_duals_excluded':True,'gradient_methods':['fista','adam'],
        'allowed_parameters':147,'fixed_parameters':4177,'new_model_calls_in_training':0,
        'fresh64_accessed':False,'new_draws':0,'training_steps_per_method_cap':50000,
        'training_cpu_seconds_per_method_cap':180,'training_wall_seconds_per_method_cap':240,
        'whole_job_cpu_seconds':450,'whole_job_wall_seconds':600,'memory_bytes':2147483648}
    b=(json.dumps(value,sort_keys=True,indent=2)+'\n').encode()
    with (HERE/'PLAN.json').open('xb') as f:f.write(b)
    print(json.dumps({'status':value['status'],'plan':pin(HERE/'PLAN.json'),'inputs':len(inputs),'sources':len(sources),'new_gradient_steps':0}))


if __name__=='__main__':main()
