"""Frozen model replay and actual two-element edit; old JointLowCost methods are unchanged."""
from contextlib import contextmanager
import hashlib
import json
import math
import time
import numpy as np
import torch
from model import JointLowCost, GENERATOR_SHAPES


def need(ok,name):
    if not bool(ok):raise ValueError(name)


def raw(value):
    if isinstance(value,torch.Tensor):value=value.detach().cpu().numpy()
    return np.ascontiguousarray(value).tobytes()


def same(actual,expected,name):
    if isinstance(actual,torch.Tensor):actual=actual.detach().numpy()
    need(actual.shape==expected.shape and actual.dtype==expected.dtype and raw(actual)==raw(expected),
         'baseline_bits:'+name)


def finite(value,name):
    need(value.dtype==torch.float64 and value.device.type=='cpu' and torch.isfinite(value).all(),
         'finite_cpu_f64:'+name)


class Work:
    def __init__(self):self.counts={};self.calls=[];self.timings=[];self.q_active_node=None
    def count(self,name,amount=1):self.counts[name]=self.counts.get(name,0)+amount
    @contextmanager
    def phase(self,name):
        w,c=time.perf_counter_ns(),time.process_time_ns();complete=False
        try:yield;complete=True
        finally:self.timings.append(dict(phase=name,wall_ns=time.perf_counter_ns()-w,
                                         cpu_ns=time.process_time_ns()-c,complete=complete))
    def attempt(self,kind,name,rows,width,height):
        row=dict(kind=kind,name=name,rows=rows,width=width,height=height,
                 macs=rows*width*height,returned=False)
        self.calls.append(row);return row
    def macs(self):
        return {kind:sum(r['macs'] for r in self.calls if r['kind']==kind and r['returned'])
                for kind in ('body','actor_actual','actor_audit')}


def load_arrays(path,work,kind):
    with work.phase('decode_'+kind),np.load(path,allow_pickle=False) as f:
        out={k:f[k].copy() for k in f.files}
    work.count(kind+'_npz_decodes');return out


def data(path,work):
    out=load_arrays(path,work,'old_input')
    need(set(out)=={'x','target','label','id'},'data_inventory')
    for name,shape,dtype in (('x',(512,128),np.float32),('target',(512,64),np.float32),
                             ('label',(512,),np.int64),('id',(512,),np.int64)):
        value=out[name]
        need(value.shape==shape and value.dtype==dtype and np.isfinite(value).all(),'data_layout:'+name)
    need(len(set(out['id'].tolist()))==512 and ((0<=out['label'])&(out['label']<10)).all(),'data_ids_labels')
    need(all(((0<=out[k])&(out[k]<=1)).all() for k in ('x','target')),'data_range')
    return {k:torch.from_numpy(v).to(torch.int64 if k in ('label','id') else torch.float64) for k,v in out.items()}


def identity(model):
    return {prefix+n:hashlib.sha256(raw(v)).hexdigest() for prefix,items in
            (('parameter::',model.named_parameters()),('buffer::',model.named_buffers())) for n,v in items}


def load_model(folder,seed,work):
    generator=load_arrays(folder/'generator.npz',work,'old_input')
    actor=load_arrays(folder/'actor.npz',work,'old_input')
    need(set(generator)==set(GENERATOR_SHAPES),'generator_inventory')
    model=JointLowCost(generator,actor).requires_grad_(False)
    saved=load_arrays(folder/'STEP600.npz',work,'old_input');meta=json.loads(saved['metadata'].tobytes())
    need(meta['schema']=='hepta.ndu.selected-checkpoint.v1' and meta['seed']==seed and meta['step']==600,
         'checkpoint_identity')
    params=dict(model.named_parameters());prefix='parameter::model.'
    need({k for k in saved if k.startswith(prefix)}=={prefix+k for k in params},'checkpoint_parameter_inventory')
    for name,value in params.items():same(value,saved[prefix+name],'checkpoint:'+name)
    for name,value in model.named_buffers():
        need(meta['buffers'][name]==dict(shape=list(value.shape),dtype=str(value.dtype),
             sha256=hashlib.sha256(raw(value)).hexdigest()),'checkpoint_buffer:'+name)
    return model,meta


def edit(model,alpha,beta,c):
    need(type(c) is float and math.isfinite(c) and -32<=c<=32,'continuous_c_domain')
    need(not torch.is_grad_enabled() and not any(p.requires_grad for p in model.parameters()),'frozen_no_grad')
    model.alpha.copy_(alpha);model.beta.copy_(beta)
    if c:
        model.alpha[90,2].add_(c*model.scale[90]);model.beta[2].add_(c*model.mean[90])
    finite(model.alpha,'alpha');finite(model.beta,'beta')
    mask=torch.ones_like(alpha,dtype=torch.bool);mask[90,2]=False
    need(raw(model.alpha[mask])==raw(alpha[mask]) and raw(model.beta[:2])==raw(beta[:2]),'extra_actor_edit')
    if not c:need(raw(model.alpha)==raw(alpha) and raw(model.beta)==raw(beta),'zero_edit_bits')


def body(model,inputs,work):
    original=model.linear
    def counted(name,value):
        height=model.theta[(name+'.weight').replace('.','__')].shape[0]
        row=work.attempt('body',name,math.prod(value.shape[:-1]),value.shape[-1],height)
        out=original(name,value);row['returned']=True;finite(out,'linear:'+name);return out
    model.linear=counted
    try:
        with work.phase('body_forward'):tree=model.tree(inputs)
    finally:model.linear=original
    need(torch.equal(tree['xt'][...,90],torch.ones_like(tree['xt'][...,90]))
         and not bool(tree['x0'][...,90].any()) and not bool(tree['xi'][...,90].any()),'used_T_layout')
    return tree


def actors(model,tree,work):
    logits=[]
    with work.phase('actor_logit_audit'):
        for name in ('x0','xt','xi'):
            x=tree[name];row=work.attempt('actor_audit',name,math.prod(x.shape[:-1]),96,3)
            y=((x-model.mean)/model.scale)@model.alpha+model.beta;row['returned']=True
            finite(y,'logits:'+name);logits.append(y)
    with work.phase('original_actor_forward'):
        rows=[work.attempt('actor_actual',name,math.prod(tree[name].shape[:-1]),96,3) for name in ('x0','xt','xi')]
        probabilities=model.action_probabilities(tree)
        for row in rows:row['returned']=True
        for y,p,legal in zip(logits,probabilities,((1,1,1),(1,0,1),(1,1,0))):
            finite(p,'actor_probability');mask=torch.tensor(legal,dtype=torch.bool)
            need(raw(p)==raw(y.masked_fill(~mask,-torch.inf).softmax(-1)),'actor_audit_probability_bits')
    return logits,probabilities


def drift(logits,probabilities,baseline,c):
    old_l,old_p=baseline;out={}
    for j,name in enumerate(('root','post_T','post_I')):
        residual=(logits[j]-old_l[j]).clone()
        if j==1:residual[...,2]-=c
        out[name]=dict(logit_changed_bits=int((logits[j].contiguous().view(torch.int64)!=old_l[j].contiguous().view(torch.int64)).sum()),
            probability_changed_bits=int((probabilities[j].contiguous().view(torch.int64)!=old_p[j].contiguous().view(torch.int64)).sum()),
            expected_shift_residual_max=float(residual.abs().max()),
            probability_max_abs=float((probabilities[j]-old_p[j]).abs().max()))
    return out
