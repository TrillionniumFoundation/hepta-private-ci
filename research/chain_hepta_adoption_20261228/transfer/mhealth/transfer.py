"""Out-of-person transfer to MHEALTH ankle motion. Select all readouts before test evaluation."""
from pathlib import Path
import itertools,sys,time,json,hashlib,os,math
import torch
import numpy as np
from tools.hcsn.event_encoder_task_20261228.models import Classifier
from tools.hcsn.event_encoder_task_20261228.shared import source_identities,profile,load_checkpoint,forward_batches

ARMS=['hcsn_full','gru','transformer','lif']
LAMBDAS=[1e-5,1e-3,.1,10.]
GRID=[.05,.1,.25,.5,1.,2.,4.]
PEOPLE=[[1,2],[3,4],[5,6],[7,8],[9,10]]
TARGET=Path(sys.argv[1])
CPU=Path(sys.argv[2])
RESULT=TARGET/'study'

def need(o,k):
    if not o:raise ValueError(k)
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def digest(b):return hashlib.sha256(b).hexdigest()
def emit(p,d):
    with p.open('x')as fd:json.dump(d,fd,sort_keys=True,indent=1,allow_nan=False)
def arrays(p,**items):
    with p.open('xb')as fd:np.savez_compressed(fd,**items)
    return sha(p)
def sources():
    review=read(CPU/'run/review.json')
    need(source_identities()==review['source'],'unchanged source')
    return dict(hepta=review['source'],study=sha(TARGET/'transfer.py'),design=sha(TARGET/'PLAN_ZH.md'),
                prepare=sha(TARGET/'PREPARE.json'),review=sha(CPU/'run/review.json'),
                selections=sha(CPU/'run/SELECTIONS.json'))
def preload():
    t=read(TARGET/'PREPARE.json')
    need(t['source_sha']==sha(TARGET/'prepare.py')and t['plan_sha']==sha(TARGET/'PLAN_ZH.md'),'plan')
    need(t['prepared_sha']==sha(TARGET/'windows.npz'),'sample')
    with np.load(TARGET/'windows.npz',allow_pickle=False) as a:
        x,y,g,k=[a[field].copy() for field in ('x','y','g','k')]
    need(x.shape==(2681,125,9)and np.all(np.isfinite(x)),'input')
    need(len(set(zip(g,k)))==2681 and set(g)==set(range(1,11)) and set(y)==set(range(12)),'coordinates')
    return x,y,g,k
def fold(a,i,phase):
    x,y,g,k=a
    test=np.isin(g,PEOPLE[i])
    validation=np.isin(g,PEOPLE[(i+1)%5])
    train=~(validation|test)
    need(len(set(g[train]))==6 and len(set(g[validation]))==len(set(g[test]))==2,'size')
    mean=x[train].mean((0,1),dtype=np.float64)
    scale=x[train].std((0,1),dtype=np.float64)
    need((scale>0).all(),'train scale')
    which=test if phase=='test'else train|validation
    rows=np.flatnonzero(which)
    if phase=='fit':rows=np.r_[np.flatnonzero(train),np.flatnonzero(validation)]
    z=np.clip((x[rows].astype(np.float64)-mean)/scale,-5,5)/5
    return torch.from_numpy(z.astype('float32')),y[rows],g[rows],rows,[mean.tolist(),scale.tolist()]
def setup():
    result=[dict(key='raw',arm='raw_ridge',seed=0,kind='raw',checkpoint=None)]
    review=read(CPU/'run/review.json')['results']
    for seed in range(3):
        for arm in ARMS:
            source=f'{arm}_seed{seed}'
            row=review[source]
            p=CPU/'run/fits'/source
            require=read(p/'TRAIN.json')
            need(sha(p/'TRAIN.json')==row['train_sha256']and row['status']=='complete','fit')
            for kind in ('initial','selected'):
                record=row['selected']if kind=='selected'else require['initial_checkpoint']
                result.append(dict(key=source+'_'+kind,source=source,arm=arm,seed=seed,kind=kind,checkpoint=record))
    return result
def representation(item):
    net=Classifier(item['arm'],item['seed']).eval()
    if item['checkpoint'] is not None:
        meta=item['checkpoint']
        load_checkpoint(net,CPU/'run/fits'/item['source']/meta['path'],meta['sha256'])
    net.requires_grad_(False)
    h=hashlib.sha256()
    h.update(item['arm'].encode())
    for k,x in net.body.state_dict().items():
        h.update(json.dumps([k,str(x.dtype),list(x.shape)],separators=(',',':')).encode())
        h.update(x.numpy().tobytes())
    return net,h.hexdigest()
def metric(logits,y,t=1.0):
    z=logits/t
    need(z.shape==(len(y),12)and np.isfinite(z).all(),'output')
    logp=np.logaddexp.reduce(z,axis=1)-z[np.arange(len(y)),y]
    who=z.argmax(1)
    return dict(hits=int((who==y).sum()),ce=float(logp.mean()))
