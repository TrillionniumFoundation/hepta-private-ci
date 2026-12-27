"""Fit on one captured block, seal a private BF16 copy, test and always restore."""
from pathlib import Path
import json,sys,time,os,contextlib,math,io
import numpy as np
from steering import propose,rms
from prompts import prompts,binding
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'qwen_full'))
import driver as core
from driver import sha,pack,require,headroom,THINK_END,END,store
from probe import outcome
CODE='66539486ae891d09474468c8d85241d80723c447b0e49340f40980935c28fdda'
HOME=Path('rank1-v1')
TAGS=('positive','negative','background')
ARMS=('base','toolkit','aligned','gradient','random')
LAYER=22
clock=time.monotonic_ns
def token_batch(tok,items,kind):
    assert kind in TAGS
    if kind=='background':return core.batch(tok,[u['question'] for u in items],False)
    strings=[]
    for row in items:
        s=tok.apply_chat_template([dict(role='user',content=row['question'])],tokenize=False,
                  add_generation_prompt=True,enable_thinking=True)
        assert s.endswith('<think>\n')
        strings.append(s+row[kind])
    enc=tok(strings,padding=True,add_special_tokens=False,return_tensors='pt')
    assert (enc['attention_mask'][:,-1]==1).all()
    return {k:enc[k] for k in ('input_ids','attention_mask')}

def arr(t):
    return t.detach().float().numpy().astype('d')
def payload(t):
    import torch
    assert t.dtype==torch.bfloat16 and t.device.type=='cpu' and t.is_contiguous()
    return t.view(torch.uint16).numpy().tobytes()

def start():
    import torch
    assert binding()==CODE
    net,tok,_,meta=core.boot()
    layer=net.model.language_model.layers[LAYER]
    mod=layer.mlp
    t=mod.up_proj.weight
    t.set_(t.detach().clone())
    assert tuple(t.shape)==(3584,1024) and mod.up_proj.bias is mod.gate_proj.bias is mod.down_proj.bias is None
    tr=net.get_output_embeddings().weight[THINK_END]
    cfg=dict(base=sha(payload(t)),layer=LAYER,prompts=CODE,meta=meta,arms=list(ARMS),target=sha(payload(tr)),
             gate=sha(payload(mod.gate_proj.weight)),down=sha(payload(mod.down_proj.weight)),
             norm=sha(payload(layer.post_attention_layernorm.weight)),
             scripts={k:sha((HERE/k).read_bytes()) for k in ('steering.py','transfer.py','prompts.py')},
             score=sha(Path(sys.modules['probe'].__file__).read_bytes()))
    return net,tok,layer,t,cfg

@contextlib.contextmanager
def patch(t,raw,info):
    import torch
    before=payload(t)
    assert len(before)==len(raw) and sha(before)==info['base'] and sha(raw)==info['after']
    buf=t.view(torch.uint16).numpy()
    def assign(x):
        buf[:]=np.frombuffer(x,dtype='<u2').reshape(buf.shape)
        require(payload(t)==x and bool(torch.isfinite(t).all()),'readback')
    try:
        assign(raw)
        yield
    finally:
        assign(before)

def observe(net,layer,x):
    import torch
    h={}
    def keep(name,a):
        assert name not in h
        h[name]=a[:,-1,:].detach().clone()
    def boundary(m,args,z):
        keep('residual',args[0])
        keep('norm',z)
    def check_gate(m,args,z):
        keep('gate',z)
    def check_up(m,args,z):
        keep('up',z)
        keep('input',args[0])
    def check_down(m,args,z):
        keep('hidden',args[0])
        keep('out',z)
    handlers=[]
    try:
        for mod,fn in [(layer.post_attention_layernorm,boundary),(layer.mlp.gate_proj,check_gate),
                       (layer.mlp.up_proj,check_up),(layer.mlp.down_proj,check_down)]:
            handlers.append(mod.register_forward_hook(fn))
        z=core.next_token(net,x)
    finally:
        for handle in handlers:handle.remove()
    assert torch.equal(h['norm'],h['input'])
    w=layer.mlp.act_fn(h['gate'])
    assert torch.equal(w*h['up'],h['hidden'])
    return dict(h=arr(h['residual']),x=arr(h['norm']),a=arr(w),out=arr(h['out'])),z

def capture(net,layer,tok):
    start=clock()
    items=prompts('fit')
    bins=[];digests=[]
    for kind in TAGS:
        headroom()
        x=token_batch(tok,items,kind)
        d,z=observe(net,layer,x)
        bins.append(d)
        digests.append(sha(z.numpy().tobytes()))
    return {k:np.vstack([v[k] for v in bins]) for k in bins[0]},digests,(clock()-start)/1e9
