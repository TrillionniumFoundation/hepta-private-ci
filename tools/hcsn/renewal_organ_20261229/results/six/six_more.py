"""Update only development state assignments; preserve original word/gap priors."""
from six_align import assign,relabel,refit,marks,W,BASE
from six_curve import decode
from six_field import child,expand
from six_devscore import aggregate,evaluate,save
import numpy as np,time,hashlib
def trial(z,p,d,folds=(4,),modes=('hdiff','ediff'),rounds=4,penalty=.35,h=9,reg=.08,temp=.35,rank=32,shrink=.1):
    t=time.monotonic()
    f=z['meta'][:,0]%5
    assert set(f.tolist())=={2,3,4}
    bank=expand(child(p),z['frames'],z['offset'],modes)
    pred={};movement={}
    for a in folds:
        mask=f!=a
        init,prior=marks(z,mask,h)
        for arm,x in bank.items():
            tags=init
            for r in range(rounds+1):
                w=refit(x,tags,prior,h,reg,rank,shrink)
                if r>=3:
                    y=decode(x,z['offset'],~mask,w,temp,1.)
                    key=arm+'_'+str(r)
                    out=pred.setdefault(key,np.full((len(f),6),-1,dtype='i4'))
                    out[~mask]=y[~mask]
                    print(a,key,evaluate(z['meta'][~mask,2:],out[~mask]),round(time.monotonic()-t,3),flush=True)
                if r<rounds:
                    new=relabel(w,x,z,mask,h,temp,penalty)
                    assert np.all((new<0)==(init<0))
                    m=dict(used=int((tags>=0).sum()),different=int((tags!=new).sum()),
                        gap_change=int(((tags==W*h)!=(new==W*h)).sum()),from_init=int((init!=new).sum()))
                    m['tags_sha256']=hashlib.sha256(new.astype('<i4').tobytes()).hexdigest()
                    movement['%d_%s_%d'%(a,arm,r+1)]=m
                    tags=new
                    print('relabel',a,arm,r+1,m,round(time.monotonic()-t,3),flush=True)
    keep=np.isin(f,folds)
    params=dict(rounds=rounds,penalty=penalty,h=h,reg=reg,temp=temp,rank=rank,shrink=shrink)
    save(d,'revision.json',dict(params=params,changes=movement,score=aggregate(z['meta'][keep],{k:y[keep]for k,y in pred.items()})))
