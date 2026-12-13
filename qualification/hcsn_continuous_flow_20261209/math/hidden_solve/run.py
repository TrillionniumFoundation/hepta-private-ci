"""Supervised spectral directions compiled into two genuine stationary HX layers."""
from pathlib import Path
import json, math, sys, time
import numpy as np
import scipy
from scipy.special import expit, logit
from label_boundary.study import Field, data, digest

here=Path(__file__).resolve().parent
base=here.parent
GAIN=np.array([.25,.25])
CENTER=.75
LAM=.001
SCALE=1.5
SEED=20261210

def normal(H,Y):
    n,p=H.shape
    A=(H.T@H)/n + LAM*np.eye(p)
    B=(H.T@Y)/n
    W=np.linalg.solve(A,B)
    return W,float(np.max(abs(A@W-B)))

def lift(X):
    i,j=np.triu_indices(X.shape[1])
    return X[:,i]*X[:,j]*np.where(i==j,1.,np.sqrt(2.))

def spectral(W,d):
    i,j=np.triu_indices(d)
    vals=[]; vecs=[]; matrices=[]
    for beta in W.T:
        M=np.zeros((d,d))
        M[i,j]=M[j,i]=beta/np.where(i==j,1.,np.sqrt(2.))
        eig,R=np.linalg.eigh(M)
        k=np.argsort(-abs(eig),kind="stable")
        eig,R=eig[k],R[:,k]
        # Orient each eigenvector canonically for the moderate-width comparator.
        R*=np.sign(R[np.argmax(abs(R),axis=0),np.arange(d)])
        vals.append(eig)
        vecs.append(R)
        matrices.append(M)
    return np.stack(vals),np.stack(vecs),np.stack(matrices)

def directions(vecs,r):
    return np.concatenate([V[:,:r] for V in vecs],axis=1)

class Cell(Field):
    def __init__(self):
        super().__init__(np.full((1,16),50,np.uint8))
        self.cut=self.threshold(CENTER)
        self.den=np.exp(-.004)*np.expm1(-.012)
        self.mid=math.exp(self.cut)/self.den

    def threshold(self,v):
        return self.f.cell.solve_stationary(self.L+v*self.d).threshold

    def physical_logit(self,v,u):
        _,E,N,_=self.values(self.threshold(v),slice(None))
        return float(logit(v)-u[0]*E.item()-u[1]*N.item())

    def curvature(self,u):
        # A(c)=logit(v(c))-u.B(c), H(A(c))=(exp(c)-exp(c0))/den.
        c=self.cut; g=1.5; p=CENTER*(1-CENTER)
        e=math.exp(g*c)
        rho=1-self.T*e
        Q=2.5*self.b*math.exp(c)+7*self.D*math.exp(2*c)
        dQ=Q+7*self.D*math.exp(2*c)
        vp=-rho*Q/(g*self.d)
        vpp=(g*(1-rho)*Q-rho*dQ)/(g*self.d)
        h=float(self.h.item())
        Ep=self.s*h*e*Q/g
        Epp=self.s*h*e*(g*Q+dQ)/g
        Np=-self.t*h*e*g/rho**2
        Npp=-self.t*h*e*g*g*(2-rho)/rho**3
        Ap=vp/p-u[0]*Ep-u[1]*Np
        App=vpp/p-(1-2*CENTER)*(vp/p)**2-u[0]*Epp-u[1]*Npp
        return self.mid*(Ap-App)/Ap**3

    def hidden(self,P,style):
        if style=='sigmoid':
            return expit(logit(CENTER)+P)-CENTER,0.
        gains={'both':GAIN,'fixed':np.array([0.,0.]),'value':np.array([.25,0.]),'risk':np.array([0.,.25])}[style]
        center=self.physical_logit(CENTER,gains)
        H=np.empty_like(P)
        err=0.
        for i in range(0,len(P),256):
            _,c,_,r=self.exact(P[i:i+256]+center,gains)
            H[i:i+256]=self.mid*np.expm1(c-self.cut)
            err=max(err,r)
        return H,err

def make_targets(y,t):
    return t[(y[:,None]==np.arange(10)).astype(int)]

def hidden_design(X,cell,P,style):
    H,r=cell.hidden(np.c_[X@P,-(X@P)],style)
    return H,r

def score(y,v):
    pred=v.argmax(1)
    cm=np.bincount(10*y.astype(int)+pred,minlength=100).reshape(10,10)
    return dict(n=len(y),correct=int((pred==y).sum()),macro_f1=float(np.mean(2*cm.diagonal()/(cm.sum(0)+cm.sum(1)))))

