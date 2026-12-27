"""No-fit functional qualification on one already frozen TRAIN world."""
import os
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key]='1'
from collections import Counter
from fractions import Fraction as F
import gzip,hashlib,json,sys,time
from pathlib import Path
import numpy as np
B=Path(__file__).resolve().parent;S=B/'bias3_v4';sys.path.insert(0,str(S))
import bias_program as program
import checkpoint_edit as edit
import context
import semantic_actor as scoring
import worlds as w

def main():
    cpu=time.process_time();prior=json.loads((B/'head147/QUALIFICATION_PROTOCOL.json').read_text())
    raw_world=Path(prior['world_path']).read_bytes();assert edit.pin(raw_world)==prior['world']
    record=json.loads(gzip.decompress(raw_world));base=(B/'head147_v3_prepared/MODEL.private.json.gz').read_bytes()
    assert edit.pin(base)=={'bytes':161922,'sha256':'5eb60cd9e3199b635e73f720cd9aa96d68ff0f1dec38460e14904f98aaca76e5'}
    model=edit.decode(base);assert 'nominal_raw' not in model
    ctx,_,own,enumeration=context.load_model_context(model);base_actor=scoring.make_actor(ctx,base,base)
    own=own.__class__(base_actor,ctx);counts=Counter()
    world=w.prepare(ctx,base_actor,own,enumeration,record['public'],model,F(1),counts,teacher=False)
    assert context.canonical(world['states'])==context.canonical(record['states'])
    radius=F('708199901541993/1125899906842624')
    zero,zero_receipt=edit.apply(base,np.zeros((3,49)),radius);assert zero==base
    actors={'e6':base_actor,'zero_bias3':scoring.make_actor(ctx,base,zero)}
    identities={'e6':edit.pin(base)['sha256'],'zero_bias3':edit.pin(zero)['sha256']};receipts={}
    for k,gamma in enumerate(program.GAMMAS):
        recipe=program.program(gamma);saved,receipt=program.apply(base,recipe,radius);label='bias_g'+str(k)
        actors[label]=scoring.make_actor(ctx,base,saved);identities[label]=edit.pin(saved)['sha256']
        receipts[label]={'recipe':recipe,'checkpoint':edit.pin(saved),'edit':receipt}
    actions,qualifications=scoring.family_actions(world,actors,identities,counts)
    assert actions['zero_bias3']==actions['e6'] and qualifications['zero_bias3']['qualified']
    d=np.asarray([1.,1.,0.]);b=np.asarray([0.,3*2.**-55,-1.]);gamma=np.float64(.25)
    old=d+b;changed_bias=b-gamma;changed=d+changed_bias
    assert np.all(changed<=old) and int(np.argmax(old))==0 and int(np.argmax(changed))==1
    actual=[F(float(y))-F(float(x)) for x,y in zip(b,changed_bias)]
    assert actual==[F(-1,4)]*3
    near_tie={'dot':d.tolist(),'before_bias':b.tolist(),'after_bias':changed_bias.tolist(),
        'before_score':old.tolist(),'after_score':changed.tolist(),'actual_bias_delta':list(map(str,actual)),
        'all_scores_nonincreasing':True,'first_argmax_changed':True,
        'meaning':'exactly common saved bias translation can still change the continuation winner after output rounding'}
    names=['bias_program.py','semantic_actor.py','checkpoint_edit.py','context.py','worlds.py']
    names += ['source/'+name for name in ('joint_deploy.py','joint_law.py','joint_task.py','legacy_task.py','planning.py','policy.py','risk_graph.py','risk_summary.py')]
    result={'schema':'hepta-bias3-v4-existing-train-functional-qualification','completed':True,
        'world':prior['world'],'model':edit.pin(base),'physical_states':len(world['states']),
        'augmented_states':len(world['augmented']['keys']),'fixed_gamma_menu':list(map(str,program.GAMMAS)),
        'zero_bytes_identity':True,'zero_receipt':zero_receipt,'programs':receipts,'qualifications':qualifications,
        'all_five_prefix_qualified':all(qualifications['bias_g'+str(k)]['qualified'] for k in range(5)),
        'numerical_near_tie_fixture':near_tie,'counts':dict(counts),'new_world_samples':0,
        'parameter_fit_calls':0,'gradient_calls':0,'test_records_read':False,'quality_objectives_compared':False,
        'sources':{name:edit.pin((S/name).read_bytes()) for name in names},'qualifier_source':edit.pin(Path(__file__).read_bytes()),
        'CPU_seconds':time.process_time()-cpu}
    target=B/'BIAS3_V4_FUNCTIONAL_QUALIFICATION.json'
    with target.open('x') as stream:json.dump(result,stream,indent=2);stream.write('\n')
    print(json.dumps({'completed':True,'prefix':result['all_five_prefix_qualified'],'counts':dict(counts),'CPU_seconds':result['CPU_seconds']}))

if __name__=='__main__':main()
