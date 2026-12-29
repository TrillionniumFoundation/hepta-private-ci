"""Bind the upstream QR summary to the DSADS affine classifier and the centered ridge objective."""
import itertools, math, runpy, sys, json
from pathlib import Path
import numpy as np

def study(merger,feature,checks,windows,model):
    m=runpy.run_path(str(checks))
    fixed,digest,need=m['fixed'],m['digest'],m['need']
    qr=fixed(merger,'qr_summary','a57f6dfbc3ab9e6a74a10dbd9d17912e7efb910b56ff8ab34f23b163f355e3f8')
    feat=fixed(feature,'f','c0e67ea8604c64c87096b5cb6f0e2aebcacb4e02faec6f38d00b139842bd425f')
    blob=model.read_bytes()
    need(digest(blob)==m['SEED'],'model')
    head=blob[:144]
    teacher=np.frombuffer(blob[144:],'<f4').astype(float).reshape(145,19).T
    with np.load(windows,allow_pickle=False)as z:
        x,y,g,k=[z[name].astype('<f4' if name=='x' else '<i8')for name in ('x','y','g','k')]
    need([digest(t.tobytes())for t in (x,y,g,k)]==m['PROJECTION'],'source')
    train=np.isin(g,[2,3,4])
    h=np.c_[feat.design(feat.normalize(x[train],head),'F'),np.ones(train.sum())]
    ids=np.flatnonzero(train)
    groups=g[train]
    n=len(ids)
    need(n==3420,'retained')
    logs=m['center'](m['logprobs'](h@teacher.T))
    indicator=np.eye(19)[y[train]]-1./19.
    panels=[]
    for task,d in [('observations',logs),('ridge',indicator)]:
        coordinate='F144-v1/affine/DSADS-0-18/'+digest(head)+'/'+task
        parts=[qr.leaf(h[groups==p],d[groups==p],ids[groups==p],coordinate)for p in (2,3,4)]
        for order in itertools.permutations(range(3)):
            left,mid,right=[parts[j]for j in order]
            for path in ('left','right'):
                root=qr.merge(qr.merge(left,mid),right) if path=='left' else qr.merge(left,qr.merge(mid,right))
                need(root.row_ids==tuple(ids),'sample roster')
                summary=root
                # Derive the pooled feature standard deviations from R alone.
                b=root.r[:,-1]
                f=root.r[:,:-1]
                avg=(b@f)/n
                centered=f-b[:,None]*avg
                sd=np.sqrt(np.sum(centered**2,axis=0)/n)
                sd[sd<1e-6]=1.
                base=np.zeros_like(teacher)
                if task=='ridge':
                    penalty=np.c_[np.diag(sd*math.sqrt(.01*n)),np.zeros(144)]
                    # These 144 rows are internal algebraic constraints only.
                    reg=qr.leaf(penalty,np.zeros((144,19)),range(len(x),len(x)+144),coordinate)
                    summary=qr.merge(root,reg)
                    base[:,-1]=1./19.
                w,info=qr.recover(summary,prior=base)
                raw_loss=np.square(h@(w-w.mean(0)).T-d).sum()
                reg_loss=float(np.square(penalty@(w-w.mean(0)).T).sum())if task=='ridge' else 0.
                value=info['squared_objective']
                need(abs(float(raw_loss)+reg_loss-value)<1e-8,'loss')
                restored=w if task=='ridge' else w+teacher.mean(0,keepdims=True)
                out=restored.astype('<f4')
                panels.append(dict(task=task,order=[2+i for i in order],path=path,rank=info['rank'],
                      numeric=info['summary_numeric_bytes'],row_ids=len(root.row_ids),fit_rows=info['original_rows'],
                      max_scale_error=float(abs(sd-h[:,:-1].std(axis=0)).max()),packet=digest(head+out.T.tobytes()),
                      words=int((out==teacher).sum()),loss=value,raw_loss=float(raw_loss),reg_loss=reg_loss,
                      leaf_residual=float(sum(t.residual_squared for t in parts)),merged_residual=float(root.residual_squared),
                      norm_error=float(np.linalg.norm(restored-teacher))))
    return dict(model=m['SEED'],numpy=np.__version__,source=digest(merger.read_bytes()),groups=[2,3,4],
                observations=n,synthetic_penalty_rows=144,features=145,outputs=19,records=panels)

if __name__=='__main__':
    print(json.dumps(study(*map(Path,sys.argv[1:])),sort_keys=True,allow_nan=False))
