import os
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[key]='1'
from pathlib import Path
from fractions import Fraction as F
from collections import Counter
import gzip,json,sys,time
import numpy as np
B=Path(__file__).resolve().parent;S=B/'head147_v3';sys.path[:0]=[str(S),str(S/'source')]
import context,real_actor,actual_certificate,checkpoint_edit as edit
started,cpu=time.monotonic(),time.process_time()
raw=(B/'head147/BEFORE_CHECKPOINT.private.json.gz').read_bytes();changed=(B/'head147/QUALIFICATION_ONLY_EDITED_CHECKPOINT.private.json.gz').read_bytes()
record=json.loads(gzip.decompress((B/'ls159_run_v1/FIRST_TRAIN_WORLD.private.json.gz').read_bytes()))
ctx,original,_,_=context.load_model_context(edit.decode(raw));indices=[0,len(record['states'])//2,len(record['states'])-1]
states=[record['states'][i] for i in indices];public=record['public'];representations=[];scores=[];masks=[]
for state in states:
    values=tuple(np.asarray(x,dtype=np.float64).copy() for x in original.represent(public,state))
    for array in values:array.flags.writeable=False
    representations.append(values);scores.append(original.predict(public,state)['q']);masks.append(ctx.legal(public,state))
e6=bytes(int(np.argmax(np.where(mask,q,-np.inf))) for mask,q in zip(masks,scores))
world={'public':public,'states':states,'representations':representations,'base_scores':np.asarray(scores),'law':{'masks':masks},'e6':e6,'augmented':{'keys':[(i,F(0)) for i in range(3)]}}
actors={label:real_actor.make_actor(ctx,raw,payload) for label,payload in [('e6',raw),('edited',changed),('same_edit',changed),('zero147',raw)]}
ids={label:edit.pin(payload)['sha256'] for label,payload in [('e6',raw),('edited',changed),('same_edit',changed),('zero147',raw)]}
counts=Counter();actions=real_actor.family_actions(world,actors,ids,counts)
assert actions['e6']==actions['zero147'] and actions['edited']==actions['same_edit']
assert counts['checkpoint_world_evaluations']==2 and counts['identical_checkpoint_action_reuses']==2
G=np.repeat(np.eye(49)[None,:,:],3,axis=0);rhs=np.zeros((3,49));rhs[0,0]=.5;delta=[[F(0)]*49 for _ in range(3)];delta[0][0]=F(1,2)+F(1,2**55)
certificate=actual_certificate.certificate(G,rhs,.25,F(1),F(1,2),delta,0.)
assert F(certificate['objective'])==F(1,2**110) and F(certificate['norm_squared'])>F(1,4)
result={'completed':True,'base':edit.pin(raw),'fixed_qualification_candidate':edit.pin(changed),'sources':{str(p.relative_to(S)):edit.pin(p.read_bytes()) for p in sorted(S.rglob('*.py'))},
    'counts':dict(counts),'setup_original_Actor_predictions':3,'setup_represent_calls':3,'certificate':certificate,'exact_realized_delta_not_rounded_to_F64':True,
    'new_worlds':0,'new_parameter_fits':0,'test_records_read':False,'quality_improvement_claimed':False,'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-started}
with (S/'BACKEND_QUALIFICATION.json').open('x') as stream:json.dump(result,stream,indent=2);stream.write('\n')
print(json.dumps({'completed':True,'counts':dict(counts),'CPU_seconds':result['CPU_seconds']}))
