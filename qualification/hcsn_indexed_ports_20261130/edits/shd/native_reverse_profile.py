"""Same-core reverse-BP variable projection comparator for the ROG drive curvature runs."""
import argparse
import importlib.util
import io
import json
import os
from pathlib import Path
from time import perf_counter
from zipfile import ZipFile,ZIP_DEFLATED
import numpy as np
import torch


def grad(x,y,mix,table,obs,mu,sd,w):
    W=torch.tensor(mix,requires_grad=True);K=torch.tensor(table);slope=K.diff(dim=0)
    O=torch.tensor(obs);m=torch.tensor(mu);s=torch.tensor(sd);cw=torch.tensor(w[:-1]);cb=torch.tensor(w[-1])
    for i in range(0,len(x),32):
        xx=torch.as_tensor(x[i:i+32]);yy=torch.as_tensor(y[i:i+32]);n=len(xx)
        z=32*(1+torch.tanh(xx@W[:,:20].T+W[:,20]));ix=z.long().clamp(0,63)
        kr=K[ix]+(z-ix)[...,None,None]*slope[ix];state=torch.zeros(n,20,1,6,dtype=torch.float64);state[...,2]=1;seq=[]
        for kt in kr.unbind(1):
            state=state@kt;seq.append((state@O).squeeze(-2))
        f=torch.stack(seq,1).reshape(n,6,8,20,3).mean(2).reshape(n,360)
        (((f-m)/s@cw+cb-yy).square().sum()/len(x)).backward()
    return W.grad.numpy().ravel().copy()


def direction(g,pairs):
    v=g.copy()
    if not pairs:return -.5*v/np.linalg.norm(v)
    aa=[]
    for s,y,r in reversed(pairs):
        a=r*(s@v);aa.append(a);v-=a*y
    s,y,_=pairs[-1];v*=s@y/(y@y)
    for (s,y,r),a in zip(pairs,reversed(aa)):v+=s*(a-r*(y@v))
    v=-v
    if v@g>=0:v=-g
    return v*min(1,.5/np.linalg.norm(v))


def run(q):
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    spec=importlib.util.spec_from_file_location('remote_drive_reference',q.source);a=importlib.util.module_from_spec(spec);spec.loader.exec_module(a)
    cold=perf_counter();p=np.load(q.data);raw=np.log1p(p['train_counts'].astype(float));center=raw.mean((0,1));scale=np.maximum(raw.std((0,1)),.05)
    x=(raw-center)/scale;del raw;test=(np.log1p(p['test_counts'].astype(float))-center)/scale;y=p['train_label'].astype(int);Y=np.eye(20)[y];truth=p['test_label'];sp=p['test_speaker']
    j=json.loads(q.bank.read_text());K=np.array(j['table']);F=np.array(j['features'][int(q.arm=='moments')]);mix=a.EYE.copy()
    loadtime=perf_counter()-cold;t=perf_counter();ft=a.encode(x,mix,K,F);mu=ft.mean(0);sd=np.maximum(ft.std(0),1e-5);X,A,W,R,current=a.head(ft,mu,sd,Y)
    fit=perf_counter()-t;prev=None;prevg=None;pairs=[];rows={};hist=[];pred={'truth':truth,'speaker':sp};weights={}
    for i in range(9):
        if i in (0,1,2,4,8):
            st=perf_counter();ftest=a.encode(test,mix,K,F);score,r,o=a.evaluation(ft,ftest,mu,sd,y,W,truth,sp)
            rows[i]={**score,'fit_seconds':fit,'final_representation_and_two_heads_held_seconds':perf_counter()-st,'objective':current}
            pred[str(i)+'_ridge']=r;pred[str(i)+'_oas']=o
            v=io.BytesIO();np.savez_compressed(v,mix=mix,w=W,mu=mu,sd=sd);weights[str(i)+'.npz']=v.getvalue()
        if i==8:break
        st=perf_counter();g=grad(x,Y,mix,K,F,mu,sd,W);gs=perf_counter()-st
        if prev is not None:
            s=(mix-prev).ravel();dy=g-prevg;sy=s@dy
            if sy>1e-12:pairs.append((s.copy(),dy.copy(),1/sy));pairs=pairs[-4:]
        d=direction(g,pairs);slope=d@g;d=d.reshape(mix.shape);prevg=g.copy();prev=mix.copy()
        for alpha in [2.**-i for i in range(8)]+[0.]:
            if alpha:
                cand=mix+alpha*d;ff=a.encode(x,cand,K,F);z,aa,ww,rr,ll=a.head(ff,mu,sd,Y)
                if ll>current+.0001*alpha*slope:continue
            else:cand,ff,z,aa,ww,rr,ll=mix,ft,X,A,W,R,current
            break
        mix,ft,X,A,W,R,current=cand,ff,z,aa,ww,rr,ll;fit+=perf_counter()-st
        hist.append({'alpha':alpha,'gradient_seconds':gs,'pairs':len(pairs)})
    prefix=q.out/('drive_'+q.arm+'_reverse');q.out.mkdir(exist_ok=True,parents=True)
    prefix.with_suffix('.json').write_text(json.dumps({'rows':rows,'history':hist,'source_seconds':loadtime,'torch':str(torch.__version__),'device':'cpu','affinity':sorted(os.sched_getaffinity(0)),'wall_all':perf_counter()-cold},indent=2)+'\n')
    np.savez_compressed(str(prefix)+'_pred.npz',**pred)
    with ZipFile(str(prefix)+'_weights.zip','w',ZIP_DEFLATED) as z:
        for k,v in weights.items():z.writestr(k,v)
    print(q.arm,rows[8],flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('source',type=Path);p.add_argument('data',type=Path);p.add_argument('bank',type=Path);p.add_argument('arm');p.add_argument('out',type=Path);run(p.parse_args())
