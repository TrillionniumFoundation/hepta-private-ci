"""Direct forward sensitivities of all SHD reset-cell drive weights and a conditional ridge head."""
import argparse
import hashlib
import io
import json
from pathlib import Path
from time import perf_counter
from zipfile import ZipFile, ZIP_DEFLATED

import numpy as np
from scipy.linalg import solve
import torch
from torch import nn
from torch.nn import functional as F
from supervised import ARMS, SEEDS, Model, scores

WINDOWS=6
BANDS=20
DIRECTIONS=21
STATES=6


def observations(x, mixer, table, obs, head_slope=None):
    """Input is B,T,C; output is B,F and optionally B,O,C,P for all true mixer coordinates."""
    b=len(x)
    design=np.concatenate([x,np.ones((b,x.shape[1],1))],axis=-1)
    zbase=np.tanh(design@mixer.T)
    loc=32*(zbase+1)
    index=np.minimum(loc.astype(np.intp),63)
    delta=np.diff(table,axis=0)
    state=np.zeros((b,BANDS,1,STATES))
    state[...,2]=1.
    windows=[]
    derivative=head_slope is not None
    if derivative:
        directions=np.zeros((b,BANDS,DIRECTIONS,STATES))
        output=np.zeros((b,BANDS,DIRECTIONS,20))
    for t in range(x.shape[1]):
        ix=index[:,t]; slope=delta[ix]
        K=table[ix]+(loc[:,t]-ix)[...,None,None]*slope
        if derivative:
            state_slope=state@slope
            drive_slope=32*(1-zbase[:,t]**2)[:,:,None]*design[:,t,None,:]
            directions=directions@K+drive_slope[...,None]*state_slope
        state=state@K
        if t%8==0:
            acc=state.copy()
            if derivative:dacc=directions.copy()
        else:
            acc+=state
            if derivative:dacc+=directions
        if t%8==7:
            windows.append((acc@obs).reshape(b,BANDS,3)/8)
            if derivative:
                output+=((dacc@obs)@head_slope[t//8])/8
    features=np.stack(windows,1).reshape(b,360)
    return features,output.transpose(0,3,1,2).reshape(b,20,420) if derivative else None


def features(x,mix,bank,obs):
    return np.concatenate([observations(x[i:i+32],mix,bank,obs)[0] for i in range(0,len(x),32)])


def fit_head(feat,y,mu,sd):
    a=(feat-mu)/sd
    mean=a.mean(0);o=y.mean(0)
    A=a-mean
    w=solve(A.T@A+np.eye(A.shape[1]),A.T@(y-o),assume_a='pos')
    bias=o-mean@w
    return w,bias


def normal_system(x,y,mix,table,obs,mu,sd,w,b):
    slope=(w/sd[:,None]).reshape(6,20,3,20)
    gram=np.zeros((420,420));rhs=np.zeros(420);ss=0.
    for i in range(0,len(x),32):
        xx=x[i:i+32];f,j=observations(xx,mix,table,obs,slope)
        error=y[i:i+32]-((f-mu)/sd@w+b)
        jj=np.ascontiguousarray(j.reshape(-1,420))
        gram+=jj.T@jj
        rhs+=jj.T@error.ravel()
        ss+=np.square(error).sum()
    norms=np.sqrt(np.maximum(np.diag(gram),1e-8))
    normalized=gram/norms[:,None]/norms[None,:]
    step=solve(normalized+.25*np.eye(420),rhs/norms,assume_a='pos')/norms
    step*=min(1.,.5/max(np.linalg.norm(step),1e-30))
    return step.reshape(20,21),float(ss),[float(np.linalg.eigvalsh(normalized)[0]),float(np.linalg.eigvalsh(normalized)[-1])]


def get_panel(root,bank_path,arm):
    d=np.load(root/'panels.npz')
    raw=np.log1p(d['train_counts'].astype(float))
    im=raw.mean((0,1));isd=np.maximum(raw.std((0,1)),.05)
    x=(raw-im)/isd
    test=(np.log1p(d['test_counts'].astype(float))-im)/isd
    y=np.eye(20)[d['train_label'].astype(int)]
    bank=json.loads(bank_path.read_text());table=np.array(bank['table'])
    obs=np.array(bank['features'][int(arm=='moments')])
    mix=np.c_[np.eye(20),np.zeros(20)]
    return x,test,y,d['test_label'],d['test_speaker'],bank,table,obs,mix


def grad_test(x,mix,table,obs,mu,sd,w,b):
    rng=np.random.default_rng(81306)
    sample=x[:3]
    # Deterministic non-knot probe also avoids two-sided ambiguity at the tabulation knots.
    mm=mix+rng.normal(scale=.002,size=mix.shape)
    slope=(w/sd[:,None]).reshape(6,20,3,20)
    feat,j=observations(sample,mm,table,obs,slope)
    out=[]
    for unused in range(3):
        v=rng.normal(size=mix.shape);v/=np.linalg.norm(v)
        pred=j@v.ravel()
        eps=1e-5
        a=(features(sample,mm+eps*v,table,obs)-features(sample,mm-eps*v,table,obs))/(2*eps)
        fd=(a/sd)@w
        out.append({'max_abs':float(np.max(abs(fd-pred))),'relative_l2':float(np.linalg.norm(fd-pred)/np.linalg.norm(fd))})
    return out


def save_state(weights,name,**arrays):
    s=io.BytesIO();np.savez_compressed(s,**arrays);weights[name+'.npz']=s.getvalue()


def direct(x,test,y,yt,sp,table,obs,mix,rows,pred,weights):
    s=perf_counter();ft=features(x,mix,table,obs);mu=ft.mean(0);sd=np.maximum(ft.std(0),1e-5)
    w,b=fit_head(ft,y,mu,sd);time_sum=perf_counter()-s
    probes=grad_test(x,mix,table,obs,mu,sd,w,b)
    history=[]
    for cycle in range(5):
        if cycle in (0,1,2,4):
            s=perf_counter();tp=((features(test,mix,table,obs)-mu)/sd@w+b).argmax(1)
            infer=perf_counter()-s
            residual=y-((ft-mu)/sd@w+b)
            key='direct_'+str(cycle)
            rows[key]={'scores':scores(tp,yt,sp),'fit_including_initial_seconds':time_sum,
                       'prediction_seconds':infer,'mse_plus_ridge':float((np.square(residual).sum()+np.square(w).sum())/len(y)),
                       'mixer_distance':float(np.linalg.norm(mix-np.c_[np.eye(20),np.zeros(20)]))}
            pred[key]=tp.astype('u1');save_state(weights,key,mix=mix,w=w,b=b,mu=mu,sd=sd)
        if cycle==4:break
        s=perf_counter();step,base,eigs=normal_system(x,y,mix,table,obs,mu,sd,w,b);tangent=perf_counter()-s
        s=perf_counter()
        for alpha in (1.,.5,.25,0.):
            newft=features(x,mix+alpha*step,table,obs) if alpha else ft
            loss=np.square(y-((newft-mu)/sd@w+b)).sum()
            if loss<=base+1e-8 or alpha==0.:break
        search=perf_counter()-s;s=perf_counter()
        mix=mix+alpha*step;ft=newft;w,b=fit_head(ft,y,mu,sd);head=perf_counter()-s
        time_sum+=tangent+search+head
        history.append({'tangent_seconds':tangent,'line_search_seconds':search,'head_seconds':head,'alpha':alpha,
                        'accepted_drive_displacement':float(alpha*np.linalg.norm(step)),'normalized_gram_extreme_eigenvalues':eigs})
        print('cycle',cycle+1,'time',time_sum,'alpha',alpha,flush=True)
    return probes,history


def baseline(x,test,y,yt,sp,bank,table,obs,mix,arm,rows,pred,weights):
    s=perf_counter();ft=features(x,mix,table,obs);mu=ft.mean(0);sd=np.maximum(ft.std(0),1e-5)
    w,b=fit_head(ft,y,mu,sd);setup=perf_counter()-s
    d={arm+'_mu':mu,arm+'_sd':sd,arm+'_w':w,arm+'_b':b}
    xt=torch.tensor(x,dtype=torch.float32);tt=torch.tensor(test,dtype=torch.float32);yy=torch.tensor(y,dtype=torch.float32)
    for seed in SEEDS:
        torch.manual_seed(seed);m=Model(arm,bank,d)
        # Force the same standardized feature coordinates and unscaled predictions as analytic ridge.
        with torch.no_grad():
            m.scale.copy_(torch.tensor(sd));m.classifier.weight.copy_(torch.tensor(w.T));m.classifier.bias.copy_(torch.tensor(b))
        opt=torch.optim.Adam(m.parameters(),lr=.0025)
        stream=np.random.default_rng(seed).integers(0,len(y),(192,32),dtype=np.int64)
        s=perf_counter()
        for ix in stream:
            opt.zero_grad(set_to_none=True);score=m(xt[ix])/5
            loss=(score-yy[ix]).square().sum(1).mean()+m.classifier.weight.square().sum()/len(y)
            loss.backward();nn.utils.clip_grad_norm_(m.parameters(),1);opt.step()
        sec=perf_counter()-s
        s=perf_counter()
        with torch.no_grad():p=torch.cat([m(t).argmax(1) for t in tt.split(32)]).numpy()
        infer=perf_counter()-s;key='adam_'+str(seed)
        with torch.no_grad():
            train_score=torch.cat([m(t)/5 for t in xt.split(32)])
            objective=float((train_score-yy).square().sum(1).mean()+m.classifier.weight.square().sum()/len(y))
        rows[key]={'scores':scores(p,yt,sp),'fit_including_initial_seconds':setup+sec,'prediction_seconds':infer,
                   'mse_plus_ridge':objective,'mixer_distance':float(torch.norm(m.mixer.weight.detach()-torch.eye(20))**2+
                           torch.norm(m.mixer.bias.detach())**2)**.5,'fit_seconds':sec,'init_seconds':setup}
        pbytes=io.BytesIO();torch.save(m.state_dict(),pbytes);weights[key+'.pt']=pbytes.getvalue();pred[key]=p.astype('u1')
        print(key,sec,flush=True)


def main():
    a=argparse.ArgumentParser();a.add_argument('root',type=Path);a.add_argument('bank',type=Path);a.add_argument('arm');a.add_argument('method');q=a.parse_args()
    torch.set_num_threads(1);s=perf_counter()
    x,test,y,yt,sp,bank,table,obs,mix=get_panel(q.root,q.bank,q.arm);read_time=perf_counter()-s
    rows={};pred={'labels':yt,'speaker':sp};weights={}
    if q.method=='direct':probes,history=direct(x,test,y,yt,sp,table,obs,mix,rows,pred,weights)
    else:
        probes=[];history=[];baseline(x,test,y,yt,sp,bank,table,obs,mix,q.arm,rows,pred,weights)
    pre='tangent_'+q.arm+'_'+q.method
    (q.root/(pre+'.json')).write_text(json.dumps({'rows':rows,'history':history,'derivative_tests':probes,'panel_seconds':read_time,
                'train':len(y),'unseen':int(np.isin(sp,[4,5]).sum()),'thread_count':1},indent=2,allow_nan=False)+'\n')
    np.savez_compressed(q.root/(pre+'_pred.npz'),**pred)
    with ZipFile(q.root/(pre+'_weights.zip'),'w',ZIP_DEFLATED) as z:
        for name,payload in weights.items():z.writestr(name,payload)

if __name__=='__main__':main()
