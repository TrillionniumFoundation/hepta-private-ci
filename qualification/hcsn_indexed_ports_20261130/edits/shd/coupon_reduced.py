"""Eliminate the 7,220 linear coefficients before forming the true structural coupon Gauss-Newton system."""
import argparse
import io
import json
from pathlib import Path
from time import perf_counter
from zipfile import ZipFile,ZIP_DEFLATED

import numpy as np
from scipy.linalg import cho_factor,cho_solve,solve
from coupon import ContractTable,price_engine,encode,MODES
from tangent import fit_head
from tangent_followup import score_methods,loss


def derivative_features(xs,table):
    K,J,F,G=table;kd=np.diff(K,axis=1);jd=np.diff(J,axis=1);bands=np.arange(20);collected=[]
    for off in range(0,len(xs),64):
        xx=xs[off:off+64];n=len(xx);loc=32*(np.tanh(xx)+1);ix=np.minimum(loc.astype(np.intp),63);frac=(loc-ix)[...,None,None]
        s=np.zeros((n,20,1,6));s[...,2]=1;ds=np.zeros_like(s);windows=[]
        for t in range(48):
            jj=ix[:,t];kk=K[bands,jj]+frac[:,t]*kd[bands,jj]
            jk=J[bands,jj]+frac[:,t]*jd[bands,jj]
            ds=ds@kk+s@jk;s=s@kk
            if t%8==0:a=s.copy();da=ds.copy()
            else:a+=s;da+=ds
            if t%8==7:windows.append(((da@F+a@G)/8).reshape(n,20,3))
        collected.append(np.stack(windows,1).reshape(n,360))
    return np.concatenate(collected)


def reduced(data,derivative,y,mu,sd,w,b):
    X=np.c_[(data-mu)/sd,np.ones(len(data))]
    D=derivative/sd;coef=np.vstack((w,b));resid=X@coef-y
    penalty=np.eye(X.shape[1]);penalty[-1,-1]=0
    factor=cho_factor(X.T@X+penalty)
    augmented=np.r_[resid,w].ravel()
    J=[];unreduced=[];slots=np.arange(360).reshape(6,20,3)
    for channel in range(20):
        sel=slots[:,channel,:].ravel();pert=D[:,sel]
        direct=pert@coef[sel];cross=X.T@direct;cross[sel]+=pert.T@resid
        dw=-cho_solve(factor,cross)
        jj=np.r_[direct+X@dw,dw[:-1]].ravel()
        J.append(jj);unreduced.append(np.linalg.norm(direct))
    J=np.array(J).T
    ratio=np.linalg.norm(J,axis=0)/np.maximum(unreduced,1e-15)
    H=J.T@J;rhs=-J.T@augmented;den=np.sqrt(np.maximum(np.diag(H),1e-8))
    normal=H/den[:,None]/den[None,:]
    delta=solve(normal+.25*np.eye(20),rhs/den,assume_a='pos')/den
    delta*=min(1.,.0125/max(np.max(abs(delta)),1e-20))
    return delta,J,{'ratio_profile_to_conditional_jacobian_by_band':ratio.tolist(),
                    'normal_eigenvalues':np.linalg.eigvalsh(normal).tolist(),'residual_norm':float(np.linalg.norm(augmented))}


