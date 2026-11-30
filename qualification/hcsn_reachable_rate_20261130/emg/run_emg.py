"""Matched direct and gradient fits and participant-held evaluation, UCI 481."""
import argparse
import itertools
import json
import os
from pathlib import Path
import sys
import time
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key] = '1'
START = time.perf_counter()
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'dvs_transfer'))
from prepare_emg import digest, dump, prepare, SPLITS
import numpy as np
from scipy.linalg import solve
from scipy.special import logsumexp
import joblib
import sklearn
from sklearn.svm import SVC
import torch
from torch import nn
from torch.nn import functional as F
import transfer as prior
prior.D = prior.study.D = 8
prior.C = prior.study.C = 6
from als import fit_surrogate
T,D,H,C = prior.T,prior.D,prior.H,prior.C
SEEDS = prior.SEEDS
BASE_ARMS = ('teacher','lda','svm','supervised','pca','random','weighted','als','als_credit','als_off')
FIT_ARMS = ('bp','hybrid','lif','attention')
PORT = {n: ('credit_loss' if n=='als_credit' else 'off' if n=='als_off' else 'american_put')
        for n in BASE_ARMS + FIT_ARMS}


def read(data, split):
    meta = json.loads((data/(split+'.json')).read_text())
    assert digest(data/(split+'.npz'))==meta['feature_file_sha256']
    with np.load(data/(split+'.npz')) as pack:
        return pack['X'],pack['y'],pack['u'],meta


def verify_split(meta1, meta2):
    assert set(meta1['participants']).isdisjoint(meta2['participants'])
    assert {s['feature_sha256'] for s in meta1['segments']}.isdisjoint(s['feature_sha256'] for s in meta2['segments'])


def standardize(x, norm):
    return torch.from_numpy(((x-norm['center'])/norm['scale']).astype(np.float32))


def fit_projection(x,y,teacher,seed):
    start=time.perf_counter()
    bases=prior.bases(x,teacher,seed)
    clock={'ordinary_pca_random_joint_s':time.perf_counter()-start}
    t=time.perf_counter()
    A=(teacher['weight']/teacher['scale'][:,None]).reshape(T,D,C).transpose(1,0,2).reshape(D,T*C)
    frames=x.reshape(-1,D).astype(float)
    frames-=frames.mean(0)
    S=frames.T@frames/len(frames)
    values,V=np.linalg.eigh(S+.001*np.trace(S)/D*np.eye(D))
    assert values.min()>0
    sqrt=(V*values**.5)@V.T
    inv=(V*values**-.5)@V.T
    left=np.linalg.svd(sqrt@A,full_matrices=False)[0][:,:H]
    bases['weighted']=prior.signs(np.linalg.qr(inv@left,mode='reduced')[0])
    clock['weighted_after_teacher_s']=time.perf_counter()-t
    t=time.perf_counter()
    U,B,mu,base,blocks=fit_surrogate(x.astype(float),y,bases['weighted'])
    bases['als']=prior.signs(np.linalg.qr(U,mode='reduced')[0])
    clock['als_after_weighted_s']=time.perf_counter()-t
    return bases,clock,blocks


def standardized_flat(x,center,scale):
    return (x.reshape(len(x),-1).astype(float)-center)/scale


def general_stats(logits,y,u,only_top1=False):
    pred=logits.astype(int) if only_top1 else logits.argmax(1)
    hits=pred==y
    nll=(None if only_top1 else logsumexp(logits,axis=1)-logits[np.arange(len(y)),y])
    def group(idx):
        row={'n':int(idx.sum()),'hit':int(hits[idx].sum()),'accuracy':float(hits[idx].mean())}
        if nll is not None:row['nll']=float(nll[idx].mean())
        return row
    us={str(s):group(u==s) for s in sorted(set(u))}
    return {'pooled': group(np.ones(len(y),bool)), 'by_subject':us,
            'subject_accuracy':float(np.mean([r['accuracy'] for r in us.values()])),
            'by_class':{str(s+1):group(y==s) for s in range(C)}}


