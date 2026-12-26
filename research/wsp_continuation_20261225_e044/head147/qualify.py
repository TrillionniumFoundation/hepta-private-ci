"""Functional qualification: preset edits and existing training-world states."""
import os
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[key]='1'
from fractions import Fraction as F
import gzip,json
from pathlib import Path
import sys,time
import numpy as np
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
sys.path[:0]=[str(BASE/'ls159'),str(BASE/'ls159/source')]
import context
import worlds as w
import checkpoint_edit as edit
import terminal_teacher as target


def frozen():
    p=json.loads((HERE/'QUALIFICATION_PROTOCOL.json').read_text())
    for name,ident in p['sources'].items():assert edit.pin((HERE/name).read_bytes())==ident
    for name,ident in p['dependency_sources'].items():assert edit.pin((BASE/'ls159'/name).read_bytes())==ident
    raw=Path(p['checkpoint_path']).read_bytes();assert edit.pin(raw)==p['checkpoint']
    world=Path(p['world_path']).read_bytes();assert edit.pin(world)==p['world']
    return p,raw,json.loads(gzip.decompress(world))


def raw_world(record):
    law={'n':len(record['states']),'masks':record['masks'],'edges':[[None if row is None else [(F(p),j,F(c)) for p,j,c in row] for row in state] for state in record['edges']]}
    keys=[(i,F(f)) for i,f in record['augmented_keys']];index={key:i for i,key in enumerate(keys)}
    return {'law':law,'posterior':list(map(F,record['posterior'])),'augmented':{'keys':keys,'index':index,'edges':w.risk.rebind(law,keys,index)},'out':np.asarray(record['out'])}


def synthetic(sigmoid):
    keys=[(0,F(0)),(1,F(1,20))];edges=[[None,None,[(F(1),1,F(1,20))],None,None,None],[None]*6]
    law={'n':2,'masks':[[True,False,True,False,True,True],[True,False,False,False,True,True]],'edges':edges}
    world={'law':law,'posterior':[F(1,2),F(3,5)],'augmented':{'keys':keys,'index':{k:i for i,k in enumerate(keys)},'edges':edges},'out':np.asarray([[0.,0.,0.,0.],[0.,0.,0.,np.log(9.)]])}
    rows=[]
    for price,calls in [(F(0),2),(F(1,64),2),(F(1,25),1),(F(1,16),1),(F(1,4),1)]:
        result=target.compile_teacher(world,sigmoid,F(1),price);pmf=w.evaluate(world,result['actions'])
        assert result['root']==w.risk.support_value(pmf,F(1))-price*pmf['calls']
        assert pmf['calls']==calls and result['actions'][0]==(2 if calls==2 else 0)
        if price==F(1,25):assert result['targets'][0][1]==0 and result['actions'][0]==0
        rows.append({'price':str(price),'root':str(result['root']),'calls':str(pmf['calls']),'actions':list(result['actions']),'exact_argmax_checks':result['exact_argmax_checks']})
    law['masks'][1][5]=False;masked=target.compile_teacher(world,sigmoid,F(1),F(0))
    assert masked['terminal_actions'][1]==0 and masked['actions'][1]==0
    return {'prices':rows,'masked_highest_terminal_rejected':True}


def same_words(a,b):return np.array_equal(np.asarray(a,dtype='<f8').view('u8'),np.asarray(b,dtype='<f8').view('u8'))


