"""Frozen numerical comparators. Use freeze, select and score in sequence."""
import argparse
import platform
from time import perf_counter
from collections import defaultdict
import numpy as np
import scipy
import torch
from torch.nn import functional as F
from torchvision.datasets import MNIST,FashionMNIST
from confirmatory import prepare as training
from review_followup import methods as m
from train_small_models import MLP32,CNN8_16
from network import build_model
from .common import *

RUN=ROOT/'outputs/numerical'
DATA={'MNIST':(MNIST,'harness_private',[7,3]),'Fashion-MNIST':(FashionMNIST,'fashion_panel/private',[9,2,6])}
SEEDS=[4004,5005,6006]
OFFSETS=[.25,.5,.75,1,1.5,2,3,4,6]
SCALES=[.5,.75,1.1,1.25,1.5,2,2.5,3,4]
RANDOM=[-1,-.5,-.25,-.1,.1,.25,.5,1,2]
CUTS=[0,.10,.25,.50,1.]
CFG=read('review_followup/manifest.json')
FILES=['submission_analysis/numerics.py','submission_analysis/common.py','confirmatory/prepare.py','confirmatory/config.json','review_followup/methods.py','review_followup/manifest.json','confirmatory/baselines.py','train_small_models.py','network.py','submission_analysis/inventory.csv']
def plan():
    rows0=rows(HERE/'inventory.csv')
    cases={}
    for r in rows0:
        fam=r['families'].split('|')
        if not set(fam)&{'matched216','three_seed_US1','three_seed_US10','BASE'}:continue
        sha0=r['source_sha256']; ds=r['dataset']
        case=cases.setdefault(sha0,dict(id=sha0[:16],dataset=ds,seed=int(r['training_seed']),target=int(r['target_classes'] or -1),
                arch=r['architecture'],path=r['source_checkpoint'],source_sha256=sha0,groups=[]))
        for flag,name in [('matched216','matched'),('three_seed_US1','us1'),('three_seed_US10','us10'),('BASE','base')]:
            if flag in fam and name not in case['groups']:case['groups'].append(name)
        case['undersampled']='undersampled' in r['deficiency']
    cases=list(cases.values())
    for ds,(_,_,targets) in DATA.items():
        prev={int(r['target_classes']) for r in rows0 if r['dataset']==ds and r['deficiency']=='Target undersampled to 1%'}
        assert targets[-1] not in prev
        assert not {int(r['training_seed']) for r in rows0}&set(SEEDS)
        for t in targets:
            for seed in SEEDS:
                name=('mnist' if ds=='MNIST' else 'fashion')+f'_{t}_{seed}'
                path=RUN/'sources'/ds/str(seed)/f'US1_{t}'/'model.pt'
                cases.append(dict(id=name,dataset=ds,target=t,seed=seed,arch='MLP 784-32-10',path=str(path.relative_to(ROOT)),groups=['fresh'],undersampled=True))
    files=list(FILES)
    for cls,folder,_ in DATA.values():
        files.extend([folder+'/manifest.json',folder+'/repair.npz'])
        files.extend(str(p.relative_to(ROOT)) for p in sorted((ROOT/'data'/cls.__name__/'raw').glob('*ubyte')))
    return dict(cases=cases,files={n:sha(n) for n in files},random_seed=20261207,repetitions=30,random_strengths=RANDOM,bias_offsets=OFFSETS,scales=SCALES,alphas=CFG['settings']['strengths'],cutoffs=CUTS,seeds=SEEDS,adam=CFG['settings']['adam'],analytic=CFG['historical_analytical'],qp=CFG['settings']['constraint'],environment=dict(torch=torch.__version__,numpy=np.__version__,scipy=scipy.__version__,python=platform.python_version(),torch_threads=2),random_units='one Gaussian direction per repetition, unit RMS repair-logit shift, nine signed steps; uniform untargeted output index; bias-only uniform index',rank='highest admissible BA rounded to 14 decimal places, smaller update norm, earlier menu order',training_config=training.CONFIG)

