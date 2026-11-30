"""Stochastic paired CCA on real packets, evaluated by held-person exact-window retrieval."""
import argparse
import json
from pathlib import Path
import sys
import time

import numpy as np
import torch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'parallel_packet'))
from fit import word_prob


def whiten(c):
    return torch.linalg.cholesky((c+c.T)/2+.01*torch.eye(len(c),dtype=c.dtype,device=c.device))


def cca(ca,cb,cab,dims=12,objective=False):
    a=whiten(ca);b=whiten(cb)
    cross=torch.linalg.solve_triangular(a,cab,upper=False)
    cross=torch.linalg.solve_triangular(b,cross.T,upper=False).T
    if objective:return torch.linalg.svdvals(cross)[:dims].sum()
    u,s,vh=torch.linalg.svd(cross,full_matrices=False)
    return (torch.linalg.solve_triangular(a.T,u[:,:dims],upper=True),
            torch.linalg.solve_triangular(b.T,vh[:dims].T,upper=True),s[:dims])


def direct_sender(x,z):
    a=x.flatten(0,1);b=z.flatten(0,1);a=a-a.mean(0);b=b-b.mean(0);n=len(a)
    wa,wb,_=cca(a.T@a/n,b.T@b/n,a.T@b/n,6)
    signs=wa[wa.abs().argmax(0),torch.arange(wa.shape[1])].sign()
    senders=[]
    for rows,w in [(x,wa*signs),(z,wb*signs)]:
        proj=rows@w;gain=1.5/proj.flatten(0,1).std(0,correction=0).clamp(min=1e-8)
        bias=-gain*torch.quantile(proj.flatten(0,1),.5,dim=0)
        senders.append(torch.cat([w*gain,bias[None,:]]).T.contiguous())
    return senders


def statistics(p,features,noise):
    n,width,_=p.shape; d=features.shape[1]
    mean_per=p@features
    mean=mean_per.reshape(n,-1);offset=mean.mean(0);center=mean-offset
    cov=center.T@center/n
    if noise:
        second=(features.T[None,:,:]*p.mean(0)[:,None,:])@features
        corr=second - mean_per.permute(1,2,0)@mean_per.transpose(0,1)/n
        cov=cov+torch.block_diag(*corr.unbind())
    return center,cov,offset


def paired(x,z,wa,wb,f,noise,objective=False):
    a,ca,ma=statistics(word_prob(x,wa),f,noise);b,cb,mb=statistics(word_prob(z,wb),f,noise)
    res=cca(ca,cb,a.T@b/len(a),objective=objective)
    return res if objective else (*res,ma,mb)


def unit(y):
    return y/np.maximum(np.linalg.norm(y,axis=1,keepdims=True),1e-14)


def rank_metrics(sim,mask,harmonic):
    diag=sim.diagonal()[:,None]
    # Repeated words produce exactly tied scores. Use a uniform order of members of the tie.
    eq=(sim==diag)&mask;better=(sim>diag)&mask
    g=better.sum(1);e=eq.sum(1);size=mask.sum(1)
    if (e==0).any():raise ValueError('paired target absent')
    hit=lambda k:np.clip((k-g)/e,0,1)
    reciprocal=(harmonic[g+e]-harmonic[g])/e
    return np.stack([hit(1),hit(5),reciprocal],axis=-1),size


