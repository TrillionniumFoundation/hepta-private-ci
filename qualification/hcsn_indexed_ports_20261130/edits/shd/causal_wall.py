"""A causal two-layer encoder whose second neuron receives only a finite-bond endogenous wall."""
import argparse
import io
import json
from pathlib import Path
from time import perf_counter
from zipfile import ZipFile,ZIP_DEFLATED

import numpy as np
from scipy.linalg import cho_factor,cho_solve,solve

I=np.c_[np.eye(20),np.zeros(20)]
SLOTS=np.arange(360).reshape(6,20,3)
MID=16
SP=.05/32


def neighbours(x):
    return .5*x+.25*np.concatenate([x[:,:1],x[:,:-1]],axis=1)+.25*np.concatenate([x[:,1:],x[:,-1:]],axis=1)


def low(x,bank,aux,kind,mix=I,direction=None):
    obs=aux['geometry' if kind=='geometry' else 'native'][MID]
    v=np.r_[1-2*aux['nodes']/.8,1.] if kind=='geometry' else obs[:,1]-obs[:,0]+np.array([0,0,0,0,0,1])
    tbl=bank;sl=np.diff(tbl,axis=0)
    allm=[];allf=[];all_dm=[]
    for off in range(0,len(x),48):
        xx=x[off:off+48];n=len(xx);z=np.tanh(xx@mix[:,:20].T+mix[:,20]);place=32*(1+z);ix=np.minimum(place.astype(np.intp),63)
        state=np.zeros((n,20,1,6));state[...,2]=1.;ports=np.zeros((n,6,20,3));ms=[];dms=[]
        if direction is not None:
            q=32*(1-z*z)*(xx@direction[:,:20].T+direction[:,20]);ds=np.zeros_like(state)
        for t in range(48):
            ms.append(neighbours((state@v).squeeze(-1)));j=ix[:,t];D=sl[j];K=tbl[j]+(place[:,t]-j)[...,None,None]*D
            if direction is not None:
                dms.append(neighbours((ds@v).squeeze(-1)));ds=ds@K+q[:,t,...,None,None]*(state@D)
            state=state@K;ports[:,t//8]+=(state@obs).squeeze(-2)/8.
        allm.append(np.stack(ms,axis=1));allf.append(ports.reshape(n,360))
        if direction is not None:all_dm.append(np.stack(dms,axis=1))
    return np.concatenate(allm),np.concatenate(allf),np.concatenate(all_dm) if all_dm else None


def bracket(x):
    z=(x+.025)/SP;i=np.clip(z.astype(np.intp),0,31);return i,(z-i)[...,None,None]


def table_at(aux,old,new,mode,need):
    i,u=bracket(old);j,v=bracket(new)
    if mode in ('native','geometry'):
        z=aux['K'];p00=z[i,j];p01=z[i,j+1];p10=z[i+1,j];p11=z[i+1,j+1]
        prev=p00+v*(p01-p00);nxt=p10+v*(p11-p10);K=prev+u*(nxt-prev)
        dprev=(nxt-prev)/SP if need else None
        dnext=((1-u)*(p01-p00)+u*(p11-p10))/SP if need else None
    else:
        z=aux['instant'] if mode=='instant' else aux['drift'];a=z[j];b=z[j+1]-a;K=a+v*b
        dprev=None;dnext=b/SP if need else None
    quotes=aux['geometry' if mode=='geometry' else 'native']
    if mode=='drift':F=quotes[MID];dF=None
    else:
        base=quotes[j];diff=quotes[j+1]-base;F=base+v*diff;dF=diff/SP if need else None
    return K,F,dprev,dnext,dF


def wall_message(msg,alpha,B0,deriv=False,dmsg=None):
    z=np.tanh(msg*alpha)
    wall=B0*np.exp(.025*z)
    derivative=wall*.025*(1-z*z)*(msg if dmsg is None else alpha*dmsg) if deriv else None
    return wall,derivative


def receive_boundaries(wall,aux,mode,dwall=None):
    deriv=dwall is not None
    allf=[];alld=[];final=[];pulse=[]
    for off in range(0,len(wall),48):
        packet=wall[off:off+48];n=len(packet);new=np.log(packet/aux['B'])
        if deriv:newdir=dwall[off:off+n]/packet
        s=np.zeros((n,20,1,6));s[...,2]=1.
        old=np.zeros((n,20));oldd=np.zeros_like(old);ds=np.zeros_like(s)
        ports=np.zeros((n,6,20,3));dp=np.zeros_like(ports)
        for t in range(48):
            bound=new[:,t];K,F,do,dn,df=table_at(aux,old,bound,mode,deriv)
            if deriv:
                direction=newdir[:,t];dK=direction[...,None,None]*dn
                if do is not None:dK=dK+oldd[...,None,None]*do
                ds=ds@K+s@dK
            s=s@K;ports[:,t//8]+=(s@F).squeeze(-2)/8
            if deriv:
                dport=ds@F
                if df is not None:dport+=direction[...,None,None]*(s@df)
                dp[:,t//8]+=dport.squeeze(-2)/8
                oldd=direction
            old=bound
        allf.append(ports.reshape(n,360));final.append(s[:,:,0,5]);pulse.append(ports[:,:,:,2].mean((1,2)))
        if deriv:alld.append(dp.reshape(n,360))
    return np.concatenate(allf),np.concatenate(alld) if deriv else None,np.concatenate(final),np.concatenate(pulse)


def receiver(msg,aux,alpha,mode,deriv=False,dmsg=None):
    wire,tangent=wall_message(msg,alpha,aux['B'],deriv,dmsg)
    return receive_boundaries(wire,aux,mode,tangent)


def stats(f,y,mu=None,sd=None):
    if mu is None:mu=f.mean(0);sd=np.maximum(f.std(0),1e-5)
    X=np.c_[(f-mu)/sd,np.ones(len(f))];A=X.T@X;A.flat[::len(A)+1]+=np.r_[np.ones(360),0.]
    ch=cho_factor(A);target=np.eye(20)[y];W=cho_solve(ch,X.T@target);R=X@W-target
    obj=(np.square(R).sum()+np.square(W[:-1]).sum())/len(y)
    return mu,sd,X,ch,W,R,float(obj)


def predict(ft,y,held,mu,sd,W):
    x=(ft-mu)/sd;h=(held-mu)/sd
    centers=np.array([x[y==c].mean(0) for c in range(20)])
    dx=x-centers[y];C=dx.T@dx/len(y);m=C.trace()/len(C);a=np.mean(C**2);den=(len(y)+1)*(a-m*m/len(C))
    shrink=1. if den==0 else min(1.,(a+m*m)/den)
    C*=1-shrink;C.flat[::len(C)+1]+=shrink*m;ww=solve(C,centers.T,assume_a='pos')
    return (h@W[:-1]+W[-1]).argmax(1),(h@ww-.5*(centers.T*ww).sum(0)).argmax(1)


def score(pred,y,s,official):
    masks={'all':np.ones(len(y),bool)}
    if official:masks.update(speaker4=s==4,speaker5=s==5,unseen=np.isin(s,[4,5]),familiar=~np.isin(s,[4,5]))
    return {k:float(np.mean(pred[ix]==y[ix])) for k,ix in masks.items()}


def linearized(f,d,sd,X,ch,W,R):
    dz=d/sd;out=[]
    for i in range(20):
        cols=SLOTS[:,i,:].ravel();h=dz[:,cols];local=h@W[cols];b=X.T@local;b[cols]+=h.T@R
        dw=-cho_solve(ch,b);out.append(np.r_[local+X@dw,dw[:-1]].ravel())
    J=np.array(out).T;H=J.T@J;g=J.T@np.r_[R,W[:-1]].ravel();nm=np.sqrt(np.maximum(np.diag(H),1e-8))
    step=solve(H/nm[:,None]/nm[None,:]+.25*np.eye(20),-g/nm,assume_a='pos')/nm
    step*=min(1.,.75/max(1e-20,max(abs(step))))
    return step,J


def read(root,bank,table):
    z=np.load(root);a=dict(np.load(table));a['instant']=a['K'][np.arange(33),np.arange(33)]
    return z,np.asarray(json.loads(bank.read_text())['table']),a


def message_features(m):
    return np.stack((m,m*m,m*m*m),axis=-1).reshape(len(m),6,8,20,3).mean(2).reshape(len(m),360)


def fit_run(q):
    import hashlib
    z,K,aux=read(q.data,q.bank,q.table);tr=z['train_counts'];ty=z['train_label'].astype(int);ts=aux['train_speaker']
    if q.speaker is None:
        source=tr;st=ty;test=z['test_counts'];truth=z['test_label'].astype(int);ss=z['test_speaker']
    else:
        mask=ts!=q.speaker;source=tr[mask];st=ty[mask];test=tr[~mask];truth=ty[~mask];ss=ts[~mask]
    raw=np.log1p(source.astype(float));im=raw.mean((0,1));isd=np.maximum(raw.std((0,1)),.05);X=(raw-im)/isd
    Xt=(np.log1p(test.astype(float))-im)/isd;official=q.speaker is None
    t=perf_counter();lm,lf,_=low(X,K,aux,q.mode);hm,hf,_=low(Xt,K,aux,q.mode);lower_time=perf_counter()-t
    results={};arrays={'truth':truth,'speaker':ss};weights={};history=[]
    def log_head(key,f,g):
        mu,sd,_,_,W,_,loss=stats(f,st);r,o=predict(f,st,g,mu,sd,W)
        results[key]={'ridge':score(r,truth,ss,official),'oas':score(o,truth,ss,official),'objective':loss}
        arrays[key+'_ridge']=r.astype('u1');arrays[key+'_oas']=o.astype('u1')
    log_head('lower_ports',lf,hf);log_head('message',message_features(lm),message_features(hm))
    # Compare the transmitted wall itself under the same scalar polynomial readout, plus the preregistered pre-transform signal.
    wb,_=wall_message(lm,np.ones(20),aux['B']);wt,_=wall_message(hm,np.ones(20),aux['B'])
    log_head('log_wall',message_features(np.log(wb/aux['B'])/.025),message_features(np.log(wt/aux['B'])/.025))
    dd=None
    if official:
        rng=np.random.default_rng(81306);pert=I+rng.normal(scale=.003,size=I.shape);direction=rng.normal(size=I.shape);direction/=np.linalg.norm(direction)
        gm,_,dm=low(X[:3],K,aux,q.mode,pert,direction);alpha=np.full(20,.91)
        _,jac,_,_=receiver(gm,aux,alpha,q.mode,True,dm)
        eps=1e-6;plus=low(X[:3],K,aux,q.mode,pert+eps*direction)[0];minus=low(X[:3],K,aux,q.mode,pert-eps*direction)[0]
        fd=(receiver(plus,aux,alpha,q.mode)[0]-receiver(minus,aux,alpha,q.mode)[0])/(2*eps)
        dd={'low_gain_to_upper_all_ports_rel':float(np.linalg.norm(jac-fd)/np.linalg.norm(fd)),'low_gain_to_upper_all_ports_max_abs':float(np.max(abs(jac-fd))),
            'derivative_norm':float(np.linalg.norm(jac))}
        assert dd['low_gain_to_upper_all_ports_rel']<2e-5
    t=perf_counter();alpha=np.ones(20);ft=receiver(lm,aux,alpha,q.mode)[0]
    mu,sd,Xs,ch,W,R,objective=stats(ft,st);elapsed=perf_counter()-t
    stop=4 if official else 0
    packets={}
    for it in range(stop+1):
        if it in (0,1,2,4):
            wire,_=wall_message(hm,alpha,aux['B']);held,_,last,hits=receive_boundaries(wire,aux,q.mode)
            c=aux['C']+(wire-aux['B'])/aux['bC']
            r,o=predict(ft,st,held,mu,sd,W);key='upper_'+str(it)
            results[key]={'ridge':score(r,truth,ss,official),'oas':score(o,truth,ss,official),'objective':objective,
                   'alpha':alpha.tolist(),'train_upper_and_head_seconds':elapsed,'per_packet_coupon_min_max':[float(c.min()),float(c.max())],
                   'wall_min_mean_max':[float(wire.min()),float(wire.mean()),float(wire.max())],
                   'mean_abs_step_log_wall':float(np.mean(abs(np.diff(np.log(wire),axis=1)))),'mean_refractory_mass':float(hits.mean()),
                   'between_recordings_firing_mass_std':float(hits.std()),'last_phase_refractory':float(last.mean()),
                   'wire_sha256':hashlib.sha256(wire.tobytes()).hexdigest(),'contract_affine_roundtrip_error':float(abs(wire-(aux['B']+aux['bC']*(c-aux['C']))).max())}
            arrays[key+'_ridge']=r.astype('u1');arrays[key+'_oas']=o.astype('u1')
            buf=io.BytesIO();np.savez_compressed(buf,alpha=alpha,mu=mu,sd=sd,W=W,im=im,isd=isd);weights[key+'.npz']=buf.getvalue()
            if official and it in (0,4):
                ix=np.array([np.flatnonzero(ss==v)[0] for v in (4,5)])
                rec=receive_boundaries(wire[ix].copy(),aux,q.mode)[0];assert np.max(abs(rec-held[ix]))<3e-12
                packets[key]=wire[ix].copy();packets[key+'_source_ids']=aux['test_ids'][ix];packets[key+'_receiver_ports']=rec
        if it==stop:break
        t=perf_counter();ff,deriv,_,_=receiver(lm,aux,alpha,q.mode,True);assert np.max(abs(ff-ft))<5e-14
        step,J=linearized(ft,deriv,sd,Xs,ch,W,R);compute=perf_counter()-t
        if it==0:
            v=np.random.default_rng(442).normal(size=20);v/=np.linalg.norm(v);eps=1e-5
            vals=[]
            for sg in (1,-1):
                f=receiver(lm,aux,alpha+sg*eps*v,q.mode)[0];_,_,_,_,ww,rr,_=stats(f,st,mu,sd)
                vals.append(np.r_[rr,ww[:-1]].ravel())
            jv=J@v;fd=(vals[0]-vals[1])/(2*eps)
            dd['all_labels_profile_alpha_direction_rel']=float(np.linalg.norm(jv-fd)/np.linalg.norm(fd))
            dd['all_labels_profile_alpha_direction_max']=float(np.max(abs(jv-fd)))
            # Report the sweep-vs-tangent diagnostic for the interpolated table; edge crossings can affect a handful of windows.
        t=perf_counter();old=objective
        for frac in (1.,.5,.25,.125,0.):
            if frac:
                aa=np.clip(alpha+frac*step,0.,3.);f=receiver(lm,aux,aa,q.mode)[0];_,_,zz,cc,ww,rr,v=stats(f,st,mu,sd)
                if v>old+1e-10:continue
            else:aa,f,zz,cc,ww,rr,v=alpha,ft,Xs,ch,W,R,old
            break
        alpha,ft,Xs,ch,W,R,objective=aa,f,zz,cc,ww,rr,v;elapsed+=compute+perf_counter()-t
        history.append({'iteration':it+1,'fraction':frac,'objective':objective,'cap_count':int(np.sum((alpha<=0)|(alpha>=3)))})
    q.out.mkdir(parents=True,exist_ok=True);base=q.out/f'wall_{q.mode}_{q.speaker if q.speaker is not None else "official"}'
    base.with_suffix('.json').write_text(json.dumps({'mode':q.mode,'official':official,'held_speaker':q.speaker,'number_train':len(st),'number_evaluated':len(truth),
         'results':results,'gradient_checks':dd,'history':history,'lower_encode_seconds_including_held':lower_time},indent=2,allow_nan=False)+'\n')
    np.savez_compressed(str(base)+'_pred.npz',**arrays)
    if packets:np.savez_compressed(str(base)+'_wire.npz',**packets)
    with ZipFile(str(base)+'_weights.zip','w',ZIP_DEFLATED) as z:
        for name,pay in weights.items():z.writestr(name,pay)
    print(q.mode,q.speaker,{k:v['ridge'] for k,v in results.items() if k in ('lower_ports','message','upper_0','upper_4')},flush=True)


if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('data',type=Path);a.add_argument('bank',type=Path);a.add_argument('table',type=Path)
    a.add_argument('mode',choices=('native','instant','drift','geometry'));a.add_argument('out',type=Path);a.add_argument('--speaker',type=int)
    fit_run(a.parse_args())