def train_fresh(ds):
    cls,folder,targets=DATA[ds]
    p=read(folder+'/manifest.json')
    data=cls(ROOT/'data',train=True)
    val=training.data_for(p['validation_indices'],data)
    training.OUT=RUN/'sources'/ds
    for target in [None]+targets:
        ids=p['train_indices']
        if target is not None:
            own=[i for i in ids if int(data.targets[i])==target]
            drop=set(own[round(len(own)*.01):])
            ids=[i for i in ids if i not in drop]
            if ds=='MNIST' and target==7:assert hashlib.sha256(json.dumps(ids).encode()).hexdigest()==read('confirmatory/split_hashes.json')['US1_indices_sha256']
            if str(target) in p.get('undersampled_indices',{}):assert ids==p['undersampled_indices'][str(target)]
        inputs=training.data_for(ids,data)
        for seed in SEEDS:
            label=f'US1_{target}' if target is not None else 'BASE'
            info=training.train(seed,label,inputs,val)
            assert info['initialization_sha256']==read(training.OUT/str(seed)/'BASE/training.json')['initialization_sha256']

def load(case):
    state=torch.load(ROOT/case['path'],weights_only=True,map_location='cpu')
    if 'source_sha256' in case:assert sha(case['path'])==case['source_sha256']
    model=build_model() if '256' in case['arch'] else CNN8_16() if 'CNN' in case['arch'] else MLP32()
    model.load_state_dict(state);model.eval()
    if hasattr(model,'features'): features,head=model.features,model.classifier
    else: features,head=model[:-1],model[-1]
    return state,features,head.weight.detach(),head.bias.detach()

def hidden(f,x):
    with torch.no_grad():return torch.cat([f(batch) for batch in x.split(256)])

def metrics(pred,y):
    matrix=torch.bincount(y*10+pred,minlength=100).reshape(10,10)
    rec=(matrix.diag().double()/matrix.sum(1)).numpy()
    return rec

def rank_pass(src,rec,cut=0):
    gain=round(float(np.mean(rec-src)),14)
    return gain>0 and round(gain*100,10)>=cut and round(float(max(src-rec)),14)<=.02

def fingerprint(W,b):
    return hashlib.sha256(W.contiguous().numpy().tobytes()+b.contiguous().numpy().tobytes()).hexdigest()

def adaptive(H,y,W,b,mode):
    cfg=CFG['settings']['adam']
    we=W.clone().requires_grad_(mode=='adam_last_layer')
    be=b.clone().requires_grad_()
    opt=torch.optim.Adam([p for p in (we,be) if p.requires_grad],lr=cfg['learning_rate'])
    generator=torch.Generator().manual_seed(cfg['batch_seed'])
    for epoch in range(1,1001):
        for ids in torch.randperm(len(y),generator=generator).split(cfg['batch_size']):
            opt.zero_grad(set_to_none=True)
            F.cross_entropy(F.linear(H[ids],we,be),y[ids]).backward()
            opt.step()
        if epoch in cfg['candidate_epochs']:yield str(epoch),we.detach().clone(),be.detach().clone()

def menus(case,state,x,H,y,W,b,c):
    flags=case['groups']; cfg=CFG['settings']; alpha=cfg['strengths']
    if 'matched' in flags:
        yield 'scalar_bias','editable',0,[(str(v),W,b+F.one_hot(torch.tensor(c),10)*v) for v in OFFSETS],False
        if case['undersampled']:
            for method in ('adam_bias','adam_last_layer'):yield method,'editable',0,list(adaptive(H,y,W,b,method)),False
    if case['undersampled']:
        for method in ('row_scale','peer_norm'):
            ratio=None
            if method=='peer_norm' and W[c].norm()>0:ratio=torch.cat([W[:c],W[c+1:]]).norm(dim=1).median()/W[c].norm()
            menu=[]
            for v in (SCALES if method=='row_scale' else alpha):
                if method=='peer_norm' and (ratio is None or not ratio.isfinite()):continue
                ws=W.clone()
                ws[c]=W[c]*v if method=='row_scale' else W[c]+v*(ratio*W[c]-W[c])
                menu.append((str(v),ws,b))
            yield method,'weights_only',0,menu,False
    if 'us10' in flags or 'fresh' in flags:
        dirs,_=m.directions(state,x,y,c,CFG['historical_analytical'])
        for name,mode,strengths in [('analytical_original','all',[1.]),('analytical_local','localized',[1.]),('analytical_local_damped','localized',alpha)]:
            if name=='analytical_local' and 'fresh' not in flags:continue
            yield name,'weights_only',0,[(p.id,p.weight,b) for p in m.analytical_grid(state,dirs[mode],strengths,cfg['direction_order'],None if mode=='all' else c)],True
        q,a,_=m.constrained_grid(state,H,y,F.linear(H,W,b),c,3.,cfg['constraint'],alpha)
        dump(RUN/'histories'/(case['id']+'_solver.json'),a)
        yield 'qp_damped','weights_only',0,[(p.id,p.weight,b) for p in q if p.weight is not None and p.metadata['constraints_valid']],True
        yield 'adam_single_row','weights_only',0,[(p.id,p.weight,b) for p in m.adam(state,H,y,c,cfg['adam']) if p.metadata['epoch'] in cfg['adam']['candidate_epochs']],False
    if 'fresh' in flags:return
    modes=[]
    if 'matched' in flags:modes.extend([('random_untargeted','editable'),('random_bias','editable')])
    if set(flags)&{'us1','us10','base'}:modes.append(('random_untargeted','weights_only'))
    modes.append(('random_targeted','weights_only'))
    for mode,perm in modes:
        for rep in range(1,31):
            token=f'20261207/{case["id"]}/{mode}/{perm}/{rep}'
            gen=torch.Generator().manual_seed(int(hashlib.sha256(token.encode()).hexdigest()[:14],16))
            k=c if mode=='random_targeted' else int(torch.randint(10,(1,),generator=gen))
            d=torch.randn(W.shape[1],generator=gen) if mode!='random_bias' else torch.zeros_like(W[k])
            db=torch.randn((),generator=gen) if perm=='editable' else torch.tensor(0.)
            rms=(H@d+db).square().mean().sqrt()
            values=[]
            if rms.isfinite() and rms>0:
                for v in RANDOM:
                    ws=W.clone();bs=b.clone()
                    ws[k]+=v*d/rms;bs[k]+=v*db/rms
                    values.append((str(v),ws,bs))
            yield mode,perm,rep,values,False