def tx(f,data):
    if not f.exists():
        tmp=f.with_suffix('.part')
        with tmp.open('wb') as s:
            s.write(data);s.flush();os.fsync(s.fileno())
        os.link(tmp,f);tmp.unlink()
    assert f.read_bytes()==data
def fit():
    import torch
    net,tok,b,t,cfg=start()
    assert not (HOME/'sealed.json').exists()
    store(HOME/'config.json',cfg)
    obs,base_logits,seconds=capture(net,b,tok)
    h,x,act=(obs[k] for k in ('h','x','a'))
    norm=arr(b.post_attention_layernorm.weight)
    gate,up,down=[arr(q.weight) for q in (b.mlp.gate_proj,b.mlp.up_proj,b.mlp.down_proj)]
    target=arr(net.get_output_embeddings().weight[THINK_END])
    center=target/np.linalg.norm(target)
    limit=.02*np.linalg.norm(up)
    results={}
    k=len(h)//3
    for arm in ARMS[1:]:
        headroom()
        u,v,m=propose(h,norm,gate,up,down,target,x,act,arm)
        start_time=clock()
        D=np.outer(u,v).astype('f4')
        size=float(np.linalg.norm(D.astype('d')))
        radius=min(size,limit) if arm!='random' else results['aligned']['radius']
        assert size>0 and np.isfinite(size)
        candidate=D.astype('d')*(radius/size)
        updated=torch.from_numpy((up+candidate).astype('f4')).to(torch.bfloat16)
        delta=arr(updated)-up
        assert np.isfinite(delta).all()
        code=payload(updated)
        path=HOME/(arm+'.u16')
        tx(path,code)
        proj=lambda d: ((x@d.T)*act)@(down.T@center)
        info=dict(m,base=cfg['base'],after=sha(code),radius=float(radius),proposed=size,actual=float(np.linalg.norm(delta)),
                  changed=int(np.count_nonzero(delta)),packing_error=float(np.linalg.norm(candidate-delta)),
                  proj_unconstrained=float(proj(D)[:k].mean()),proj_rounded=[float(s.mean()) for s in np.split(proj(delta),3)],
                  serialize_s=(clock()-start_time)/1e9)
        if arm=='aligned':direct=delta
        if arm=='gradient':
            info['vs_aligned']=dict(word_diff=int(np.count_nonzero(delta-direct)),distance=float(np.linalg.norm(delta-direct)))
        with patch(t,path.read_bytes(),info):
            assert payload(t)==code
        results[arm]=info
        print('sealed candidate',arm,info['changed'],flush=True)
    assert sha(payload(t))==cfg['base']
    core.verify_assets()
    m=dict(config=sha(pack(cfg)),readouts=results,inputs=base_logits,radius_limit=float(limit),
           capture_s=seconds,norm_input_max_difference=float(abs(x-rms(h,norm)).max()),
           observations={key:sha(v.tobytes()) for key,v in obs.items()},restored=True,active=False)
    store(HOME/'sealed.json',m)
    print(json.dumps(dict(sealed=sha(pack(m)),n=len(results))),flush=True)
def assess(net,b,x,rows,kind,reference=None):
    """Compare exact model at the last position, including full, unmasked vocabulary."""
    import torch
    obs,z=observe(net,b,x)
    logp=z.double().log_softmax(1)
    peak=z.argmax(1)
    if reference is None:reference=(obs,logp)
    ref,p=reference
    # Eager model equations are upstream of this one MLP edit at the last token,
    # and earlier positions at this layer do not feed back within this layer.
    for name in ('h','x','a'):assert np.array_equal(ref[name],obs[name])
    target=arr(net.get_output_embeddings().weight[THINK_END])
    unit=target/np.linalg.norm(target)
    diff=obs['out']-ref['out']
    ref_top=p.argmax(1)
    digit=torch.tensor([15+v['target'] for v in rows])
    n=len(rows)
    def total(v):return float(v.sum())
    def count(x):return int(x.sum())
    ex=peak==THINK_END
    digits=peak==digit
    was=ref_top==digit
    before=ref_top==THINK_END
    return dict(n=n,exit=count(ex),exit_up=count(ex&~before),exit_down=count(before&~ex),
                digit=count(digits),digit_up=count(digits&~was),digit_down=count(was&~digits),
                same=count(ref_top==peak),log_exit=total(logp[:,THINK_END]),
                log_digit=total(logp[torch.arange(n),digit]),kl=total(p.exp()*(p-logp)),
                block_proj=total(diff@unit),block_norm=total(np.linalg.norm(diff,axis=1))),reference

def add(out,d):
    for k,v in d.items():out[k]=out.get(k,0)+v