def restore_logits(name,base,seed,x):
    if name=='teacher':
        with np.load(base/'teacher.npz') as h:return prior.predict_linear(x.numpy(),h)
    if name in ('lda','svm'):
        with np.load(base/'flat.npz') as h:flat=standardized_flat(x.numpy(),h['center'],h['scale'])
        if name=='svm':return joblib.load(base/'svm.joblib').predict(flat)
        with np.load(base/'lda.npz') as h:return flat@h['slope']+h['bias']
    model=prior.study.model_for(name,seed) if name in ('lif','attention') else prior.Physical(PORT[name])
    model.load_state_dict(torch.load(base/(name+'.pt'), map_location='cpu', weights_only=True))
    return prior.batch_scores(model,name,x)


def fit(data,out,seed):
    start=time.perf_counter()
    base=out/str(seed);base.mkdir(parents=True,exist_ok=False)
    X,y,u,m=read(data,'fit');Xd,yd,ud,md=read(data,'dev');verify_split(m,md)
    center=X.mean((0,1),dtype=np.float64);scale=X.astype(float).std((0,1)).clip(1e-6)
    norm={'center':center,'scale':scale}
    xt,xd=standardize(X,norm),standardize(Xd,norm)
    yt=torch.from_numpy(y);np.savez(base/'norm.npz',**norm)
    torch.manual_seed(seed)
    x=xt.numpy()
    records={}
    def save_time(name,t):records[name]={'fit_checkpoint_s':time.perf_counter()-t}
    t=time.perf_counter()
    teacher=prior.normalized_fit(x,y);np.savez(base/'teacher.npz',**teacher);save_time('teacher',t)
    bases,clocks,blocks=fit_projection(x,y,teacher,seed);np.savez(base/'bases.npz',**bases)
    t=time.perf_counter()
    flat=x.reshape(len(x),-1).astype(float);fc,fs=flat.mean(0),flat.std(0).clip(1e-6)
    flat=standardized_flat(x,fc,fs);np.savez(base/'flat.npz',center=fc,scale=fs)
    clocks['shared_flat_standardizer_s']=time.perf_counter()-t
    t=time.perf_counter()
    class_means=np.array([flat[y==j].mean(0) for j in range(C)])
    residual=flat-class_means[y];cov=residual.T@residual/(len(y)-C)
    shrunk=.9*cov+.1*np.trace(cov)/len(cov)*np.eye(len(cov))
    slope=solve(shrunk,class_means.T,assume_a='pos');bias=-.5*np.sum(class_means*slope.T,axis=1)-np.log(C)
    np.savez(base/'lda.npz',slope=slope,bias=bias);save_time('lda',t)
    t=time.perf_counter();svm=SVC(C=10,gamma=1/(T*D)).fit(flat,y)
    joblib.dump(svm,base/'svm.joblib');save_time('svm',t)
    for name in BASE_ARMS[3:]:
        t=time.perf_counter()
        basis=bases['als' if name.startswith('als') else name]
        net=prior.direct(PORT[name],basis,xt,yt)
        torch.save(net.state_dict(),base/(name+'.pt'));save_time(name,t)
    rng=np.random.default_rng(seed+11000)
    epochs=[rng.permutation(len(y)) for j in range(4)]
    np.save(base/'order.npy',np.array(epochs))
    for name in FIT_ARMS:
        t=time.perf_counter();torch.manual_seed(seed)
        if name=='hybrid':
            model=prior.Physical(PORT[name]);model.load_state_dict(torch.load(base/'als.pt',weights_only=True))
        elif name=='bp':model=prior.direct(PORT[name],bases['random'],xt,yt,fit_head=False)
        else:model=prior.study.model_for(name,seed)
        optimizer=torch.optim.Adam(model.parameters(),lr=.003 if name in ('bp','hybrid') else .008)
        steps=0
        for order in epochs:
            for i in range(0,len(y),24):
                ix=order[i:i+24];optimizer.zero_grad(set_to_none=True)
                loss=F.cross_entropy(prior.task_forward(model,name,xt[ix]),yt[ix])
                if not torch.isfinite(loss):raise ValueError((seed,name,steps))
                loss.backward()
                if name in ('bp','hybrid'):nn.utils.clip_grad_norm_(model.parameters(),1,error_if_nonfinite=True)
                optimizer.step();steps+=1
        torch.save(model.state_dict(),base/(name+'.pt'));save_time(name,t)
        records[name].update(steps=steps,gradient_label_exposures=4*len(y))
        print(seed,name,records[name]['fit_checkpoint_s'],flush=True)
    fit_s=time.perf_counter()-start
    for name in BASE_ARMS+FIT_ARMS:
        t=time.perf_counter()
        values=restore_logits(name,base,seed,xd);records[name]['dev']=general_stats(values,yd,ud,name=='svm')
        records[name]['dev_reload_score_s']=time.perf_counter()-t
    files={p.name:digest(p) for p in base.iterdir() if p.is_file()}
    dump(base/'seal.json',{'seed':seed,'files':files,'fit_rows':len(y),'dev_rows':len(yd),'fit_only_all_arms_s':fit_s,
                          'fit_and_dev_including_imports_s':time.perf_counter()-START,
                          'projection_clock_s':clocks,'als_objective_trace':blocks,
                          'arms':records,'source_train':digest(data/'fit.json'),'source_dev':digest(data/'dev.json'),
                          'protocol_sha256':digest(HERE/'PROTOCOL.md'),'torch':str(torch.__version__),'sklearn':sklearn.__version__})


