"""Reproduce subject-separated cross-sensor event forecasts from original UCI HAR."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryFile
from zipfile import ZipFile
import shutil
import numpy as np
from scipy.optimize import minimize,minimize_scalar
from scipy.special import expit, logsumexp, softmax
from operators import cells,components,gaussian

def datasets(archive):
    if sha256(archive.read_bytes()).hexdigest()!='c00b803081a5c797cd5e4b83700a9810b38d53d9d84e01917e090e1fdbc81031':
        raise ValueError("wrong UCI HAR archive")
    with ZipFile(archive) as outer, TemporaryFile() as inner:
        with outer.open('UCI HAR Dataset.zip') as f:shutil.copyfileobj(f,inner)
        inner.seek(0)
        with ZipFile(inner) as z:
            data=[]
            for split in ('train','test'):
                prefix=f'UCI HAR Dataset/{split}/'
                def read(name):
                    with z.open(prefix+name+'_'+split+'.txt') as f:return np.loadtxt(f)
                subject=read('subject').astype(int); activity=read('y')
                ix=np.sort(np.concatenate([np.flatnonzero((subject==s)&(activity==a))[::2]
                    for s in np.unique(subject) for a in np.unique(activity)]))
                x=np.stack([read('Inertial Signals/'+sensor+'_x')[ix] for sensor in ('body_acc','body_gyro')],axis=1)
                data.append((x,subject[ix],ix))
    return data

def covariates(x):
    history=x[:,:,:64];delta=np.diff(history,axis=2)
    rms=np.sqrt(np.mean(delta**2,axis=2)).clip(1e-8)
    sd=history.std(axis=2).clip(1e-8)
    return np.stack((np.log(rms),np.log(sd),(history[:,:,-1]-history.mean(axis=2))/sd,
                   (history[:,:,-1]-history[:,:,-17])/(4*rms)),axis=2)

def excursions(x,h):
    return (x[:,:,64:64+h].max(axis=2)-x[:,:,63]).clip(0)

def clf(x,y,te,classes):
    mu=x.mean(axis=0);std=x.std(axis=0).clip(1e-8)
    def design(a):return np.column_stack((np.ones(len(a)),(a-mu)/std))
    source=design(x);hold=design(te);one=np.eye(classes)[y]
    def objective(v):
        w=v.reshape(-1,classes);z=source@w
        p=softmax(z,axis=1);g=source.T@(p-one);g[1:]+=w[1:]
        loss=np.sum(logsumexp(z,axis=1)-z[np.arange(len(y)),y])+.5*np.sum(w[1:]**2)
        return loss/len(y),g.ravel()/len(y)
    out=minimize(objective,np.zeros(source.shape[1]*classes),jac=True,method='L-BFGS-B',
                 options={'maxiter':500,'gtol':1e-9,'ftol':1e-13})
    if not out.success:raise RuntimeError(out.message)
    return softmax(hold@out.x.reshape(-1,classes),axis=1)

def marginals(x,y,te):
    return np.column_stack([clf(x[:,j],y[:,j],te[:,j],2)[:,1] for j in range(2)]).clip(.005,.995)

def ecode(y):return y[:,0]+2*y[:,1]

def dependence(p,y,test):
    idx=np.arange(len(y));a,b=p.T;c,d=test.T;target=ecode(y)
    train_ports=components(a,b);test_ports=components(c,d)
    by_model=np.stack([cells(a,b,train_ports[:,k])[idx,target] for k in range(3)],axis=-1)
    def wm(f):return np.r_[1-f.sum(),f]
    def obj(f):
        prob=(by_model@wm(f)).clip(1e-14)
        return -np.log(prob).mean(),-((by_model[:,1:]-by_model[:,:1])/prob[:,None]).mean(axis=0)
    opt=minimize(obj,[.10,.10],jac=True,bounds=[(0,1),(0,1)],constraints=[{'type':'ineq','fun':lambda f:1-1e-6-sum(f)}],
              method='SLSQP',options={'ftol':1e-12,'maxiter':250})
    if not opt.success:raise RuntimeError(opt.message)
    def nll(rho):
        pr=cells(a,b,gaussian(a,b,rho))[idx,target]
        return -np.log(pr.clip(1e-14)).mean()
    g=minimize_scalar(nll,bounds=(-.95,.95),method='bounded',options={'xatol':1e-8})
    w=wm(opt.x)
    return {'independent':cells(c,d,c*d),'mixture':cells(c,d,test_ports@w),
            'gaussian':cells(c,d,gaussian(c,d,g.x))},dict(independent=w[0],same=w[1],opposite=w[2],gaussian_rho=g.x)

def score(probs,y,subjects):
    joint=ecode(y); use=np.arange(len(y)); out={}
    for key,pr in probs.items():
        assert abs(pr.sum(axis=1)-1).max()<1e-10 and pr.min()>-1e-12
        loss=-np.log(pr[use,joint].clip(1e-14));brier=(pr[:,3]-(joint==3))**2
        subj=[[int(s),float(loss[subjects==s].mean()),float(brier[subjects==s].mean())] for s in np.unique(subjects)]
        out[key]=dict(nll=float(np.mean([r[1] for r in subj])),joint_brier=float(np.mean([r[2] for r in subj])),subject=subj)
    rng=np.random.default_rng(8083);idx=rng.integers(0,9,(10000,9))
    for key in ('independent','gaussian','direct'):
        diff=np.array(out['mixture']['subject'])[:,1]-np.array(out[key]['subject'])[:,1]
        out['mixture']['nll_minus_'+key]=dict(mean=float(diff.mean()),interval=np.quantile(diff[idx].mean(axis=1),[.025,.975]).tolist())
    return out

def main(archive,out):
    (tr,s,itr),(te,st,ite)=datasets(archive)
    threshold=np.median([np.median(excursions(tr[s==a],16),axis=0) for a in np.unique(s)],axis=0)
    assert np.all(threshold>0) and set(s).isdisjoint(st)
    source,test=covariates(tr),covariates(te); subjects=np.unique(s)
    result=dict(train=len(tr),test=len(te),train_people=subjects.tolist(),test_people=np.unique(st).tolist(),
        thresholds=threshold.tolist(),train_id_sha256=sha256(itr.astype('<i4').tobytes()).hexdigest(),
        test_id_sha256=sha256(ite.astype('<i4').tobytes()).hexdigest(),horizons={})
    for h in (8,16,32):
        y=(excursions(tr,h)>=threshold).astype(int);truth=(excursions(te,h)>=threshold).astype(int)
        p=np.zeros(y.shape,dtype=float)
        for k in range(5):
            val=np.isin(s,subjects[k::5]);p[val]=marginals(source[~val],y[~val],source[val])
        held=marginals(source,y,test)
        probs,pars=dependence(p,y,held)
        probs['direct']=clf(source.reshape(len(tr),-1),ecode(y),test.reshape(len(te),-1),4)
        result['horizons'][h]=dict(params=pars,counts=np.bincount(ecode(truth),minlength=4).tolist(),
            scores=score(probs,truth,st))
    out.write_text(json.dumps(result,indent=2)+'\n')
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('archive',type=Path);ap.add_argument('output',type=Path)
    a=ap.parse_args();main(a.archive,a.output)
