"""A full kernel ridge comparator with all training rows as centers."""
from .route import CLOCK, PENS, HERE, load, np, risk, cdist
from .study import save
from adaptive.fit import features
from flow.paired import SEEDS
from scipy.linalg import cho_solve, cho_factor
from pathlib import Path
import argparse


def describe(x,task):
    if task=='digits':
        return x.reshape(len(x),-1)
    if task=='har':
        return features(x,'quadratic')[:,:-1]
    def stats(v):
        return np.c_[v.mean(1),v.std(1),np.diff(v,axis=1).std(1),v.max(1),v.min(1)]
    return np.c_[stats(x[:,:,:10]),stats(np.diff(x[:,:,10:],axis=1))]


def fit(x,y,n,task,seed):
    start=CLOCK()
    z=describe(x,task)
    mu=z[:n].mean(0)
    div=np.maximum(z[:n].std(0),1.e-5)*np.sqrt(z.shape[1])
    z=(z-mu)/div
    rows=[]
    k=np.exp(-.5*cdist(z,z[:n],'sqeuclidean'))
    mean=y[:n].mean(0)
    for lam in PENS:
        w=cho_solve(cho_factor(k[:n]+lam*np.eye(n),overwrite_a=True),y[:n]-mean)
        p=k[n:]@w+mean
        rows.append((risk(p,y[n:]),lam,w))
    mse,lam,w=min(rows,key=lambda row:row[0])
    model=(mu,div,z[:n],mean,w)
    return dict(task=task,seed=seed,pen=lam,val_mse=mse,search_s=CLOCK()-start,
                doubles=sum(a.size for a in model)),model


def run(root,out):
    stored=[]
    for task in ['av','digits','har']:
        for seed in SEEDS if task=='digits' else [13]:
            x,y,who,n,t=load(root,task,seed)
            row,model=fit(x[:t],y[:t],n,task,seed)
            print(row,flush=True)
            stored.append((row,model))
    save(out/'reference_lock.csv',[r for r,m in stored])
    test=[]
    for r,model in stored:
        x,y,who,n,t=load(root,r['task'],r['seed'])
        mu,div,z,mean,w=model
        start=CLOCK()
        a=(describe(x[t:],r['task'])-mu)/div
        p=np.exp(-.5*cdist(a,z,'sqeuclidean'))@w+mean
        sec=CLOCK()-start
        hit=p.argmax(1)==y[t:].argmax(1)
        test.append(dict(**r,mse=risk(p,y[t:]),accuracy=hit.mean(),correct=hit.sum(),
                         count=len(hit),inference_s=sec))
        print(test[-1],flush=True)
    save(out/'reference_test.csv',test)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root')
    p.add_argument('--out',type=Path,default=HERE)
    args=p.parse_args()
    args.out.mkdir(exist_ok=True,parents=True)
    run(args.root,args.out)
