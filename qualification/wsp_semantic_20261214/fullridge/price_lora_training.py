"""Actual 2313-parameter price-LoRA gradient control, from pinned post-LN Z.

The encoder and ACT parameters are frozen. All four declared price LoRA
factors are trainable; full first-layer base preactivations are recomputed.
No live model is modified. This is retrospective classification research.
"""
import ast, gzip, hashlib, io, json, os, resource, sys, time
from pathlib import Path
from types import SimpleNamespace
os.environ.update(OPENBLAS_NUM_THREADS='2',OMP_NUM_THREADS='2',MKL_NUM_THREADS='2')
import numpy as np
import torch
from torch.nn import functional as F

READER_SHA='d6bcc8b7b3ac30553b6487899aac2131d03b3a3f9302fc6ac1e024800d35c928'
KEYS={'A1':'model.scorer.1.A','B1':'model.scorer.1.B',
      'A3':'model.scorer.3.A','B3':'model.scorer.3.B'}


def reader(path):
    raw=Path(path).read_bytes();assert hashlib.sha256(raw).hexdigest()==READER_SHA
    tree=ast.parse(raw)
    keep={'sha','pinned','tensor','read_base','inputs'}
    nodes=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in keep
           or isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id in {'BASE','ADAPTER','SETTLED'} for t in n.targets)]
    assert sum(isinstance(n,ast.FunctionDef) for n in nodes)==5
    ns=dict(np=np,Path=Path,hashlib=hashlib,gzip=gzip,io=io,json=json)
    exec(compile(ast.Module(body=nodes,type_ignores=[]),str(path),'exec'),ns)
    return SimpleNamespace(**{k:ns[k] for k in keep|{'BASE','ADAPTER','SETTLED'}})


def quality(z,y,mask,day):
    valid=mask&(y>=0);z=z[valid].astype(float);label=y[valid];d=day[valid]
    z-=z.max(axis=1,keepdims=True)
    lse=np.log(np.exp(z).sum(axis=1));p=np.exp(z-lse[:,None])
    loss=lse-z[np.arange(len(z)),label];pred=z.argmax(axis=1)
    confusion=np.zeros((7,7),dtype='int64');np.add.at(confusion,(label,pred),1)
    return dict(n=len(z),hits=int((pred==label).sum()),nll_row=float(loss.mean()),
                nll_day=float(np.mean([loss[d==x].mean() for x in np.unique(d)])),
                brier=float(((p-np.eye(7)[label])**2).sum(axis=1).mean()),
                confusion=confusion.tolist(),predicted_counts=np.bincount(pred,minlength=7).tolist())