def score(archive,data,out):
    all_seals={}
    for seed in SEEDS:
        base=out/str(seed);s=json.loads((base/'seal.json').read_text())
        for f,h in s['files'].items():assert digest(base/f)==h
        assert s['protocol_sha256']==digest(HERE/'PROTOCOL.md')
        all_seals[str(seed)]=digest(base/'seal.json')
    dump(out/'all_sealed.json',all_seals)
    prepare(archive,'test',data)
    X,y,u,meta=read(data,'test')
    for prior_set in ('fit','dev'):
        verify_split(meta,json.loads((data/(prior_set+'.json')).read_text()))
    held={'y':y,'u':u};rows={}
    for seed in SEEDS:
        base=out/str(seed);rows[str(seed)]={}
        with np.load(base/'norm.npz') as n:x=standardize(X,n)
        for name in BASE_ARMS+FIT_ARMS:
            logits=restore_logits(name,base,seed,x);held[f'{seed}_{name}']=logits
            rows[str(seed)][name]=general_stats(logits,y,u,name=='svm')
    np.savez_compressed(out/'held.npz',**held)
    people=sorted(set(u))
    avg={}
    for name in BASE_ARMS+FIT_ARMS:
        reports=[s[name] for s in rows.values()]
        av=np.mean([[s['by_subject'][str(i)]['accuracy'] for i in people] for s in reports],axis=0)
        avg[name]={'by_subject':av.tolist(),'subject_accuracy':float(av.mean()),
                   'pooled_accuracy':float(np.mean([s['pooled']['accuracy'] for s in reports])),
                   'pooled_correct_by_seed':[s['pooled']['hit'] for s in reports],
                   'per_class_recall':np.mean([[s['by_class'][str(i)]['accuracy'] for i in range(1,7)] for s in reports],axis=0).tolist()}
        if name!='svm':avg[name]['pooled_nll']=float(np.mean([s['pooled']['nll'] for s in reports]))
    primary={};signs=np.array(list(itertools.product((-1,1),repeat=len(people))))
    rng=np.random.default_rng(240115);boot=rng.integers(0,len(people),(20000,len(people)))
    for n in ('bp','attention','lda'):
        delta=np.array(avg['als']['by_subject'])-avg[n]['by_subject']
        p=float(np.mean(abs((signs*delta).mean(1))>=abs(delta.mean())-1e-12))
        primary[n]={'difference':float(delta.mean()),'subject_difference':delta.tolist(),'p':p,
                    'paired_bootstrap_95':np.percentile(delta[boot].mean(1),[2.5,97.5]).tolist()}
    adjusted=0
    for i,n in enumerate(sorted(primary,key=lambda n:primary[n]['p'])):
        adjusted=max(adjusted,min(1.,(3-i)*primary[n]['p']));primary[n]['holm']=adjusted
    dump(out/'scores.json',{'per_seed':rows,'means':avg,'primary':primary,'test_subjects':list(map(int,people)),
                            'held_rows':len(y),'held_sha256':digest(out/'held.npz'),'seals':all_seals,
                            'score_including_test_parse_and_import_s':time.perf_counter()-START})


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('op',choices=('fit','score'));p.add_argument('--data',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    p.add_argument('--seed',type=int,choices=SEEDS);p.add_argument('--archive',type=Path)
    a=p.parse_args();torch.set_num_threads(1);torch.set_num_interop_threads(1)
    if a.op=='fit':fit(a.data,a.out,a.seed)
    else:score(a.archive,a.data,a.out)