def assess(embeddings,sub,activity):
    n=len(sub);harmonic=np.r_[0.,np.cumsum(1/np.arange(1,n+1))]
    valid=(sub[:,None]==sub)&(activity[:,None]==activity);full=np.ones((n,n),dtype=bool)
    sums=np.zeros((2,n,3));draws=0
    for a,b in embeddings:
        sim=unit(a)@unit(b).T
        for task,mask in enumerate([valid,full]):
            for scores in (sim,sim.T):
                res,_=rank_metrics(scores,mask,harmonic);sums[task]+=res
        draws+=1
    sums/=2*draws;report={};summary={}
    for task,(mode,mask) in enumerate([('within_person_activity',valid),('all',full)]):
        size=mask.sum(1);included=size>1
        report[mode]={str(person):sums[task,(sub==person)&included].mean(0).tolist() for person in np.unique(sub)}
        chance=np.stack([1/size,np.minimum(5,size)/size,harmonic[size]/size],-1)
        summary[mode]=dict(macro=np.mean(list(report[mode].values()),0).tolist(),chance_macro=np.mean([chance[(sub==s)&included].mean(0) for s in np.unique(sub)],0).tolist(),
            candidate_range=[int(size[included].min()),int(size[included].max())],included=int(included.sum()))
    return dict(per_person=report,summary=summary,draws=draws)


def packets(x,w,f,readout,mean,u):
    p=word_prob(x,w).detach().numpy();bounds=p.cumsum(-1);n,width,_=p.shape
    codes=np.empty((n,width),dtype=np.int64)
    for j in range(width):codes[:,j]=(bounds[:,j,:]<u[:,j,None]).sum(1).clip(max=63)
    return (f.detach().numpy()[codes].reshape(n,-1)-mean.detach().numpy())@readout.detach().numpy()


def evaluate(x,z,wa,wb,f,head,sub,activity):
    ma,mb,s,oa,ob=head; rng=np.random.default_rng(88127)
    def draws():
        for _ in range(16):
            a=packets(x,wa,f,ma,oa,rng.random((len(x),len(wa))))
            b=packets(z,wb,f,mb,ob,rng.random((len(z),len(wb))))
            yield a,b
    return assess(draws(),sub,activity)


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('cohort',type=Path);ap.add_argument('features',type=Path);ap.add_argument('output',type=Path);args=ap.parse_args()
    torch.set_default_dtype(torch.float64);torch.set_num_threads(1)
    data=np.load(args.cohort);alph=json.loads(args.features.read_text())['features'];as_t=lambda k:torch.from_numpy(data[k])
    x=as_t('train_acc');z=as_t('train_gyro');xt=as_t('test_acc');zt=as_t('test_gyro');sub=data['test_subject'];activity=data['test_activity'];results={}
    start=time.perf_counter();a=x.flatten(1);b=z.flatten(1);oa=a.mean(0);ob=b.mean(0);a=a-oa;b=b-ob;n=len(a)
    ma,mb,s=cca(a.T@a/n,b.T@b/n,a.T@b/n)
    seconds=time.perf_counter()-start;results['raw_cca']=assess([(((xt.flatten(1)-oa)@ma).numpy(),((zt.flatten(1)-ob)@mb).numpy())],sub,activity)
    results['raw_cca'].update(fit_seconds=seconds,train_correlations=s.tolist());args.output.write_text(json.dumps(results,indent=2)+'\n')
    for label,arm,noise,steps in [('priced_direct','physical',True,0),('priced_mean_only','physical',False,0),('noprice_direct','noFeedback',True,0),('plain_direct','plain',True,0),('priced_bp','physical',True,40)]:
        start=time.perf_counter();wa,wb=direct_sender(x,z);f=torch.tensor(alph[arm],dtype=x.dtype);curve=[]
        if steps:
            wa.requires_grad_();wb.requires_grad_();opt=torch.optim.Adam([wa,wb],lr=.01)
            for _ in range(steps):
                obj=paired(x,z,wa,wb,f,noise,True);curve.append(obj.item());opt.zero_grad();(-obj).backward();opt.step()
            wa=wa.detach();wb=wb.detach()
        head=paired(x,z,wa,wb,f,noise);seconds=time.perf_counter()-start
        results[label]=evaluate(xt,zt,wa,wb,f,head,sub,activity)
        results[label].update(fit_seconds=seconds,train_correlations=head[2].tolist(),bp_curve=curve)
        args.output.write_text(json.dumps(results,indent=2)+'\n');print(label,results[label]['summary'],flush=True)