def main():
    began=time.monotonic();torch.set_num_threads(2);torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    cfg=json.load(sys.stdin);dest=Path(cfg['output']);dest.mkdir(parents=True,exist_ok=True)
    R=reader(cfg['reader']);source,oldh,cached,lab,blocks=R.inputs(cfg)
    w3,b3=R.read_base(cfg['base'])
    with Path(cfg['base']).open('rb') as f:
        n=int.from_bytes(f.read(8),'little');meta=json.loads(f.read(n));base={}
        for name,shape in [('scorer.1.weight',(768,768)),('scorer.1.bias',(768,))]:
            q=meta[name];assert tuple(q['shape'])==shape
            lo,hi=q['data_offsets'];f.seek(8+n+lo)
            a=np.frombuffer(f.read(hi-lo),dtype={'F16':'<f2','F32':'<f4'}[q['dtype']]).astype('float32').reshape(shape)
            assert np.isfinite(a).all();base[name]=a
    rows=[];cache=Path(cfg['cache']);zi=0
    for directory,digest in [(cache,'f4d4724c28bb2a3e4af53b7e4ff44af027df5718252a2eaaba190ff235bb53ea'),
                             (cache/'merged','3620228dfce035b4881ad0cdd42f300d9dc8f44ab41ffd104d7e331d80cab175')]:
        meta=json.loads(gzip.decompress(R.pinned(directory/'panel1248.gz',digest)))
        for name,dig in meta['blocks']:
            assert dig==blocks[zi];zi+=1
            with np.load(io.BytesIO(R.pinned(directory/name,dig)),allow_pickle=False) as a:
                rows.extend((int(i),z.copy()) for i,z in zip(a['ix'],a['Z'],strict=True))
    rows.sort(key=lambda x:x[0]);assert np.array_equal(np.array([i for i,_ in rows]),lab['ix'])
    x=torch.from_numpy(np.stack([z for _,z in rows]).astype('float32'))
    del rows
    assert x.shape==(935,7,768)
    W=torch.from_numpy(w3.reshape(1,768));bias=torch.tensor([b3])
    with torch.no_grad():
        pre=F.linear(x,torch.from_numpy(base['scorer.1.weight']),torch.from_numpy(base['scorer.1.bias']))
        rest=F.gelu(pre[:,:,4:],approximate='none')
    original={k:torch.from_numpy(R.tensor(source,v).copy()) for k,v in KEYS.items()}
    assert sum(p.numel() for p in original.values())==2313
    def predict(params,ids,double=False):
        xx,ss,hh=x[ids],pre[ids,:,:4],rest[ids]
        ww,bb=W,bias
        if double:xx,ss,hh,ww,bb=[a.double() for a in (xx,ss,hh,ww,bb)]
        h4=F.gelu(ss+F.linear(F.linear(xx,params['A1']),params['B1']),approximate='none')
        hidden=torch.cat([h4,hh],dim=-1)
        return (F.linear(hidden,ww,bb)+F.linear(F.linear(hidden,params['A3']),params['B3'])).reshape(-1,7)
    allids=torch.arange(935)
    with torch.no_grad(): baseline=predict(original,allids).numpy()
    parity=float(np.abs(baseline.astype(float)-cached).max());assert parity<5.e-5,parity
    unchanged_hidden=float(np.abs(rest.numpy()-oldh[:,:,4:]).max())
    del oldh,base
    y=lab['y'][:,0].astype(int);day=lab['day'];part=lab['part']
    B=(part=='B')&(y>=0);C=part=='C';test=part=='F'
    bid=torch.from_numpy(np.flatnonzero(B));target=torch.from_numpy(y[B])
    bcids=torch.from_numpy(np.flatnonzero(B|C))
    assert len(bid)==200
    # Four directional finite-difference checks cover all trainable factors.
    p64={k:v.double().clone().requires_grad_() for k,v in original.items()}
    checkids=bid[:8];loss=F.cross_entropy(predict(p64,checkids,True),target[:8])
    gs=torch.autograd.grad(loss,tuple(p64.values()));torch.manual_seed(20261214)
    fd=[]
    for (key,p),g in zip(p64.items(),gs,strict=True):
        d=torch.randn_like(p);d=d/torch.linalg.vector_norm(d)
        plus=dict(p64);minus=dict(p64);plus[key]=p+1.e-5*d;minus[key]=p-1.e-5*d
        numerical=(F.cross_entropy(predict(plus,checkids,True),target[:8])-F.cross_entropy(predict(minus,checkids,True),target[:8]))/(2.e-5)
        error=abs(float(numerical.detach())-float((g*d).sum()))
        assert error<1.e-7,(key,error)
        fd.append(dict(factor=key,absolute_error=error))
    del p64,gs
    offset=8+int.from_bytes(source[:8],'little');ameta=json.loads(source[8:offset])
    old_products=[original['B1']@original['A1'],original['B3']@original['A3']]
    counts=np.bincount(y[B],minlength=7);prob=(counts+.5)/(len(target)+3.5)
    prior=np.broadcast_to(np.log(prob),(935,7)).copy()
    out=dict(schema='hepta.wsp.actual-price-lora-gradient.v1',complete=False,
             base_sha256=R.BASE,adapter_sha256=R.ADAPTER,settlement_sha256=R.SETTLED,
             reader_sha256=READER_SHA,block_sha256=blocks,
             scope='All 2313 price-LoRA factors from actual cached Z; frozen encoder, base tensors and ACT factors.',
             trainable_parameters=2313,cached_logit_max_abs=parity,
             cached_argmax_changes=int((baseline.argmax(1)!=cached.argmax(1)).sum()),
             unaffected_hidden_max_abs=unchanged_hidden,finite_difference=fd,
             optimizer='full-batch Adam, prior-centered effective-product L2, gradient norm clip 1',
             learning_rates=[.001,.01,.1],regularization=[0.,.0001],checkpoints=[100,300,1000],
             seed_note='One original initialization and deterministic full-batch training. No independent seed or checkpoint claim.',
             torch=torch.__version__,threads=2,F_is_reused_history=True,production_eligible=False,
             baseline={k:quality(baseline,y,m,day) for k,m in [('B',B),('C',C)]},
             fixed_B_prior={k:quality(prior,y,m,day) for k,m in [('B',B),('C',C)]},
             setup_seconds=time.monotonic()-began)
    records=[];models={}
    for lr in (.001,.01,.1):
      for reg in (0.,.0001):
        params={k:torch.nn.Parameter(v.clone()) for k,v in original.items()}
        opt=torch.optim.Adam(list(params.values()),lr=lr,betas=(.9,.999),eps=1.e-8,weight_decay=0,foreach=False)
        elapsed=0.
        for step in range(1,1001):
            start=time.monotonic();opt.zero_grad(set_to_none=True)
            logits=predict(params,bid);ce=F.cross_entropy(logits,target)
            penalty=(params['B1']@params['A1']-old_products[0]).square().sum()+(params['B3']@params['A3']-old_products[1]).square().sum()
            loss=ce+reg*penalty;assert torch.isfinite(loss)
            loss.backward();torch.nn.utils.clip_grad_norm_(list(params.values()),1.,error_if_nonfinite=True);opt.step()
            elapsed+=time.monotonic()-start
            if step not in (100,300,1000):continue
            name=f'lr{lr:g}_reg{reg:g}_s{step}';image=bytearray(source)
            for k,fullname in KEYS.items():
                lo,hi=ameta[fullname]['data_offsets'];v=params[k].detach().numpy().astype('<f4')
                assert v.tobytes().__len__()==hi-lo and np.isfinite(v).all()
                image[offset+lo:offset+hi]=v.tobytes()
            path=dest/(name+'.safetensors');path.write_bytes(image);written=path.read_bytes();assert image==written
            physical={k:torch.from_numpy(R.tensor(written,fullname)) for k,fullname in KEYS.items()}
            with torch.no_grad():
                logits=np.full((935,7),np.nan,dtype='float32')
                logits[B|C]=predict(physical,bcids).numpy()
                product_change=float(torch.sqrt((physical['B1']@physical['A1']-old_products[0]).square().sum()+(physical['B3']@physical['A3']-old_products[1]).square().sum()))
            assert np.isfinite(logits[B|C]).all()
            admissible=bool(np.abs(logits[B|C]).max()<4096 and abs(float(physical['B3'][0,0]))>1.e-12)
            restored=bytearray(written)
            for fullname in KEYS.values():
                lo,hi=ameta[fullname]['data_offsets'];restored[offset+lo:offset+hi]=source[offset+lo:offset+hi]
            path.write_bytes(restored);assert path.read_bytes()==source
            r=dict(id=name,lr=lr,regularization=reg,steps=step,optimizer_seconds=elapsed,
                   loss_before_last_update=float(loss.detach()),effective_product_change_norm=product_change,
                   admissible=admissible,candidate_sha256=R.sha(written),restored_sha256=R.sha(path.read_bytes()),
                   changed_values=sum(int((physical[k].numpy()!=original[k].numpy()).sum()) for k in KEYS),
                   B=quality(logits,y,B,day),C=quality(logits,y,C,day))
            records.append(r);models[name]=(logits,written)
        out['candidates']=records
        (dest/'partial.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
    baseline_record=dict(id='original',C=out['baseline']['C'],effective_product_change_norm=0.,steps=0,lr=0.,regularization=0.)
    chosen=min([baseline_record]+[q for q in records if q['admissible']],
               key=lambda q:(q['C']['nll_day'],q['effective_product_change_norm'],q['steps'],q['lr'],-q['regularization']))
    fixed='lr0.01_reg0.0001_s1000'
    out.update(C_selected=chosen['id'],fixed_primary=fixed,selection_frozen_before_F=True,
               selection='C day-mean NLL, original included; then effective product norm, fewer steps, lower lr, higher regularization.')
    out['test']={};out['test_domain']={}
    for name in sorted(set([chosen['id'],fixed,'original'])):
        if name=='original':logits=baseline
        else:
            written=models[name][1]
            physical={k:torch.from_numpy(R.tensor(written,fullname)) for k,fullname in KEYS.items()}
            logits=models[name][0].copy()
            with torch.no_grad():logits[test]=predict(physical,torch.from_numpy(np.flatnonzero(test))).numpy()
        finite=bool(np.isfinite(logits[test]).all())
        admissible=bool(finite and np.abs(logits[test]).max()<4096)
        out['test_domain'][name]=dict(finite=finite,within_logit_bound=admissible,used_for_selection=False)
        out['test'][name]=quality(logits,y,test,day) if admissible else dict(invalid_test_domain=True)
    out['fixed_B_prior']['F']=quality(prior,y,test,day)
    if chosen['id']!='original':(dest/'selected_classification_only.safetensors').write_bytes(models[chosen['id']][1])
    assert R.sha(Path(cfg['adapter']).read_bytes())==R.ADAPTER
    out.update(complete=True,seconds=time.monotonic()-began,source_unchanged=True,
               peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
               limitation='More editable factors than the matched final-row convex benchmark. No claim that this nonconvex optimizer reaches a global optimum. Classification only; no NDU return claim.')
    (dest/'result.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
    print(json.dumps(out,allow_nan=False),flush=True)


if __name__=='__main__':main()