def run(q):
    root=q.root;t=perf_counter();d=np.load(root/'panels.npz');v=np.log1p(d['train_counts'].astype(float))
    center=v.mean((0,1));scale=np.maximum(v.std((0,1)),.05);x=(v-center)/scale
    xt=(np.log1p(d['test_counts'].astype(float))-center)/scale
    y=np.eye(20)[d['train_label'].astype('i')];truth=d['test_label'];sp=d['test_speaker']
    source_secs=perf_counter()-t;ct=ContractTable(price_engine(q.pricer))
    delta=np.zeros(20);s=perf_counter();tab=ct.compile(delta,q.mode);f=encode(x,tab)[0]
    mu=f.mean(0);sd=np.maximum(f.std(0),1e-5);w,b=fit_head(f,y,mu,sd);total=perf_counter()-s
    rows={};hist=[];weights={};pred={'truth':truth,'speaker':sp}
    for it in range(5):
        if it in (0,1,2,4):
            ft=encode(xt,tab)[0];r,p,o=score_methods(f,ft,mu,sd,w,b,y,truth,sp)
            actual=ct.p.coupon+ct.B*np.expm1(delta)/ct.bC
            rows[it]={**r,'coupons':actual.tolist(),'wall_shift':delta.tolist(),'fit_seconds':total,
                      'train_objective':loss(f,mu,sd,w,b,y),'number_at_limits':int(np.sum(abs(delta)>=.025-1e-12))}
            pp=io.BytesIO();np.savez_compressed(pp,coupon=actual,delta=delta,mu=mu,sd=sd,w=w,b=b);weights[str(it)+'.npz']=pp.getvalue()
            pred[str(it)+'_ridge']=p.astype('u1');pred[str(it)+'_oas']=o.astype('u1')
        if it==4:break
        s=perf_counter();dd=derivative_features(x,tab);step,J,entry=reduced(f,dd,y,mu,sd,w,b);cost=perf_counter()-s
        if it==0:
            rng=np.random.default_rng(81306);vv=rng.normal(size=20);vv/=np.linalg.norm(vv);epsilon=2e-6
            aa=[]
            for sign in (1,-1):
                ff=encode(x,ct.compile(delta+sign*epsilon*vv,q.mode))[0];ww,bb=fit_head(ff,y,mu,sd)
                aa.append(np.r_[(ff-mu)/sd@ww+bb-y,ww].ravel())
            fd=(aa[0]-aa[1])/(2*epsilon);jv=J@vv
            entry['full_eliminated_direction_relative_error']=float(np.linalg.norm(fd-jv)/np.linalg.norm(fd))
            entry['full_eliminated_direction_max_error']=float(np.max(abs(fd-jv)))
            assert entry['full_eliminated_direction_relative_error']<3e-5
        s=perf_counter();base=loss(f,mu,sd,w,b,y)
        for alpha in (1.,.5,.25,0.):
            if alpha:
                cand=np.clip(delta+alpha*step,-.025,.025);tt=ct.compile(cand,q.mode);ff=encode(x,tt)[0];ww,bb=fit_head(ff,y,mu,sd)
                if loss(ff,mu,sd,ww,bb,y)>base+1e-10:continue
            else:cand=delta;tt=tab;ff=f;ww,bb=w,b
            break
        delta,tab,f,w,b=cand,tt,ff,ww,bb;total+=cost+perf_counter()-s
        entry['alpha']=alpha;entry['tangent_seconds']=cost;hist.append(entry)
    sweep={}
    for z in np.linspace(-.025,.025,9):
        tt=ct.compile(np.full(20,z),q.mode);ff=encode(x,tt)[0];ww,bb=fit_head(ff,y,mu,sd);ft=encode(xt,tt)[0]
        scr,ss,oo=score_methods(ff,ft,mu,sd,ww,bb,y,truth,sp);key=f'{z:.5f}'
        sweep[key]={**scr,'train_objective':loss(ff,mu,sd,ww,bb,y)}
        pred['sweep_'+key+'_ridge']=ss.astype('u1');pred['sweep_'+key+'_oas']=oo.astype('u1')
    chosen=min(sweep,key=lambda k:sweep[k]['train_objective'])
    pre='reduced_'+q.mode
    (root/(pre+'.json')).write_text(json.dumps({'rows':rows,'history':hist,'sweep':sweep,'sweep_train_choice':chosen,'source_seconds':source_secs},indent=2,allow_nan=False)+'\n')
    np.savez_compressed(root/(pre+'_pred.npz'),**pred)
    with ZipFile(root/(pre+'_weights.zip'),'w',ZIP_DEFLATED) as h:
        for k,v in weights.items():h.writestr(k,v)

if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('root',type=Path);a.add_argument('pricer',type=Path);a.add_argument('mode',choices=MODES);run(a.parse_args())