def main():
    started,cpu=time.monotonic(),time.process_time();p,raw,record=frozen();radius=F(p['radius'])
    base=edit.decode(raw);ctx,actor,_,_=context.load_model_context(base)
    zero,zero_receipt=edit.apply(raw,np.zeros((3,49)),radius);assert zero==raw
    _,zero_actor,_,_=context.load_model_context(edit.decode(zero))
    delta=np.zeros((3,49))
    for row,col,power,sign in p['fixed_delta_coordinates']:delta[row,col]=sign*2.**power
    changed,changed_receipt=edit.apply(raw,delta,radius);assert changed_receipt['changed_saved_coordinates']==3
    _,changed_actor,_,_=context.load_model_context(edit.decode(changed))
    rows=[]
    for i in (0,len(record['states'])//2,len(record['states'])-1):
        state=record['states'][i];public=record['public'];before=actor.predict(public,state);z=zero_actor.predict(public,state);after=changed_actor.predict(public,state)
        assert same_words(target.original_scores(record['out'][i],actor.sigmoid),before['q'])
        assert ctx.legal(public,state)==record['masks'][i]
        for key in ('q','belief','mass','bank','logit'):assert same_words(before[key],z[key])
        for key in ('belief','mass','bank','logit'):assert same_words(before[key],after[key])
        assert same_words(np.asarray(before['q'])[[0,4,5]],np.asarray(after['q'])[[0,4,5]])
        assert not same_words(before['q'],after['q'])
        mask=ctx.legal(public,state);action=int(np.argmax(np.where(mask,after['q'],-np.inf)))
        rows.append({'physical_state':i,'old_q':before['q'],'new_q':after['q'],'legal':mask,'new_action':action})
    tiny=np.zeros((3,49));tiny[0,48]=2.**-200
    rounded,rounded_receipt=edit.apply(raw,tiny,radius);assert rounded==raw and rounded_receipt['mode']=='rounded_no_parameter_change'
    rejected={}
    for name,proposal,error in [('over_budget',np.pad(np.asarray([[1.]]),((0,2),(48,0))),edit.BudgetError),('wrong_shape',np.zeros((3,53)),ValueError),('nonfinite',np.full((3,49),np.nan),ValueError)]:
        try:edit.apply(raw,proposal,radius)
        except error:rejected[name]=True
        else:raise AssertionError('expected rejection: '+name)
    try:edit.restore(changed+b'x',raw,changed_receipt)
    except ValueError:rejected['stale_rollback']=True
    else:raise AssertionError('stale checkpoint rollback must reject')
    before_path=HERE/'BEFORE_CHECKPOINT.private.json.gz';candidate_path=HERE/'QUALIFICATION_ONLY_EDITED_CHECKPOINT.private.json.gz';trial=HERE/'ROLLED_BACK_CHECKPOINT.private.json.gz'
    for path,data in [(before_path,raw),(candidate_path,changed),(trial,changed)]:
        with path.open('xb') as stream:stream.write(data)
    inverse=edit.restore(trial.read_bytes(),before_path.read_bytes(),changed_receipt)
    temporary=HERE/'rollback_restore.tmp'
    with temporary.open('xb') as stream:stream.write(inverse);stream.flush();os.fsync(stream.fileno())
    os.replace(temporary,trial);assert trial.read_bytes()==raw
    world=raw_world(record);compiled=target.compile_teacher(world,actor.sigmoid,F(1),F(0));pmf=w.evaluate(world,compiled['actions'])
    assert compiled['root']==w.risk.support_value(pmf,F(1))
    result={'schema':'hepta-original-head147-functional-qualification-v1','completed':True,'protocol':edit.pin((HERE/'QUALIFICATION_PROTOCOL.json').read_bytes()),
        'zero':zero_receipt,'fixed_edit':changed_receipt,'rounded_edit':rounded_receipt,'rejections':rejected,'original_Actor_prediction_calls':9,
        'original_Actor_rows':rows,'rollback':{'forced_rejection_fixture':True,'before':edit.pin(raw),'after_inverse':edit.pin(trial.read_bytes()),'byte_identity':True},
        'synthetic':synthetic(actor.sigmoid),'existing_training_world':{'states':len(record['states']),'augmented_states':len(world['augmented']['keys']),
            'exact_score_argmax_checks':compiled['exact_argmax_checks'],'support_identity':True},
        'new_world_samples':0,'parameter_fit_calls':0,'test_records_read':False,'quality_improvement_claimed':False,
        'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-started}
    with (HERE/'QUALIFICATION_RESULT.json').open('x') as stream:json.dump(result,stream,indent=2,allow_nan=False);stream.write('\n')
    print(json.dumps({'completed':True,'CPU_seconds':result['CPU_seconds'],'original_Actor_prediction_calls':9,'exact_score_argmax_checks':compiled['exact_argmax_checks'],'quality_improvement_claimed':False}))


if __name__=='__main__':main()
