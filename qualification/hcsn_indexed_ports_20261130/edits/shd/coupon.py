"""Reprice a true coupon, keep nominal assets fixed, and differentiate its moving absorbing/reset kernel."""
import argparse
from dataclasses import replace
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import sys
from time import perf_counter
from zipfile import ZipFile,ZIP_DEFLATED
import numpy as np
from scipy.linalg import solve
from scipy.special import ndtr
from tangent import fit_head
from tangent_followup import score_methods,loss

NODES=np.array([.04,.12,.25,.45,.80])
CGRID=np.linspace(-2,2,65)
MID=(NODES[:-1]+NODES[1:])/2
SIGMA,NU,RHO,DT=.23,.2,.25,.25
COMMON=RHO*SIGMA-NU
A=np.hypot(COMMON,SIGMA*np.sqrt(1-RHO**2))
DRIFT=.08-.02-.015+(NU**2-SIGMA**2)/2
S=SIGMA*np.sqrt((1-RHO**2)*DT)
MODES=('native','geometry','price_only','wall_only')


def price_engine(p):
    spec=importlib.util.spec_from_file_location('coupon_semantic_price',p);mod=importlib.util.module_from_spec(spec)
    sys.modules[spec.name]=mod;spec.loader.exec_module(mod)
    return mod


def nx(x):return np.exp(-.5*x*x)/np.sqrt(2*np.pi)


def equity_x(q,x):
    left=q.cash_integral(-q.gamma,0.,x)
    right=q.cash_integral(q.eta,x,np.inf)
    return (-q.gamma*np.exp(-q.gamma*x)*left+q.eta*np.exp(q.eta*x)*right)/q.speed


def shx(q,x,disc):
    return sum(-np.exp(-b*x)*(b*ndtr((a-x)/q.width)+nx((a-x)/q.width)/q.width) for b,a in q.terms(disc))


def loss_x(q,x):
    return q.A*shx(q,x,0.)-(q.p.recovery*q.boundary/q.p.maturity-q.c/q.q)*shx(q,x,q.q)


class ContractTable:
    def __init__(self,engine):
        self.engine=engine;self.p=engine.Contract(r=.065,payout=.02,sigma=A)
        self.base=engine.Prices(self.p);self.B=self.base.boundary
        self.bC=engine.Prices(replace(self.p,coupon=self.p.coupon+1)).boundary-self.B
        self.scales=np.array([max(self.base.equity(x) for x in NODES),max(self.base.credit_loss(x) for x in NODES)])
    
    def kernel(self,d):
        # Node and internal bin edges are fixed nominal assets, expressed relative to the moved wall.
        x=NODES[:,None,None]-d
        m=x+DRIFT*DT+COMMON*np.sqrt(DT)*CGRID[None,:,None]
        k=2*x/(A*A*DT);kp=-2/(A*A*DT)
        l=np.r_[0.,MID-d][None,None,:];r=np.r_[MID-d,np.inf][None,None,:]
        lp=np.r_[0.,np.repeat(-1.,4)][None,None,:];rp=np.r_[np.repeat(-1.,4),0.][None,None,:]
        def interval(mean,mp):
            low=(l-mean)/S;hi=(r-mean)/S
            prob=np.where(low>=0,ndtr(-low)-ndtr(-hi),ndtr(hi)-ndtr(low))
            der=(nx(hi)*(rp-mp)-nx(low)*(lp-mp))/S
            return prob,der
        one,jone=interval(m,-1.)
        image=np.exp(-k*m+.5*(k*S)**2)
        ji=image*(-kp*m+k+k*kp*S*S)
        two,jtwo=interval(m-k*S*S,-1.-kp*S*S)
        alive=one-image*two;ja=jone-ji*two-image*jtwo
        K=np.zeros((65,6,6));J=np.zeros_like(K)
        K[:,:5,:5]=alive.transpose(1,0,2);J[:,:5,:5]=ja.transpose(1,0,2)
        K[:,:5,5]=1-K[:,:5,:5].sum(-1);J[:,:5,5]=-J[:,:5,:5].sum(-1)
        K[:,5,2]=1.
        assert K.min()>-2e-12 and np.max(abs(K.sum(-1)-1))<2e-12 and np.max(abs(J.sum(-1)))<3e-14
        return K,J
    
    def quotes(self,d,kind):
        F=np.zeros((6,3));J=np.zeros_like(F);F[5,2]=1.
        if kind=='geometry':
            u=(NODES-d)/NODES[-1]
            F[:5,:2]=np.c_[u,u*u];J[:5,:2]=np.c_[-np.ones(5)/NODES[-1],-2*u/NODES[-1]]
            return F,J
        wall=self.B*np.exp(d);c=self.p.coupon+(wall-self.B)/self.bC
        q=self.engine.Prices(replace(self.p,coupon=c));q1=self.engine.Prices(replace(self.p,coupon=c+1))
        assert abs(q.boundary-wall)<1e-10 and c>0
        for i,x in enumerate(NODES-d):
            value=np.array([q.equity(x),q.credit_loss(x)])
            vc=np.array([q1.equity(x),q1.credit_loss(x)])-value
            vx=np.array([equity_x(q,x),loss_x(q,x)])
            F[i,:2]=value/self.scales
            J[i,:2]=(vc*wall/self.bC-vx)/self.scales
        return F,J
    
    def compile(self,delta,kind):
        tk={};tf={};K=[];J=[];F=[];G=[]
        for d in delta:
            kd=0. if kind=='price_only' else d
            fd=0. if kind=='wall_only' else d
            if kd not in tk:tk[kd]=self.kernel(kd)
            if fd not in tf:tf[fd]=self.quotes(fd,kind)
            u,du=tk[kd];v,dv=tf[fd]
            K.append(u);J.append(np.zeros_like(du) if kind=='price_only' else du)
            F.append(v);G.append(np.zeros_like(dv) if kind=='wall_only' else dv)
        return tuple(map(np.stack,(K,J,F,G)))


