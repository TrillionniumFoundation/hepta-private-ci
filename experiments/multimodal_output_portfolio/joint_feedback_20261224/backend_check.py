"""Where do two CPU runs first diverge? All fingerprints pool the entire training batch."""
import hashlib
import json
from math import fsum,log
from pathlib import Path
import zipfile
import numpy as np
import scipy
import torch
import torch.nn.functional as F
from prepare import sha, AFTER, BANK_JSON, bound, write, dump
from saved import position, check, charge
from risk_value import ARMS, differentiable


def run(data,fresh,initial,guard,out):
    from stateful_recursive import generate_two_step
    from neural_media_model import soft_quality
    from neural_media_tree import integer_policy
    from joint_recording import full_parameters
    from backtrack_inputs import words
    def digest(b):
        return sha(b''.join(words(v) for _,v in full_parameters(*b)))
    check(digest(initial)==AFTER,'identity')
    marks={}
    def mark(k,*xs):
        d=marks.setdefault(k,hashlib.sha256())
        for v in xs:
            d.update(v if isinstance(v,bytes) else v.detach().contiguous().numpy().tobytes())
    fees=[float(charge(i)) for i in range(73)]
    def forward(b,i,record):
        x,y,raw=data[i]
        x=x.clone().requires_grad_(True)
        m=b[0]
        mask=torch.ones(4)
        t=generate_two_step(m,x,mask,b[1],b[2])
        q=torch.stack([soft_quality(h.mode,h.raw,y[h.mode]).double() for h in t.outputs])
        idx=[None]*73
        for terminal in t.terminals:
            idx[position(terminal.path)]=terminal.payload_indices
        a=q[torch.tensor(idx)]
        r=a.sum(1)/8+a.amin(1)/2-q.new_tensor(fees)
        l=[v for _,v in t.policy_logits]
        if record:
            with torch.no_grad():
                mark('features',x)
                mark('labels',*raw)
                w=m.base.weights
                z=torch.cat([F.linear(x[j],w['adapter_w'][j],w['adapter_b'][j]) for j in range(4)])
                mark('initial_linear',z)
                mark('initial_tanh',m.base.initial(x,mask))
                mark('root_physical',t.states[0][1].physical)
                mark('root_readout',m.readout32(t.states[0][1]))
                mark('root_logits',l[0])
                mark('actions',bytes(n for _,s in t.states for n in integer_policy(m.policy(s))[0]))
                mark('states',*(s.physical for _,s in t.states))
                mark('root_heads',*(h.raw for h in t.outputs[:4]))
                mark('tree_rewards',r)
                mark('text_quality',q[0])
                for j in range(1,4):
                    mark('quality_'+str(j),q[j])
                mark('all_logits',*l)
        return l,r
    results={}
    for mode in ARMS:
        b=fresh()
        named=dict(b[0].named_optimizer_tensors(*b[1:]))
        params=list(named.values())
        opt=torch.optim.Adam(params,lr=.0003,betas=(.9,.999),eps=1e-8,weight_decay=0.,foreach=False)
        logs=[]
        for j in range(6):
            opt.zero_grad(set_to_none=True)
            terms=[]
            for i in range(8,16):
                l,r=forward(b,i,j==0 and mode=='fixed')
                v=differentiable(torch,l,r,mode)
                loss=-v if mode=='neutral' else torch.exp(-v)
                terms.append(loss.item())
                loss.backward()
            d=8 if mode=='neutral' else fsum(terms)
            for t in params:
                t.grad.div_(d)
            if mode=='fixed' and not j:
                mark('gradient',*(p.grad for p in params))
            norm=float(torch.nn.utils.clip_grad_norm_(params,1.,error_if_nonfinite=True))
            opt.step()
            with torch.no_grad():
                for k,t in named.items():
                    cap=1. if k.startswith('phase.U_') or k=='projection.weight' else 4.
                    t.clamp_(-cap,cap)
            logs.append(dict(value=-fsum(terms)/8 if mode=='neutral' else -log(d/8),norm=norm,
                             checkpoint=digest(b)))
        guard()
        results[mode]=logs
        print(mode,logs[-1]['checkpoint'][:12],flush=True)
    write(out,dump(dict(torch=str(torch.__version__),numpy=np.__version__,scipy=scipy.__version__,
          marks={k:d.hexdigest() for k,d in marks.items()},fit=results)))


def original(case,src,out,runner=run):
    from lazy_check import load_model
    src.mkdir(mode=0o700)
    b,x,guard=load_model(case,src,None)
    from joint_train import clone
    import neural_media_codecs as codec
    data={}
    with zipfile.ZipFile(case/'inputs/panel.zip') as z:
        rows=json.loads(bound(z.read('BANK_MANIFEST.json'),BANK_JSON))['packets']
        for i in range(8,16):
            raw=[bound(z.read(r['name']),r['sha256']) for r in rows[i]['targets']]
            data[i]=(x[i],tuple(codec.decode(j,v) for j,v in enumerate(raw)),raw)
    runner(data,lambda:clone(b),b,guard,out)


def cache(store,bank,model,src,out,runner=run):
    from join_base import Context
    c=Context(store,bank,model,src)
    data={}
    for i in range(8,16):
        raw=[bound((bank/r['name']).read_bytes(),r['sha256']) for r in c.records[i]['targets']]
        data[i]=(c.ref[i],c.targets(i),raw)
    runner(data,lambda:c.init(False)[1],c.template,c.check,out)
