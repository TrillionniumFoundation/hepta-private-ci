"""Restricted tied-population coordinates; no fitting or parameter selection."""
import copy
from pathlib import Path
import sys
import numpy as np

HERE=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(HERE/'cold_dynamics'))
from codec import array_record,digest

ATOL=2e-12
RTOL=2e-11


def close(a,b):
    a,b=np.asarray(a),np.asarray(b)
    return a.shape==b.shape and bool(np.all(abs(a-b)<=ATOL+RTOL*np.maximum(abs(a),abs(b))))


def maps():
    index=np.asarray((0,0,1,2,3,4,5,6,7))
    e=np.eye(8)[index];c=e.T.copy();c[0]*=.5
    ef,cf=np.kron(e,np.eye(3)),np.kron(c,np.eye(3))
    ez=np.zeros((29,26));cz=np.zeros((26,29))
    ez[:27,:24]=ef;cz[:24,:27]=cf;ez[27:,24:]=np.eye(2);cz[24:,27:]=np.eye(2)
    return e,c,ef,cf,ez,cz


def geometry_digest(values):
    return digest({n:array_record(v) for n,v in values.items()
        if n.startswith(('geo.','model.','clock.')) or n=='physics.constants'})


def fold_state(value):
    return np.concatenate(((value[...,0,:]+value[...,1,:])[...,None,:]*.5,value[...,2:,:]),axis=-2)


def split_state(value,tangent):
    p=value[...,0,:];e=tangent[...,0,:]
    delta=np.zeros_like(p);delta[...,12]=p[...,12]*p[...,13]/8;delta[...,13]=-delta[...,12]
    derivative=np.zeros_like(e)
    derivative[...,12]=(e[...,12]*p[...,13]+p[...,12]*e[...,13])/8
    derivative[...,13]=-derivative[...,12]
    q=np.concatenate(((p+delta)[...,None,:],(p-delta)[...,None,:],value[...,1:,:]),axis=-2)
    eq=np.concatenate(((e+derivative)[...,None,:],(e-derivative)[...,None,:],tangent[...,1:,:]),axis=-2)
    return q,eq


def domain(meta,values):
    if meta['backend'] not in ('hcsn','ordinary_linear'):raise ValueError('unsupported_untied_local_nonlinearity')
    if geometry_digest(values)!=meta['fixed_geometry_sha256']:raise ValueError('common_geometry_identity_changed')
    for track in meta['tracks']:
        p,e=values['fast.'+track],values['eligibility.'+track]
        if meta['backend']=='hcsn' and (p.min()<-1e-13 or abs(p.sum(-1)-1).max()>1e-11 or abs(e.sum(-1)).max()>1e-10):
            raise ValueError('probability_or_eligibility_mass')


def admit_tied(meta,a):
    domain(meta,a)
    if meta['populations']!=9 or meta['coordinate_stage']!='split':raise ValueError('split_coordinate_identity')
    e,c,ef,cf,ez,cz=maps()
    for name,value in zip(('population_lift','population_fold','feature_lift','feature_fold','head_lift','head_fold'),maps()):
        if not np.array_equal(a['coordinate.'+name],value):raise ValueError('coordinate_map_identity')
    for name in ('params.input','params.bias'):
        if not np.array_equal(a[name][0],a[name][1]):raise ValueError('untied_input_drive')
    for name in ('params.recurrent','params.base_recurrent','params.basis'):
        value=a[name]
        if not np.array_equal(value[...,0,:],value[...,1,:]) or not np.array_equal(value[...,:3],value[...,3:6]):
            raise ValueError('untied_feedback')
    if not np.array_equal(a['head.weights'][:3],a['head.weights'][3:6]):raise ValueError('untied_head')
    if not np.array_equal(a['head.scale'][:3],a['head.scale'][3:6]):raise ValueError('untied_normalizer')
    metric=a['head.metric'];old=cz@metric@cz.T
    if not close(metric,ez@old@ez.T+np.eye(29)-ez@cz):raise ValueError('prior_extension_changed')


def split(meta,values):
    if meta['populations']!=8:raise ValueError('only_declared_eight_to_nine_split')
    domain(meta,values);e,c,ef,cf,ez,cz=maps();a={n:v.copy() for n,v in values.items()}
    for name in ('input','bias'):a['params.'+name]=e@values['params.'+name]
    for name in ('recurrent','base_recurrent','basis'):a['params.'+name]=e@values['params.'+name]@cf
    for track in meta['tracks']:
        p=values['fast.'+track];old_e=values['eligibility.'+track];new_e=[]
        for axis in (0,1):q,eq=split_state(p,old_e[axis]);new_e.append(eq)
        a['fast.'+track]=q;a['eligibility.'+track]=np.asarray(new_e)
    a['head.scale']=ez@values['head.scale'];a['head.weights']=cz.T@values['head.weights']
    a['head.metric']=ez@values['head.metric']@ez.T+np.eye(29)-ez@cz
    for name,value in zip(('population_lift','population_fold','feature_lift','feature_fold','head_lift','head_fold'),maps()):
        a['coordinate.'+name]=value
    new=copy.deepcopy(meta);new.update(populations=9,coordinate_stage='split')
    admit_tied(new,a)
    return new,a


def merge(meta,values):
    admit_tied(meta,values);e,c,ef,cf,ez,cz=maps();a={n:v.copy() for n,v in values.items()}
    for name in ('input','bias'):a['params.'+name]=c@values['params.'+name]
    for name in ('recurrent','base_recurrent','basis'):a['params.'+name]=c@values['params.'+name]@ef
    for track in meta['tracks']:
        a['fast.'+track]=fold_state(values['fast.'+track])
        a['eligibility.'+track]=fold_state(values['eligibility.'+track])
    a['head.scale']=cz@values['head.scale'];a['head.weights']=ez.T@values['head.weights']
    a['head.metric']=cz@values['head.metric']@cz.T
    for name in [n for n in a if n.startswith('coordinate.')]:del a[name]
    new=copy.deepcopy(meta);new.update(populations=8,coordinate_stage='merged');domain(new,a)
    return new,a
