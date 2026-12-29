"""Qualify the existing TRAIN fee-alias witness; no candidate fitting."""
import os
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key]='1'
from fractions import Fraction as F
import gzip,hashlib,json,sys,time
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE/'head147_v3'),str(HERE/'head147_v3/source')]
import context
import terminal_teacher as teacher
import risk_graph as risk
import checkpoint_edit as edit

def main():
    cpu=time.process_time();p=json.loads((HERE/'head147/QUALIFICATION_PROTOCOL.json').read_text())
    raw=Path(p['world_path']).read_bytes();assert edit.pin(raw)==p['world']
    r=json.loads(gzip.decompress(raw));base_raw=(HERE/'head147_v3_prepared/MODEL.private.json.gz').read_bytes()
    model=edit.decode(base_raw);ctx,actor,_,_=context.load_model_context(model)
    assert np.count_nonzero(actor.network['w1'][:,3])==0
    keys=[(i,F(f)) for i,f in r['augmented_keys']];index={key:i for i,key in enumerate(keys)}
    law={'n':len(r['states']),'masks':r['masks'],'edges':[[None if row is None else [(F(p),j,F(c)) for p,j,c in row] for row in state] for state in r['edges']]}
    world={'law':law,'posterior':list(map(F,r['posterior'])),'augmented':{'keys':keys,'index':index,'edges':risk.rebind(law,keys,index)},'out':np.asarray(r['out'])}
    compiled=teacher.compile_teacher(world,actor.sigmoid,F(1),F(1,4));rows=[];hidden=[];predictions=[]
    for n in (219,227):
        i,fee=keys[n];state=r['states'][i]
        mass,bank,pub=actor.represent(r['public'],state)
        h=np.r_[np.tanh(actor.network['w1'] @ np.r_[pub,mass,bank]+actor.network['b1']),1.]
        hwords=np.asarray(h,dtype='<f8').tobytes();hidden.append(hwords)
        assert hwords==np.asarray(r['phi'][n][:49],dtype='<f8').tobytes()
        prediction=actor.predict(r['public'],state);predictions.append(prediction)
        assert np.asarray(prediction['q'],dtype='<f8').tobytes()==np.asarray(teacher.original_scores(world['out'][i],actor.sigmoid),dtype='<f8').tobytes()
        assert ctx.legal(r['public'],state)==law['masks'][i]
        t=compiled['terminal_actions'][i];assert t==4
        anchor=F(float(prediction['q'][t]));wait=compiled['targets'][n][0]
        A=risk.terms(fee,F(1))[0];difference=A*(wait-anchor)
        assert (difference>0)==(n==219)
        rows.append({'node':n,'physical_state':i,'state':state,'canonical_fee':str(fee),'posterior':r['posterior'][i],
            'same_hidden_words_sha256':hashlib.sha256(hwords).hexdigest(),'terminal_action':t,'terminal_score':str(anchor),
            'wait_score':str(wait),'risk_scale':str(A),'Q_wait_minus_Q_terminal':str(difference),
            'Q_difference_float':float(difference),'teacher_unique_best_action':compiled['actions'][n],
            'e6_action':int(np.argmax(np.where(law['masks'][i],prediction['q'],-np.inf)))})
    assert hidden[0]==hidden[1]
    assert predictions[0]['q']==predictions[1]['q']
    occupancy=[F(0)]*len(keys);occupancy[0]=F(1)
    for n,mass in enumerate(occupancy):
        if mass and compiled['actions'][n] in (1,2,3):
            for probability,child,_ in world['augmented']['edges'][n][compiled['actions'][n]]:occupancy[child]+=mass*probability
    assert occupancy[219]==occupancy[227]==0
    result={'schema':'hepta-original-head147-fee-alias-witness-v1','world':p['world'],'model':edit.pin(base_raw),
        'rows':rows,'same_hidden49_words_and_mask':True,'same_original_full_scores':True,
        'teacher_shadow_price':'1/4','teacher_root_action':compiled['actions'][0],
        'teacher_occupancy_at_witness':[str(occupancy[n]) for n in (219,227)],
        'claim':'No deterministic head using these fixed hidden values and masks can attain both unique teacher-optimal actions at these two states.',
        'not_claimed':'No positive root-value gap or quality benefit follows: this teacher terminates at root and visits neither witness state.',
        'new_worlds':0,'fit_calls':0,'original_Actor_calls':2,'additional_representation_calls':2,'test_records_read':False,
        'CPU_seconds':time.process_time()-cpu}
    with (HERE/'HEAD147_FEE_ALIAS_WITNESS.json').open('x') as stream:json.dump(result,stream,indent=2);stream.write('\n')
    print(json.dumps({k:v for k,v in result.items() if k!='rows'}));print(json.dumps(rows))

if __name__=='__main__':main()