def fit_one(f,y,p,nt):
    train=f[:nt].astype('float64')
    validation=f[nt:].astype('float64')
    ytrain=y[:nt]
    yval=y[nt:]
    mean=train.mean(0)
    sigma=np.maximum(train.std(0),1.e-6)
    design=np.column_stack(((train-mean)/sigma,np.ones(len(train))))
    use=np.column_stack(((validation-mean)/sigma,np.ones(len(validation))))
    G=design.T@design/len(train)
    H=design.T@np.eye(12)[ytrain]/len(train)
    coef=[];logits=[];scores=[];residual=[]
    for lam in LAMBDAS:
        a=G.copy()
        a[np.diag_indices(len(a))]+=lam
        a[-1,-1]=G[-1,-1]
        w=np.linalg.solve(a,H)
        res=float(np.abs(a@w-H).max())
        need(res<1e-8,'solver')
        coef.append(w);logits.append(use@w);scores.append(metric(logits[-1],yval));residual.append(res)
    best=max(range(4),key=lambda i:(scores[i]['hits'],-scores[i]['ce'],-i))
    losses=[metric(logits[best],yval,t)['ce']for t in GRID]
    cal=min(range(7),key=lambda i:(losses[i],i))
    pin=arrays(p,mean=mean,sigma=sigma,coefs=np.stack(coef),logits=np.stack(logits))
    return dict(best=best,temperature_index=cal,validation=scores,losses=losses,max_residual=max(residual),archive=pin)
def test_one(f,y,p,fit):
    need(sha(p)==fit['archive'],'head')
    with np.load(p,allow_pickle=False)as a:
        z=(f.astype('float64')-a['mean'])/a['sigma']
        scores=np.column_stack((z,np.ones(len(z))))@a['coefs'][fit['best']]
    return scores,dict(raw=metric(scores,y),calibrated=metric(scores,y,GRID[fit['temperature_index']]))
def do(phase):
    torch.set_num_threads(2)
    start=time.perf_counter()
    src=sources()
    plan=setup()
    frozen=RESULT/'frozen.json'
    if phase=='test':
        fs=read(frozen)
        need(fs['source']==src and len(fs['rows'])==125 and fs['plan']==plan,'frozen')
        need(fs['status']=='complete'and not fs['test_evaluated'],'stage')
        freeze=sha(frozen)
        for k,r in fs['rows'].items():need(sha(RESULT/'fit'/(k+'.npz'))==r['result']['archive'],'head')
    else:
        need(phase=='fit','stage')
        RESULT.mkdir()
        freeze=None
    out=RESULT/phase
    out.mkdir()
    corpus=preload()
    result=dict(source=src,plan=plan,rows={},status='running',phase=phase,profile=profile('cpu'),
                frozen=freeze,folds=[],lambdas=LAMBDAS,grid=GRID,test_evaluated=phase=='test')
    for i in range(5):
        x,y,g,rows,norm=fold(corpus,i,phase)
        norm_sha=digest(json.dumps(norm).encode())
        if phase=='test':need(norm_sha==fs['folds'][i]['norm_sha'],'standardization')
        binding=arrays(out/f'fold{i}.npz',rows=rows,y=y,g=g)
        result['folds'].append(dict(i=i,norm=norm,norm_sha=norm_sha,train_people=sorted(set(range(1,11))-set(PEOPLE[i])-set(PEOPLE[(i+1)%5])),
            test_people=PEOPLE[i],val_people=PEOPLE[(i+1)%5],sample_sha=binding))
        features={}
        for item in plan:
            mark=time.perf_counter()
            k=str(i)+'_'+item['key']
            model,body=representation(item)
            setup_seconds=time.perf_counter()-mark
            mark=time.perf_counter()
            reuse=body in features
            if not reuse:
                with torch.inference_mode():
                    feat=forward_batches(model,x,features=True).numpy().copy()
                need(feat.shape[0]==len(y)and np.isfinite(feat).all(),'finite')
                features[body]=feat
            f=features[body]
            seconds=time.perf_counter()-mark
            head=RESULT/'fit'/(k+'.npz')
            mark=time.perf_counter()
            if phase=='fit':
                r=fit_one(f,y,head,int(np.sum(~np.isin(g,PEOPLE[(i+1)%5]))))
            else:
                orig=fs['rows'][k]
                need(orig['body']==body,'same model')
                predictions,r=test_one(f,y,head,orig['result'])
                r['archive']=arrays(out/(k+'.npz'),logits=predictions)
            result['rows'][k]=dict(result=r,body=body,reused=reuse,feature_pin=digest(f.tobytes()),dimensions=list(f.shape),
                setup_s=setup_seconds,feature_s=seconds,head_s=time.perf_counter()-mark)
            emit(out/(k+'.json'),result['rows'][k])
            print(phase,k,round(seconds,3),reuse,flush=True)
    need(sources()==src and len(result['rows'])==125,'complete')
    if phase=='test':need(freeze==sha(frozen),'fixed')
    result.update(status='complete',elapsed_s=time.perf_counter()-start)
    emit(frozen if phase=='fit'else RESULT/'evaluation.json',result)
    print('finished',phase,result['elapsed_s'])
if __name__=='__main__':do(sys.argv[3])