def generate(net,tok,x,rows,force=False):
    import torch
    if force:
        x={k:torch.cat([v,torch.full_like(v[:,-1:],1 if k=='attention_mask' else THINK_END)],1) for k,v in x.items()}
    ids=core.greedy(net,x,12-int(force))
    buf={}
    bits=[]
    for r,z in zip(rows,ids,strict=True):
        z=([THINK_END] if force else [])+z
        q=outcome(z,12,True,tok,r['target'])
        bits.append(q['correct'])
        add(buf,q)
    return buf,bits
def batchset(tok,rows,bs):
    for j in range(0,len(rows),bs):
        now=rows[j:j+bs]
        yield j,now,{kind:token_batch(tok,now,kind) for kind in TAGS}
def evaluate(pin):
    cfg=json.loads((HOME/'config.json').read_bytes())
    seal=(HOME/'sealed.json').read_bytes()
    assert sha(seal)==pin
    plan=json.loads(seal)
    net,tok,b,t,cfg2=start()
    assert cfg==cfg2 and sha(pack(cfg))==plan['config']
    assert not plan['active'] and plan['restored']
    base=payload(t)
    assert sha(base)==cfg['base']
    fit_x=token_batch(tok,prompts('fit'),'positive')
    def sentinel():
        headroom()
        z=core.next_token(net,fit_x)
        assert sha(z.numpy().tobytes())==plan['inputs'][0]
    sentinel()
    refs={}
    for arm in ARMS:
        dest=HOME/(arm+'.json')
        if arm!='base' and dest.exists():
            item=json.loads(dest.read_bytes())
            assert item['arm']==arm and item['pin']==pin and item['restored']
            continue
        headroom()
        guard=contextlib.nullcontext()
        if arm!='base':
            info=plan['readouts'][arm]
            guard=patch(t,(HOME/(arm+'.u16')).read_bytes(),info)
        stats={};generation={arm:{}};bits={arm:[]}
        times=dict(evaluate=0.,generate=0.)
        if arm=='base':generation['forced']={};bits['forced']=[]
        groups=[]
        with guard:
            for split in ('transfer','stress'):
                rows=prompts(split)
                for j,group,batches in batchset(tok,rows,5):
                    for kind,z in batches.items():
                        headroom()
                        key=split,kind,j
                        st=clock()
                        result,ref=assess(net,b,z,group,kind,refs.get(key))
                        times['evaluate']+=(clock()-st)/1.e9
                        if arm=='base':refs[key]=ref
                        add(stats.setdefault(split+'_'+kind,{}),result)
                        groups.append([split,kind,j,sha(z['input_ids'].numpy().tobytes())])
                    if split=='transfer':
                        for name in generation:
                            headroom()
                            st=clock()
                            d,v=generate(net,tok,batches['positive'],group,name=='forced')
                            times['generate']+=(clock()-st)/1.e9
                            add(generation[name],d);bits[name].extend(v)
                print('checked',arm,split,flush=True)
        assert payload(t)==base
        sentinel()
        detail=dict(pin=pin,arm=arm,generation=generation,correct=bits,stats=stats,groups=sha(pack(groups)),restored=True)
        if dest.exists():
            prior=json.loads(dest.read_bytes())
            assert all(prior[k]==v for k,v in detail.items())
        else:store(dest,dict(detail,wall=times))
    assert payload(t)==base
    core.verify_assets()
    # Merge private arms, preserving only aggregate outcomes in the public receipt.
    metrics={};generations={};bits={};wall={};seals={};inputs=set()
    for arm in ARMS:
        blob=(HOME/(arm+'.json')).read_bytes()
        data=json.loads(blob)
        assert data['pin']==pin and data['restored'] and data['arm']==arm
        metrics[arm]=data['stats'];generations.update(data['generation'])
        bits.update(data['correct']);wall[arm]=data['wall']
        seals[arm]=sha(blob);inputs.add(data['groups'])
    assert len(inputs)==1 and all(len(v)==20 for v in bits.values())
    from probe import paired
    out=dict(pin=pin,config=cfg,metrics=metrics,generation=generations,
             pairing={arm:paired(bits['base'],r) for arm,r in bits.items()},wall=wall,shards=seals,
             inputs=next(iter(inputs)),restored=True,activated=False)
    store(HOME/'report.json',out)
    print(json.dumps(dict(report=sha(pack(out)),bytes=len(pack(out)))),flush=True)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    if sys.argv[1:]==['fit']:fit()
    elif len(sys.argv)==3 and sys.argv[1]=='evaluate':evaluate(sys.argv[2])
    else:raise ValueError('fit or evaluate SHA')