def select_case(case,repair,val):
    state,f,W,b=load(case);x,y=repair;vx,vy=val;H=hidden(f,x);V=hidden(f,vx)
    p=F.linear(H,W,b).argmax(1);orig=metrics(p,y);c=int(orig.argmin());sv=metrics(F.linear(V,W,b).argmax(1),vy)
    history=[];choices=[];saved={};gen=menus(case,state,x,H,y,W,b,c)
    while True:
        t=perf_counter()
        try:name,perm,rep,grid,gates=next(gen)
        except StopIteration:break
        elapsed=perf_counter()-t
        evaluated=[]
        for i,(tag,w,bb) in enumerate(grid):
            if not torch.isfinite(w).all() or not torch.isfinite(bb).all():continue
            if perm=='weights_only':assert torch.equal(bb,b)
            if name in ('scalar_bias','adam_bias','random_bias'):assert torch.equal(w,W)
            rp=F.linear(H,w,bb).argmax(1);rr=metrics(rp,y);vr=metrics(F.linear(V,w,bb).argmax(1),vy)
            norm=float(torch.cat([(W-w).double().flatten(),(b-bb).double()]).norm())
            key=fingerprint(w,bb)
            obj=dict(tag=tag,digest=key,norm=norm,repair=rr.tolist(),validation=vr.tolist(),lost=int(((p==y)&(rp!=y)).sum()),order=i)
            evaluated.append((obj,w,bb));history.append(dict(method=name,permission=perm,rep=rep,**obj))
        for select in ['validation']+(['gate1','gate2'] if gates else []):
            for cut in (CUTS if rep else [0]):
                eligible=[]
                for obj,w,bb in evaluated:
                    if not obj['norm']:continue
                    rec=np.array(obj['validation' if select=='validation' else 'repair'])
                    anchor=sv if select=='validation' else orig
                    good=rank_pass(anchor,rec,cut) if select!='gate1' else round(float((rec-anchor).mean()),14)>0 and obj['lost']==0
                    if good:eligible.append(((round(float(rec.mean()),14),-obj['norm'],-obj['order']),obj,w,bb))
                best=max(eligible,key=lambda a:a[0]) if eligible else None
                if best:
                    _,obj,w,bb=best;saved[obj['digest']]=(w,bb)
                else:obj=None
                accepted=bool(obj and rank_pass(sv,np.array(obj['validation']),cut))
                choices.append(dict(method=name,permission=perm,rep=rep,selection=select,minimum_gain_pp=cut,
                    proposed=obj['digest'] if obj else '',tag=obj['tag'] if obj else '',accepted=accepted,
                    visible_validation_calls=1+len(evaluated) if select=='validation' else 0,
                    private_candidate_checks=int(bool(obj) and select!='validation'),candidate_count=len(grid),generation_seconds=elapsed,
                    val_gain_pp=100*float((np.asarray(obj['validation'])-sv).mean()) if obj else None,
                    val_worst_loss_pp=100*float(max(sv-np.asarray(obj['validation']))) if obj else None))
    folder=RUN/'histories';torch.save(saved,folder/(case['id']+'.pt'))
    dump(RUN/'histories'/(case['id']+'.json'),dict(source_sha256=sha(case['path']),source_validation=sv.tolist(),diagnosed=c,
            source_repair=orig.tolist(),choices=choices,candidates=history))