def encode(xs,table,head=None):
    K,J,F,G=table;kd=np.diff(K,axis=1);jd=np.diff(J,axis=1);bs=np.arange(20)
    feats=[];js=[];mass=[]
    for off in range(0,len(xs),64):
        x=xs[off:off+64];n=len(x);loc=32*(np.tanh(x)+1)
        ix=np.minimum(loc.astype(np.intp),63);frac=(loc-ix)[...,None,None]
        s=np.zeros((n,20,1,6));s[...,2]=1
        deriv=head is not None
        if deriv:
            sens=np.zeros_like(s);total=np.zeros((n,20,1,20))
        windows=[]
        for t in range(48):
            jj=ix[:,t];ker=K[bs,jj]+frac[:,t]*kd[bs,jj]
            if deriv:
                dker=J[bs,jj]+frac[:,t]*jd[bs,jj]
                sens=sens@ker+s@dker
            s=s@ker
            if t%8==0:
                acc=s.copy()
                if deriv:da=sens.copy()
            else:
                acc+=s
                if deriv:da+=sens
            if t%8==7:
                windows.append((acc@F).reshape(n,20,3)/8)
                if deriv:total+=((da@F+acc@G)@head[t//8])/8
        feats.append(np.stack(windows,1).reshape(n,360));mass.append(s[:,:,0,5])
        if deriv:js.append(total[:,:,0,:].transpose(0,2,1))
    return np.concatenate(feats),np.concatenate(js) if head is not None else None,np.concatenate(mass)


def run(q):
    root=q.root;start=perf_counter();panel=np.load(root/'panels.npz')
    XX=np.log1p(panel['train_counts'].astype(float));imu=XX.mean((0,1));isd=np.maximum(XX.std((0,1)),.05)
    X=(XX-imu)/isd;T=(np.log1p(panel['test_counts'].astype(float))-imu)/isd;Y=np.eye(20)[panel['train_label'].astype(int)]
    yy=panel['test_label'];sp=panel['test_speaker'];setup=perf_counter()-start
    ct=ContractTable(price_engine(q.pricer));d=np.zeros(20);initial_table=ct.compile(d,q.mode);table=initial_table
    original_bank=np.array(json.loads(q.bank.read_text())['table'])
    kernel_error=float(np.max(abs(original_bank-table[0][0])));assert kernel_error<2e-12
    st=perf_counter();ft=encode(X,table)[0];mu=ft.mean(0);sd=np.maximum(ft.std(0),1e-5);w,b=fit_head(ft,Y,mu,sd);elapsed=perf_counter()-st
    startw=w.copy()
    # Model checks on three actual inputs, at a nontrivial deterministic parameter vector.
    rng=np.random.default_rng(81306);probe=rng.uniform(-.01,.01,20);v=rng.normal(size=20);v/=np.linalg.norm(v)
    probe_table=ct.compile(probe,q.mode);eps=2e-6
    plus=ct.compile(probe+eps*v,q.mode);minus=ct.compile(probe-eps*v,q.mode)
    dk=(plus[0]-minus[0])/(2*eps);df=(plus[2]-minus[2])/(2*eps)
    errk=float(np.max(abs(dk-(v[:,None,None,None]*probe_table[1]))));errf=float(np.max(abs(df-v[:,None,None]*probe_table[3])))
    J=encode(X[:3],probe_table,(w/sd[:,None]).reshape(6,20,3,20))[1]
    fd=(encode(X[:3],plus)[0]-encode(X[:3],minus)[0])/(2*eps)/sd@w
    errj=float(np.max(abs(fd-J@v)));relj=float(np.linalg.norm(fd-J@v)/max(1e-15,np.linalg.norm(fd)))
    assert errk<1e-7 and errf<1e-7 and relj<1e-6,(errk,errf,errj,relj)
    rows={};pred={'truth':yy,'speaker':sp};weights={};hist=[]
    for i in range(5):
        if i in (0,1,2,4):
            test,_,mass=encode(T,table);record,r,o=score_methods(ft,test,mu,sd,w,b,Y,yy,sp)
            C=ct.p.coupon+ct.B*np.expm1(d)/ct.bC
            active=np.isin(sp,[4,5])
            rows[i]={**record,'fit_seconds':elapsed,'objective':loss(ft,mu,sd,w,b,Y),'coupons':C.tolist(),'wall_shift':d.tolist(),
                     'mean_last_step_refractory_unseen':float(mass[active].mean()),'number_at_limit':int(np.sum(abs(d)>=.025-1e-12))}
            pred[str(i)+'_ridge']=r.astype('u1');pred[str(i)+'_oas']=o.astype('u1')
            f=io.BytesIO();np.savez_compressed(f,coupon=C,delta=d,w=w,b=b,mu=mu,sd=sd,K=table[0],F=table[2]);weights[str(i)+'.npz']=f.getvalue()
        if i==4:break
        st=perf_counter()
        f,j,_=encode(X,table,(w/sd[:,None]).reshape(6,20,3,20));assert np.array_equal(f,ft)
        residual=Y-((ft-mu)/sd@w+b);j=j.reshape(-1,20);H=j.T@j;g=j.T@residual.ravel()
        scale=np.sqrt(np.maximum(np.diag(H),1e-8))
        step=solve(H/scale[:,None]/scale[None,:]+.25*np.eye(20),g/scale,assume_a='pos')/scale
        step*=min(1.,.0125/max(abs(step).max(),1e-20))
        base=loss(ft,mu,sd,w,b,Y)
        for alpha in (1.,.5,.25,0.):
            if alpha:
                cand=np.clip(d+alpha*step,-.025,.025);tab=ct.compile(cand,q.mode)
                ff=encode(X,tab)[0];ww,bb=fit_head(ff,Y,mu,sd)
                if loss(ff,mu,sd,ww,bb,Y)>base+1e-10:continue
            else:cand=d;tab=table;ff=ft;ww,bb=w,b
            break
        d,table,ft,w,b=cand,tab,ff,ww,bb;elapsed+=perf_counter()-st
        hist.append({'iteration':i+1,'alpha':alpha,'min_coupon':float((ct.p.coupon+ct.B*np.expm1(d)/ct.bC).min()),
                     'eigenvalues':np.linalg.eigvalsh(H/scale[:,None]/scale[None,:]).tolist()})
    out={'rows':rows,'history':hist,'parameter_domain':[-.025,.025],'B0':ct.B,'boundary_coupon_slope':ct.bC,'coupon0':ct.p.coupon,
         'fixed_principal':ct.p.principal,'kernel_at_zero_error':kernel_error,'kernel_derivative_error':errk,'price_derivative_error':errf,
         'output_directional_error':errj,'output_directional_relative_error':relj,'panel_and_preprocessing_seconds':setup,
         'mode':q.mode,'pricer_source_sha256':hashlib.sha256(q.pricer.read_bytes()).hexdigest()}
    pre='coupon_'+q.mode
    (root/(pre+'.json')).write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
    np.savez_compressed(root/(pre+'_pred.npz'),**pred)
    with ZipFile(root/(pre+'_weights.zip'),'w',ZIP_DEFLATED) as z:
        for k,v in weights.items():z.writestr(k,v)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('bank',type=Path);p.add_argument('pricer',type=Path);p.add_argument('mode',choices=MODES)
    run(p.parse_args())
