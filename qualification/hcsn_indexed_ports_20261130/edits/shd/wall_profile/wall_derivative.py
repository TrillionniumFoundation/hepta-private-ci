"""Separate true receiver sensitivity, variable-projection numerics and grid-boundary crossings."""
import argparse
import importlib.util
import json
from pathlib import Path
from time import perf_counter
import numpy as np
from scipy.linalg import qr,solve_triangular


def main(q):
    spec=importlib.util.spec_from_file_location('wall_check_model',q.module);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    z,K,aux=m.read(q.data,q.bank,q.table);logs=np.log1p(z['train_counts'].astype(float));x=(logs-logs.mean((0,1)))/np.maximum(logs.std((0,1)),.05)
    y=z['train_label'].astype(int);Y=np.eye(20)[y];msg=m.low(x,K,aux,'native')[0];a=np.ones(20)
    f,df,_,_=m.receiver(msg,aux,a,'native',True);mu,sd,X,ch,W,R,L=m.stats(f,y);_,J=m.linearized(f,df,sd,X,ch,W,R)
    rng=np.random.default_rng(442);v=rng.normal(size=20);v/=np.linalg.norm(v);ef=df*np.tile(np.repeat(v,3),6)
    target=np.r_[Y,np.zeros((360,20))]
    def augmented(features):
        xa=np.c_[(features-mu)/sd,np.ones(len(features))]
        H=np.r_[xa,np.c_[np.eye(360),np.zeros(360)]]
        Q,T=qr(H,mode='economic');coef=solve_triangular(T,Q.T@target)
        return H,coef,H@coef-target
    H,qrw,qrr=augmented(f)
    HD=np.c_[ef/sd,np.zeros(len(f))]
    Daug=np.r_[HD,np.zeros((360,361))]
    dww=-np.linalg.solve(H.T@H,Daug.T@qrr+H.T@(Daug@qrw))
    J2=(Daug@qrw+H@dww).ravel();jv=J@v
    aa=m.wall_message(msg,a,aux['B'])[0];g0=np.floor((np.log(aa/aux['B'])+.025)/m.SP)
    out={'relative_independent_implicit_jacobian':float(np.linalg.norm(J2-jv)/np.linalg.norm(jv)),'design_condition':float(np.linalg.cond(H)),
         'cholesky_qr_raw_weight_difference':float(np.linalg.norm(W-qrw)/np.linalg.norm(qrw)),'sweep':{}}
    for eps in (1e-3,3e-4,1e-4,3e-5,1e-5,3e-6,1e-6,3e-7):
        fs=[];chol=[];qq=[];cross=[]
        for sg in (1,-1):
            alpha=a+sg*eps*v;w,_=m.wall_message(msg,alpha,aux['B']);grid=np.floor((np.log(w/aux['B'])+.025)/m.SP)
            cross.append(int((grid!=g0).sum()));ff=m.receive_boundaries(w,aux,'native')[0];fs.append(ff)
            _,_,_,_,cc,rr,_=m.stats(ff,y,mu,sd);chol.append(np.r_[rr,cc[:-1]].ravel())
            _,_,r0=augmented(ff);qq.append(r0.ravel())
        ffd=(fs[0]-fs[1])/(2*eps);cf=(chol[0]-chol[1])/(2*eps);qf=(qq[0]-qq[1])/(2*eps)
        out['sweep'][str(eps)]={'wall_grid_brackets_changed_plus_minus':cross,'raw_feature_jvp_relative':float(np.linalg.norm(ffd-ef)/np.linalg.norm(ef)),
             'profile_cholesky_relative':float(np.linalg.norm(cf-jv)/np.linalg.norm(jv)),'profile_QR_relative':float(np.linalg.norm(qf-J2)/np.linalg.norm(J2))}
    q.out.write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out),flush=True)

if __name__=='__main__':
    a=argparse.ArgumentParser();[a.add_argument(n,type=Path) for n in ('module','data','bank','table','out')];main(a.parse_args())