def score(plan):
    receipt=read(RUN/'selection_seal.json')
    assert all(sha(RUN/k)==v for k,v in receipt.items())
    out=[]
    for ds,(cls,_,_) in DATA.items():
        data=cls(ROOT/'data',train=False);x,y=training.data_for(range(len(data)),data)
        for case in (c for c in plan['cases'] if c['dataset']==ds):
            hist=read(RUN/'histories'/f"{case['id']}.json"); _,f,W,b=load(case)
            assert sha(case['path'])==hist['source_sha256']
            H=hidden(f,x);src=metrics(F.linear(H,W,b).argmax(1),y)
            saved=torch.load(RUN/'histories'/f"{case['id']}.pt",weights_only=True)
            tests={}
            for key,(w,bb) in saved.items():
                assert fingerprint(w,bb)==key
                tests[key]=metrics(F.linear(H,w,bb).argmax(1),y)
            for pick in hist['choices']:
                raw=tests.get(pick['proposed']);deployed=raw if pick['accepted'] else src
                diff=100*(deployed-src)
                out.append(dict(id=case['id'],dataset=ds,groups='|'.join(case['groups']),seed=case['seed'],arch=case['arch'],target=case['target'],source_sha256=hist['source_sha256'],diagnosed=hist['diagnosed'],**pick,
                    source_test_ba=float(src.mean()),deployed_test_gain_pp=float(diff.mean()),deployed_worst_loss_pp=float(-diff.min()),
                    deployed_target_recall_gain_pp=diff[case['target']] if case['target']>=0 else '',
                    target_test_recall=deployed[case['target']] if case['target']>=0 else '',
                    raw_test_gain_pp=float((raw-src).mean()*100) if raw is not None else '',
                    heldout=bool(pick['accepted'] and rank_pass(src,deployed))))
    for name,predicate in [('random_trials',lambda r:r['rep']>0),('additional_baselines',lambda r:not r['rep'] and 'fresh' not in r['groups']),('US10',lambda r:'us10' in r['groups'] and not r['rep']),('transfer',lambda r:'fresh' in r['groups'])]:
        write(RUN/(name+'.csv'),[r for r in out if predicate(r)])

def main():
    p=argparse.ArgumentParser();p.add_argument('stage',choices=['freeze','select','score']);args=p.parse_args()
    torch.set_num_threads(2)
    manifest=HERE/'frozen.json'
    if args.stage=='freeze':
        d=plan()
        expected=read(manifest)
        assert {k:v for k,v in d.items() if k!='environment'}=={k:v for k,v in expected.items() if k!='environment'}
        print('Frozen inputs and configuration verified. Replay environment:',d['environment'])
        return
    frozen=read(manifest);assert all(sha(k)==v for k,v in frozen['files'].items())
    if args.stage=='score':return score(frozen)
    folder=RUN/'histories';folder.mkdir(exist_ok=True,parents=True)
    for ds,(cls,foldername,_) in DATA.items():
        private=read(foldername+'/manifest.json');data=cls(ROOT/'data',train=True)
        repair=training.data_for(private['repair_indices'],data);val=training.data_for(private['validation_indices'],data)
        a=np.load(ROOT/foldername/'repair.npz');assert np.array_equal(repair[0].numpy(),a['inputs']) and np.array_equal(repair[1].numpy(),a['labels'])
        for group in ('existing','fresh'):
            if group=='fresh':train_fresh(ds)
            for c in frozen['cases']:
                if c['dataset']==ds and ('fresh' in c['groups'])==(group=='fresh'):
                    if (folder/(c['id']+'.json')).exists():continue
                    select_case(c,repair,val)
                    print('SELECT',ds,c['id'],flush=True)
    dump(RUN/'selection_seal.json',{str(p.relative_to(RUN)):sha(p) for p in sorted(folder.iterdir())})
if __name__=='__main__':main()
