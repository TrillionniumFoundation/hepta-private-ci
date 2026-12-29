"""Frozen 4324-parameter projected Adam baseline on historical E6 TRAIN.

Analytic transitions stay fixed. Both dense layers may change. The additional
three-Q retention loss vanishes on the previous Belief-only editing family.
"""
import argparse
from collections import Counter
from fractions import Fraction as F
import gzip
import hashlib
import importlib.util
import io
import json
import math
import os
from pathlib import Path
import sys
import time
import zipfile
import numpy as np
sys.dont_write_bytecode=True
RHO,RADIUS,STEPS=2.0**-20,1.0-2.0**-40,1024
SHAPES={'w1':(48,85),'b1':(48,),'w2':(4,48),'b2':(4,)}

def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def canonical(value):return (json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def save(path,value,compressed=False):
    raw=canonical(value)
    if compressed:raw=gzip.compress(raw,mtime=0)
    with path.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    return pin(raw)
def module(name,path):
    spec=importlib.util.spec_from_file_location(name,path);result=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result);return result
def pack(network):return np.concatenate([np.asarray(network[k],dtype=np.float64).ravel() for k in SHAPES])
def unpack(vector):
    result,offset={},0
    for k,shape in SHAPES.items():
        size=math.prod(shape);result[k]=vector[offset:offset+size].reshape(shape);offset+=size
    assert offset==4324==len(vector)
    return result

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('archive','parent','rows','bank_loader','definition','train_root','source_root','out'):
        parser.add_argument('--'+name.replace('_','-'),type=Path,required=True)
    args=parser.parse_args();args.out.mkdir(parents=True,exist_ok=False)
    cpu0,wall0=time.process_time(),time.monotonic()
    expected={
        'archive':(1080062,'c8a335587e30959f6bd02e75f6bc98d91c7a28500131e03c27b82fd65fed2c65'),
        'parent':(172222,'da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d'),
        'rows':(75040,'c616a4779b2334b133529c3acd64d3d71f86a75a85e72e10c04fea3d7aeabadd'),
        'bank_loader':(9735,'1540ac874ab6f81d1300e6ae6accfd2a8330fad7ea28d8eb77a7cefccd35384b'),
        'definition':(31003,'d023df735a70608028944a6a2cce5d6cbc0e6adde7384fec4395bd09e9b6e8ce'),
    }
    inputs={}
    for name,(size,digest) in expected.items():
        data=getattr(args,name).read_bytes();assert pin(data)=={'bytes':size,'sha256':digest},name
        inputs[name]=pin(data)
    protocol={
        'schema':'hepta.wsp.full-mlp-projected-adam-protocol.v1','source':pin(Path(__file__).read_bytes()),
        'input_pins':inputs,'TRAIN_states':1386,'target_states':7,'protection_states':1379,
        'editable_parameters':4324,'editable_fields':list(SHAPES),'physical_parameters_frozen':True,
        'feature_input':'original public43,mass33,bank9; fixed analytic transition model',
        'objective':'mean7((z_new-target)^2)+mean1379((z_new-base_affine)^2)+mean1386x3((Q_new-Q_parent)^2)+2^-20*||theta-theta_parent||^2',
        'same_Belief_target_definition':inputs['definition'],
        'comparison_scope':'same mathematical Belief target and loss, L2 and update budget; larger nonlinear support; Q-retention term vanishes on old Belief-only family',
        'arithmetic':'binary64 NumPy backprop, one BLAS thread; batch rounding checked against original full Actor, not assumed bitwise identical',
        'optimizer':{'steps':STEPS,'learning_rate':.01,'beta1':.9,'beta2':.999,'epsilon':1e-8,'initial_delta':'zero','full_batch':True,'selection':'last step only','projection':'Euclidean after each step','radius':RADIUS},
        'gradient_check':'three fixed directions at parent and fixed nonzero delta, complex-step derivative',
        'stored_L2_admission':1,'post_gate':'requested original-support actions checked separately by original full Actor, plus stored L2<=1',
        'new_worlds':0,'heldout_reads':0,'production_writes':0,'hyperparameter_retries':0,
        'failure_policy':'retain final endpoint and failures; no epoch selection',
    }
    protocol_pin=save(args.out/'PROTOCOL.public.json',protocol)
    helper=module('full_mlp_bank',args.bank_loader);bank,_,_=helper.load(args.archive)
    with zipfile.ZipFile(io.BytesIO(args.archive.read_bytes())) as z:
        names=[n for n in z.namelist() if n.endswith('reference/ORIGINAL_INPUT_INDEX.private.json')]
        assert len(names)==1;index=json.loads(z.read(names[0]))
    parent=json.loads(gzip.decompress(args.parent.read_bytes()))
    definition=json.loads(args.definition.read_bytes());keys=sorted(bank)
    assert keys==definition['ordered_feature_refs'] and len(keys)==1386
    loader_path=args.source_root/'actor_loader.py'
    assert pin(loader_path.read_bytes())=={'bytes':5197,'sha256':'cf63b42e25752d5d23bd11b76bb8edae6704aa0999a99d161c05918c04bc35bc'}
    loader=module('full_mlp_original_loader',loader_path);counts=Counter()
    source_raw={k:(args.source_root/'reference'/k).read_bytes() for k in loader.PINS}
    Policy,legal,argmax,source_receipt=loader.load(np,source_raw,counts)
    actor=Policy(parent);worlds={};input_worlds={};X=[];outputs=[];hidden_errors=[]
    theta0=pack(parent['network']);old=unpack(theta0)
    H=np.array([[float(v) for v in bank[k]['h']] for k in keys])
    for key in keys:
        world,_,number=key.split(':');number=int(number)
        if world not in worlds:
            path=args.train_root/'worlds'/(world+'.json.gz');raw=path.read_bytes()
            assert pin(raw)==index['train_members']['phases/train/worlds/'+world+'.json.gz']
            worlds[world]=json.loads(gzip.decompress(raw));input_worlds[str(path)]=pin(raw)
        obj=worlds[world];state=obj['states'][number];public=obj['public']
        mass,bank_vector,pub=actor.represent(public,state);counts['additional_representation_calls']+=1
        x=np.r_[pub,mass,bank_vector];assert x.shape==(85,)
        y=actor.predict(public,state);counts['original_full_Actor_calls']+=1
        assert argmax(y,obj['masks'][number])==bank[key]['original']
        assert tuple(F(float(v)) for v in y['q'])==bank[key]['scores']
        hidden=np.r_[np.tanh(old['w1']@x+old['b1']),1.]
        hidden_errors.append(float(np.max(np.abs(hidden-H[len(X)]))))
        X.append(x);outputs.append(y['q'][1:4]+[y['logit']])
    X=np.asarray(X);original_outputs=np.asarray(outputs);assert max(hidden_errors)==0
    target_set=set(definition['target_feature_refs'])
    target_mask=np.array([k in target_set for k in keys])
    base=H@np.r_[old['w2'][3],old['b2'][3]];desired=base.copy()
    target=np.frombuffer(bytes.fromhex(definition['target_logits_f64_hex']),dtype='<f8')
    desired[target_mask]=target;assert target_mask.sum()==7 and len(target)==7
    q_target=original_outputs[:,:3]

    def objective(delta,gradient=False):
        n=unpack(theta0+delta)
        h=np.tanh(X@n['w1'].T+n['b1']);y=h@n['w2'].T+n['b2']
        error=y[:,3]-desired;qerror=y[:,:3]-q_target
        target_loss=np.sum(error[target_mask]**2)/7
        retain_loss=np.sum(error[~target_mask]**2)/1379
        qloss=np.sum(qerror**2)/(1386*3);ridge=RHO*np.sum(delta**2)
        loss=target_loss+retain_loss+qloss+ridge
        if not gradient:return loss,(target_loss,retain_loss,qloss,ridge),y
        dy=np.empty_like(y);dy[:,:3]=2*qerror/(1386*3)
        dy[:,3]=2*error*np.where(target_mask,1/7,1/1379)
        pre=(dy@n['w2'])*(1-h*h)
        gradients={'w1':pre.T@X,'b1':pre.sum(axis=0),'w2':dy.T@h,'b2':dy.sum(axis=0)}
        g=np.concatenate([gradients[k].ravel() for k in SHAPES])+2*RHO*delta
        return loss,g

    zeros=np.zeros(4324);initial,terms,batch_parent=objective(zeros)
    max_rounding=float(np.max(np.abs(batch_parent-original_outputs)))
    assert max_rounding<=2e-12
    rng=np.random.default_rng(2026122701)
    check_point=rng.normal(size=4324);check_point*=.001/np.linalg.norm(check_point)
    checks=[]
    for tag,point in [('parent',zeros),('fixed_nonzero',check_point)]:
        _,gradient=objective(point,True)
        for i in range(3):
            direction=rng.normal(size=4324);direction/=np.linalg.norm(direction)
            derivative=float(np.dot(gradient,direction))
            complex_derivative=float(np.imag(objective(point.astype(complex)+1e-25j*direction)[0])/1e-25)
            error=abs(complex_derivative-derivative)
            assert error<=2e-10*max(1.,abs(derivative))
            checks.append({'point':tag,'direction':i,'backprop':derivative,'complex_step':complex_derivative,'absolute_error':error})
    gradient_pin=save(args.out/'GRADIENT_CHECK.public.json',{'checks':checks,'passed':True,'batch_original_max_abs_rounding':max_rounding})
    data_pin=save(args.out/'TRAIN_FEATURES.private.json.gz',{'keys':keys,'input85':X.tolist(),'parent_outputs':original_outputs.tolist(),'target_mask':target_mask.tolist(),'desired_logit':desired.tolist()},True)
    delta=zeros.copy();first=zeros.copy();second=zeros.copy();projections=0;snapshots=[]
    train_cpu,train_wall=time.process_time(),time.monotonic()
    for step in range(1,STEPS+1):
        loss,gradient=objective(delta,True)
        assert np.isfinite(loss) and np.all(np.isfinite(gradient))
        first=.9*first+.1*gradient;second=.999*second+.001*gradient**2
        delta-=.01*(first/(1-.9**step))/(np.sqrt(second/(1-.999**step))+1e-8)
        norm=float(np.linalg.norm(delta))
        if norm>RADIUS:delta*=RADIUS/norm;projections+=1
        if step in (32,128,512,1024):
            value,components,_=objective(delta)
            snapshots.append({'step':step,'objective':float(value),'terms':[float(v) for v in components]})
    train_cost={'CPU_seconds':time.process_time()-train_cpu,'wall_seconds':time.monotonic()-train_wall,
                'scope':'1024 full-batch backprop, Adam and ball projection steps including diagnostic snapshots'}
    new=theta0+delta;stored_delta=new-theta0
    norm2=sum(((F(float(b))-F(float(a)))**2 for a,b in zip(theta0,new)),F())
    child=json.loads(gzip.decompress(args.parent.read_bytes()))
    child['network']={k:v.tolist() for k,v in unpack(new).items()}
    candidate='FULL_MLP_ADAM_1024_CANDIDATE.private.json.gz';candidate_pin=save(args.out/candidate,child,True)
    value,components,_=objective(stored_delta)
    final={'target_MSE':float(components[0]),'protection_MSE':float(components[1]),
           'Q_retention_MSE':float(components[2]),'ridge_penalty':float(components[3]),'total':float(value)}
    for path,identity in input_worlds.items():assert pin(Path(path).read_bytes())==identity
    world_pin=save(args.out/'INPUT_WORLDS.private.json',input_worlds)
    with (args.out/'OBJECTIVE_DEFINITION.private.json').open('xb') as f:f.write(args.definition.read_bytes())
    result={'schema':'hepta.wsp.full-mlp-projected-adam-result.v1','completed':True,'input_pins':inputs,
        'protocol':protocol_pin,'source_receipt':source_receipt,'objective_definition':inputs['definition'],
        'gradient_check':gradient_pin,'training_features':data_pin,'TRAIN_input_pins':world_pin,
        'methods':{'full_mlp_adam_1024':{'candidate_file':candidate,'candidate_checkpoint':candidate_pin,
            'candidate_canonical_json_sha256':hashlib.sha256(canonical(child)).hexdigest(),
            'stored_delta_norm_squared_exact':str(norm2),'stored_L2_display':math.sqrt(float(norm2)),
            'within_L2_one':norm2<=1,'post_gate_passed':False,'gate_status':'PENDING_ORIGINAL_FULL_ACTOR_ACTION_CHECK',
            'changed_F64_words':sum(a.tobytes()!=b.tobytes() for a,b in zip(theta0,new)),
            'steps':STEPS,'projection_steps':projections,'final_objective':final,'snapshots':snapshots,'training_cost':train_cost}},
        'counts':dict(counts),'initial_objective':float(initial),'initial_terms':[float(v) for v in terms],
        'batch_original_max_abs_rounding':max_rounding,'hidden_features_exactly_replayed':True,
        'new_worlds':0,'heldout_reads':0,'production_adoption':False,'physical_fields_unchanged':True,
        'internal_CPU_seconds':time.process_time()-cpu0,'internal_wall_seconds':time.monotonic()-wall0}
    result_pin=save(args.out/'RESULT.public.json',result)
    print(json.dumps({'completed':True,'result':result_pin,'steps':STEPS,'L2':math.sqrt(float(norm2)),
                      'final_objective':final,'CPU_seconds':result['internal_CPU_seconds']}),flush=True)

if __name__=='__main__':main()
