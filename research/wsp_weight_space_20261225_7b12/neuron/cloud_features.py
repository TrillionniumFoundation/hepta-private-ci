"""Whitelist-only original AST loading and exact development feature recovery."""
import ast
import copy
import hashlib
import inspect
import json
from pathlib import Path
from types import SimpleNamespace

WHITELIST={
 'legacy_task.py':dict(definitions=['public_features'],constants=[]),
 'joint_task.py':dict(definitions=['validate_public','initial','legal','due_request','successor','public_features'],constants=['ACTIONS','SCHEMA']),
 'joint_deploy.py':dict(definitions=['prior_mass','NumpyPolicy'],constants=['SCHEMA','THRESHOLDS']),
 'planning.py':dict(definitions=['canonical','enumerate_states'],constants=[])}


def pin(raw):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def selected(raw,name):
    allowed=WHITELIST[name];nodes=[];found=set()
    for node in ast.parse(raw.decode(),filename=name).body:
        if isinstance(node,(ast.FunctionDef,ast.ClassDef)) and node.name in allowed['definitions']:
            nodes.append(node);found.add(node.name)
        if isinstance(node,ast.Assign) and len(node.targets)==1 and isinstance(node.targets[0],ast.Name):
            if node.targets[0].id in allowed['constants']:nodes.append(node);found.add(node.targets[0].id)
    assert found==set(allowed['definitions']+allowed['constants'])
    tree=ast.Module(body=nodes,type_ignores=[])
    options=dict(include_attributes=False)
    if 'show_empty' in inspect.signature(ast.dump).parameters:options['show_empty']=True
    return tree,pin(ast.dump(tree,**options).encode())


def load(payload,np):
    namespaces={};receipt={}
    for name in WHITELIST:
        raw=payload['original_sources'][name]
        assert pin(raw)==payload['original_source_pins'][name]
        tree,identity=selected(raw,name)
        assert identity==payload['selected_AST_pins'][name],('AST serialization pin',name,identity,payload['selected_AST_pins'][name])
        ns=dict(np=np,copy=copy,Path=Path,json=json)
        if name=='joint_task.py':ns['legacy_public_features']=namespaces['legacy_task.py']['public_features']
        if name=='joint_deploy.py':ns['public_features']=namespaces['joint_task.py']['public_features']
        exec(compile(tree,name,'exec'),ns)
        namespaces[name]=ns;receipt[name]=identity
    ctx=SimpleNamespace(**namespaces['joint_task.py'])
    return ctx,namespaces['joint_deploy.py']['NumpyPolicy'],namespaces['planning.py']['enumerate_states'],receipt


def recover(payload,np):
    ctx,Actor,enumerate_states,ast_receipt=load(payload,np)
    actor=Actor(payload['model']);H=[];out=[];masks=[];actions=[]
    counts=dict(original_full_Actor_predict_calls=0,original_representation_calls=0,
                explicit_representation_calls=0,nested_representation_calls_in_predict=0)
    for case in payload['cases']:
        public=case['public']
        rows=enumerate_states(ctx,public,True,5461)
        states=sorted(rows.values(),key=lambda s:s['tick'])
        assert len(states)==case['states']
        for state in states:
            mask=ctx.legal(public,state)
            mass,bank,pub=actor.represent(public,state)
            hidden=np.tanh(actor.network['w1']@np.r_[pub,mass,bank]+actor.network['b1'])
            H.append(np.r_[hidden,1.]);out.append(actor.network['w2']@hidden+actor.network['b2'])
            prediction=actor.predict(public,state)
            actions.append(int(np.argmax(np.where(mask,prediction['q'],-np.inf))));masks.append(mask)
            counts['original_representation_calls']+=2;counts['original_full_Actor_predict_calls']+=1
            counts['explicit_representation_calls']+=1;counts['nested_representation_calls_in_predict']+=1
    H=np.asarray(H,dtype='<f8');out=np.asarray(out,dtype='<f8');actions=np.asarray(actions,dtype='u1');masks=np.asarray(masks,dtype='u1')
    belief=1/(1+np.exp(-np.clip(out[:,3],-700,700)))
    scores=np.column_stack((np.zeros(len(out)),out[:,:3],1-2*belief,2*belief-1))
    arrays=dict(H=H,out=out,actions=actions,masks=masks,scores=scores)
    actual={name:pin(value.tobytes()) for name,value in arrays.items()}
    assert actual==payload['array_pins'],'different runtime representation; no training permitted'
    arrays['masks']=masks.astype(bool)
    arrays['bad']={law:np.unpackbits(np.frombuffer(raw,dtype='u1'),bitorder='little',count=76984*6).reshape(76984,6).astype(bool)
                   for law,raw in payload['bad_masks_bitpacked'].items()}
    for law,mask in arrays['bad'].items():
        assert pin(mask.astype('u1').tobytes())==payload['bad_uncompressed_pins'][law]
        assert not mask[np.arange(76984),actions].any()
    arrays['union']=arrays['bad']['learned']|arrays['bad']['independent']
    arrays['theta0']=np.column_stack((actor.network['w2'][:3],actor.network['b2'][:3]))
    arrays['belief_w2']=actor.network['w2'][3];arrays['belief_b2']=actor.network['b2'][3]
    assert pin(arrays['theta0'].astype('<f8').tobytes())==payload['parent_theta_pin']
    return arrays,dict(completed=True,counts=counts,array_pins=actual,AST_pins=ast_receipt,
                      new_worlds=0,gradient_steps=0,full_original_Actor=True)
