"""Pinned scalar phase, original E64 suffix and soft readbacks, without a media writer."""
import os
import importlib
import json
from pathlib import Path
import sys

import torch
from prepare import AFTER, BANK_JSON, bound, write, sha
from saved import position, charge, check
PORTABLE=os.environ.get('HEPTA_CACHED_SUFFIX')=='1'
if PORTABLE:
    from replay_tail import Suffix,group,read_data,seal,configure,config
else:
    from transformers import AutoConfig
    from retrieval import Suffix, group, read_data, seal
    from tail_cache import configure
from risk_value import differentiable

PIN = "8c3f673d744ae1c24cbb9f41597d8284ebe76f30195f0a12c8790c6e96230cb0"
LAYOUT = "6fc154e1b6c0dcbf2cab157723aa4ebc3eb36e9c9404f6ddf0f8e8279d8e106a"
TRAIN = tuple(range(8,16))
TEST = tuple(range(8))
MODES = ('stop','neutral','fixed','budget')


def archive(store,dst):
    from join_setup import read_config
    raw=(store/'joined-entry.py').read_bytes()
    cfg=read_config(raw)
    if sha(raw)!=PIN:
        # Only configuration text is consumed. Rebased archives have different
        # transport manifests. Check the new receipt retained by the stager.
        bound((store/'joined-transport.json').read_bytes(),cfg['manifest'])
    for name,s in cfg['files'].items():
        p=dst/name
        check(dst.resolve() in p.resolve().parents,'source location')
        p.parent.mkdir(parents=True,exist_ok=True)
        write(p,s.encode())
    sys.path[:0]=[str(dst.resolve()/p) for p in cfg['roots']]
    sys.modules['stateful_joint_io']=importlib.import_module('joint_io')
    return len(cfg['files'])


def full(bundle):
    from joint_recording import full_parameters
    return full_parameters(*bundle)


def identity(bundle):
    from backtrack_inputs import words
    return sha(b''.join(words(t) for _,t in full(bundle)))


class Context:
    def __init__(self,store,bank,assets,dst):
        configure()
        self.cfg=config(assets) if PORTABLE else AutoConfig.from_pretrained(str(assets),local_files_only=True,
                                            trust_remote_code=False).text_config
        self.weights,self.rows,self.ref=read_data(store/'activations')
        self.initial_suffix=seal(Suffix(self.cfg,self.weights))
        self.bank=bank
        self.records=json.loads(bound((bank/'BANK_MANIFEST.json').read_bytes(),BANK_JSON))['packets']
        check([p['split'] for p in self.records]==['eval']*8+['train']*8,'split')
        self.files=archive(store,dst)
        import input_model
        import carry_reference
        import source_loader
        import backtrack_inputs as reader
        from neural_media_model import SHAPES
        from stateful_phase_media import BODY_SHAPES
        self.engine=carry_reference.CarryReference(source_loader.load_reference(dst/'core/reference'))
        expected=tuple(('base.'+n,tuple(s),torch.float32) for n,s in SHAPES)
        expected+=tuple(('phase.'+n,tuple(s),torch.float64) for n,s in BODY_SHAPES.items())
        expected+=(('projection.weight',(44,),torch.float64),('projection.bias',(),torch.float64))
        self.raw=bound(b''.join((store/f'joined-weight-{j}').read_bytes() for j in range(4)),AFTER)
        self.layout=json.loads(bound((store/'joined-layout.json').read_bytes(),LAYOUT))
        self.template=input_model.after_model(tuple(reader.arrays(self.raw,self.layout,expected)),self.engine)
        self.check()
        print('source, model, bank ready',self.files,flush=True)

    def check(self):
        self.engine._guard()
        check(identity(self.template)==AFTER,'template mutated')

    def init(self,update):
        check(not (PORTABLE and update),'cached evaluation only')
        from input_model import after_model
        tail=Suffix(self.cfg,self.weights).requires_grad_(update)
        check(seal(tail)==self.initial_suffix,'encoder suffix')
        return tail,after_model(full(self.template),self.engine)

    def restore(self,path,receipt):
        from input_model import after_model
        bound(path.read_bytes(),receipt['file'])
        weights,named=torch.load(path,weights_only=True,map_location='cpu')
        tail=Suffix(self.cfg,weights).requires_grad_(False)
        bundle=after_model(named,self.engine)
        check(identity(bundle)==receipt['hepta'] and seal(tail)==receipt['encoder'],'restore')
        return tail,bundle

    def features(self,tail,i,initial=False):
        x=group(tail,self.rows[4*i:4*i+4])[0]
        if initial:
            check(torch.equal(x,self.ref[i]),'isolated suffix identity')
        return x

    def targets(self,i):
        import neural_media_codecs as codec
        def get(r):
            path=self.bank/r['name']
            check(self.bank.resolve() in path.resolve().parents,'target path')
            return bound(path.read_bytes(),r['sha256'])
        return tuple(codec.decode(m,get(r)) for m,r in enumerate(self.records[i]['targets']))


def tree(bundle,x,targets):
    from stateful_recursive import generate_two_step
    from neural_media_model import soft_quality
    t=generate_two_step(bundle[0],x,torch.ones(4),bundle[1],bundle[2])
    q=torch.stack([soft_quality(h.mode,h.raw,targets[h.mode]).double() for h in t.outputs])
    keys=[None]*73
    for leaf in t.terminals:
        i=position(leaf.path)
        check(keys[i] is None,'duplicate terminal')
        keys[i]=leaf.payload_indices
    quality=q[torch.tensor(keys,dtype=torch.long)]
    reward=quality.sum(1)/8+quality.amin(dim=1)/2-q.new_tensor([float(charge(i)) for i in range(73)])
    return t,[a for _,a in t.policy_logits],reward,quality


def value(logits,r,mode):
    return r[0] if mode=='stop' else differentiable(torch,logits,r,mode)


def probe(store,bank,assets,src):
    ctx=Context(store,bank,assets,src)
    tail,b=ctx.init(True)
    x=ctx.features(tail,8,True)
    t,l,r,q=tree(b,x,ctx.targets(8))
    v=value(l,r,'fixed')
    v.backward()
    ctx.check()
    print('grad',v.item(),[(n,p.grad.norm().item()) for n,p in tail.named_parameters()])
    print([(n,p.grad.norm().item()) for n,p in full(b) if p.grad is not None])
    from neural_media_tree import integer_policy
    print('counts',integer_policy(b[0].policy(t.states[0][1]).detach())[0])