def start(root,out):
    out.mkdir(exist_ok=True,parents=True)
    assert not (out/'WEIGHTS.npz').exists() and not (out/'RESULT.json').exists()
    pin=here/'SOURCE_MANIFEST.json'
    for path,h in json.loads(pin.read_text())['files'].items():
        if digest(base/path)!=h:raise ValueError(path)
    x,y,split=data(root)
    fit=split==0
    mean=(x[fit]/100.).mean(0)
    sd=(x[fit]/100.).std(0)
    X=np.c_[(x/100.-mean)/sd,np.ones(len(x))]
    Xf=X[fit]
    d=X.shape[1]
    cell=Cell()
    target=np.array([cell.physical_logit(expit(sign),GAIN) for sign in (-1.,1.)])
    Y=make_targets(y[fit],target)
    curvature=cell.curvature(GAIN)
    assert abs(curvature)>1e-3
    rng=np.random.default_rng(SEED)
    record=dict(pins=digest(pin),numpy=np.__version__,scipy=scipy.__version__,cut=cell.cut,den=cell.den,
                gain=GAIN.tolist(),center=CENTER,center_a=cell.physical_logit(CENTER,GAIN),
                targets=target.tolist(),curvature=curvature,models={},seed=SEED)
    arrays=dict(mean=mean,sd=sd)
    preds={}
    def measure(name,a,res=0.,**extra):
        v,c,_,out_err=cell.exact(a,GAIN)
        assert np.isfinite(v).all() and max(out_err,res)<1e-9
        pred=v.argmax(1)
        arrays['pred_'+name]=pred.astype('u1')
        preds[name]=pred
        result=record['models'][name]=dict(hidden_cost_residual=res,output_cost_residual=out_err,
                        output_vs_logit_differences=int((a.argmax(1)!=pred).sum()),**extra)
        for j,k in enumerate(['fit','validation','public']):
            mask=split==j
            result[k]=score(y[mask],v[mask])
        print(name,*(result[k]['correct'] for k in ('fit','validation','public')),flush=True)

    arrays['linear'],s=normal(Xf,Y)
    measure('linear',X@arrays['linear'],stationarity=s)
    start_time=time.perf_counter()
    Q=lift(Xf)
    beta,kkt=normal(Q,Y)
    eig,vec,M=spectral(beta,d)
    record['quad_fit_spectral_seconds']=time.perf_counter()-start_time
    a_quad=lift(X)@beta
    a_recon=np.einsum('ni,cij,nj->nc',X,M,X,optimize=True)
    record['quadratic_reconstruction_max']=float(abs(a_recon-a_quad).max())
    record['frob_projection_reconstruction_max']=float(abs((vec*eig[:,None,:])@vec.transpose(0,2,1)-M).max())
    arrays.update(beta=beta,eig=eig,vec=vec)
    measure('quadratic',a_quad,stationarity=kkt)
    for rank,sizes in [(17,[.2,.05,.0125,.003125]),(9,[.0125])]:
        V=directions(vec,rank)
        z=X@V
        a_trunc=((z.reshape(-1,10,rank)**2)*eig[:,:rank]).sum(2)
        for step in sizes:
            H,res=hidden_design(X,cell,step*V,'both')
            factor=eig[:,:rank]/(curvature*step*step)
            a=((H[:,:rank*10]+H[:,rank*10:]).reshape(-1,10,rank)*factor).sum(2)
            name='compiled_%d_%.6f'%(rank,step)
            measure(name,a,res,rank=rank,step=step,max_coefficient=float(abs(factor).max()),
                    truncation_max=float(abs(a_trunc-a_quad).max()),
                    vs_truncated_max=float(abs(a_trunc-a).max()),
                    vs_quadratic_max=float(abs(a-a_quad).max()),
                    vs_quadratic_disagree=int((a.argmax(1)!=a_quad.argmax(1)).sum()),
                    vs_quadratic_mae=float(abs(a-a_quad).mean()))
    randomized=np.stack([np.linalg.qr(rng.normal(size=(d,d)))[0] for _ in range(10)])
    fake=make_targets(rng.permutation(y[fit]),target)
    _,permuted,_=spectral(normal(Q,fake)[0],d)
    record['label_effect_projector_frob']=[float(np.linalg.norm(V[:,:9]@V[:,:9].T-P[:,:9]@P[:,:9].T)) for V,P in zip(vec,permuted)]
    for name,V,rank,style in [
            ('direct',vec,9,'both'),('full',vec,17,'both'),('random',randomized,9,'both'),
            ('permuted',permuted,9,'both'),('sigmoid',vec,9,'sigmoid'),('fixed',vec,9,'fixed'),
            ('value',vec,9,'value'),('risk',vec,9,'risk')]:
        start_time=time.perf_counter()
        P=SCALE*directions(V,rank)
        Hf,res1=hidden_design(Xf,cell,P,style)
        m=Hf.mean(0)
        sd=Hf.std(0)
        assert sd.min()>1e-9
        W,s=normal(np.c_[(Hf-m)/sd,np.ones(len(Hf))],Y)
        U=W[:-1]/sd[:,None]
        b=W[-1]-m@U
        learned=time.perf_counter()-start_time
        arrays['P_'+name]=P
        arrays['U_'+name]=U
        arrays['b_'+name]=b
        H,res2=hidden_design(X,cell,P,style)
        a=H@U+b
        feed=np.c_[(Hf-m)/sd,np.ones(len(Hf))]@W
        diff=float(abs(feed-a[fit]).max())
        assert diff<1e-9
        measure(name,a,max(res1,res2),style=style,rank=rank,input_and_output_coefficients=P.size+U.size+b.size,
                standardization_folding_diff=diff,stationarity=s,post_direction_fit_seconds=learned)
    for name,p in preds.items():
        for j,part in enumerate(['fit','validation','public']):
            mask=split==j
            won=(preds['direct']==y)&(p!=y)
            lost=(preds['direct']!=y)&(p==y)
            record['models'][name][part].update(
                direct_won=int(won[mask].sum()),direct_lost=int(lost[mask].sum()),
                direct_diff=int((preds['direct'][mask]!=p[mask]).sum()))
    np.savez_compressed(out/'WEIGHTS.npz',**arrays)
    record['weights_sha256']=digest(out/'WEIGHTS.npz')
    (out/'RESULT.json').write_text(json.dumps(record,indent=2,allow_nan=False)+'\n')
if __name__=='__main__':start(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else here)

