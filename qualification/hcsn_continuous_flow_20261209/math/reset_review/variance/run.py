"""Reconstructed fixed-weight PenDigits variance audit. No training."""
import os,sys,tempfile,ctypes,subprocess,time,json,hashlib
from pathlib import Path
import numpy as np
from scipy.special import expit,softmax,logsumexp
from threadpoolctl import threadpool_info
from reset_review.ten import run as ten
from label_audit.audit import raw_data
from reset_review.ten.run import old

here=Path(__file__).resolve().parent
modes=('iid','strata','recombine','blend','reference','combined','expected')
seeds=(147,258,369)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
absmax=lambda a:float(np.max(np.abs(a)))
clock=time.perf_counter

def moments(L,degree=8):
    # Gauss-Legendre quadrature on each logit interval, including clipped tails.
    t=(np.arange(1,L.nb-1)-2)*L.step-L.limit
    v,w=np.polynomial.legendre.leggauss(degree)
    A=(v+1.)*.5
    x=t[:-1,None]+L.step*A
    weights=(w*L.step*.5)*expit(x)*expit(-x)
    weights=np.r_[expit(t[0]),weights.ravel(),expit(-t[-1])]
    assert abs(weights.sum()-1.)<2.e-14
    grid=np.linspace(.2,.5,L.na)
    value=[]
    for k in range(2):
        def field(j):
            y=L.data[k,:,:,j]
            a,b,c,d=(y[:,i:i+L.nb-3,None] for i in range(4))
            w=b+A*((-2*a-3*b+6*c-d)/6+A*((a-2*b+c)/2+A*(-a+3*b-3*c+d)/6))
            return np.c_[y[:,1],w.reshape(L.na,-1),y[:,-2]]
        z=np.exp(-.25*(field(0)+k*old.tau))
        value.append((z@weights,(-.25*z*field(1))@weights,(z*z)@weights))
    (f,d,m),(r,b,s)=value
    mean=f*(1+r)*(1+r*r)
    slope=d*(1+r)*(1+r*r)+f*b*(1+2*r+3*r*r)
    # E[S^2] via E[P_i P_j] for i<=j and independent columns.
    def gram(f,r,m,s):
        return np.stack([np.stack([m*s**min(i,j)*r**abs(i-j) for j in range(4)]) for i in range(4)])
    K=gram(f,r,m,s)
    C=gram(f,r,.25*m+.75*f*f,.25*s+.75*r*r)
    V=(K.sum((0,1))-mean**2)/(.05**2*4)
    R=(C.sum((0,1))-mean**2)/.05**2
    assert (V>=R-1.e-11).all()
    assert min(np.linalg.eigvalsh(K.transpose(2,0,1)).ravel())>0.
    index=(L.na-1)//2
    assert abs(grid[index]-.35)<1.e-12
    a,b=old.exact(grid)
    return np.array([mean[index],slope[index]]),dict(
        table_mean_vs_analytic=absmax(mean-a),table_slope_vs_analytic=absmax(slope-b),
        four_gram_at_anchor=K[:,:,index].tolist(),
        paired_variance=[float(V.min()),float(V.max())],
        independent_column_means_variance=[float(R.min()),float(R.max())],
        min_eigenvalue=float(np.linalg.eigvalsh(K.transpose(2,0,1)).min()))

class Kernel:
    def __init__(self,tmp,L):
        self.L=L
        self.c,self.info=moments(L)
        check,_=moments(L,16)
        self.info.update(anchor=self.c.tolist(),quadrature_abs=absmax(self.c-check))
        assert self.info['quadrature_abs']<1.e-12
        so=tmp/'renew.so'
        subprocess.run(['cc','-O3','-fPIC','-shared','-std=c11',str(here/'renew.c'),'-o',str(so),'-lm'],check=True)
        self.lib=ctypes.CDLL(str(so))
        self.fn=self.lib.sample
        arr=np.ctypeslib.ndpointer(dtype=np.float64,flags='C_CONTIGUOUS')
        self.fn.argtypes=[ctypes.c_int]*5+[ctypes.c_double]*5+[arr]*5
        self.fn.restype=ctypes.c_int64
        self.tails=0
        self.draws=0
    def run(self,a,u,col,control):
        v,d=np.empty((2,)+a.shape)
        assert u.shape==a.shape+(4,4)
        L=self.L
        self.tails+=int(self.fn(a.size,L.na,L.nb,int(col),int(control),L.step,L.limit,
                          old.tau,*self.c,L.data,np.ascontiguousarray(a),
                          np.ascontiguousarray(u),v,d))
        self.draws+=int(u.size)
        return v,d

def strata(U):
    return (U+np.arange(4)[:,None])*.25

def decode(X,p):
    b,j=old.emit(X@p[:272].reshape(17,16))
    a,r=old.decode(b)
    return a,r*j,p[272:].reshape(17,10)

def estimate(K,a,U,mode,permutation=None):
    if mode=='expected':return old.exact(a)
    if mode=='strata':
        u=np.take_along_axis(strata(U),permutation,axis=-2)
    elif mode in ('recombine','combined'):u=strata(U)
    else:u=U
    g,t=K.run(a,u,mode in ('recombine','combined'),mode in ('reference','combined'))
    if mode=='blend':
        e,d=old.exact(a)
        g,t=.875*e+.125*g,.875*d+.125*t
    return g,t

def output(X,Y,V,h,D,grad):
    b,j=old.emit(h@V[:-1]+V[-1])
    logits,k=old.output_layer(b)
    loss=float((logsumexp(logits,axis=1)-(Y*logits).sum(1)).mean())
    result=None
    if grad:
        r=(softmax(logits,axis=1)-Y)*j*k/len(Y)
        result=np.r_[(X.T@((r@V[:-1].T)*D)).ravel(),(h.T@r).ravel(),r.sum(0)]
    return logits,loss,result

def run(K,X,Y,p,U,mode,permutation=None,grad=True):
    a,d,V=decode(X,p)
    z,w=estimate(K,a,U,mode,permutation)
    h=(z-old.h0)/.05
    logits,loss,g=output(X,Y,V,h,d*w/.05,grad)
    return h,logits,loss,g

def direct_check(K,X,Y,p,U):
    a,d,V=decode(X,p)
    res={}
    for mode in ('iid','blend','expected'):
        m={'iid':'sampled'}.get(mode,mode)
        loss,logits,g,h,_=ten.evaluate(X,Y,p,m,K.L,U,grad=True)
        q,z,r,w=run(K,X,Y,p,U,mode)
        res[mode]=dict(activation=absmax(q-h),score=absmax(logits-z),
                       loss=abs(loss-r),gradient=absmax(g-w))
        assert max(res[mode].values())<5.e-10
    e,t=old.sample_times(a,U)
    z=np.exp(-.25*e)
    v,r=K.run(a,U,False,False)
    res['direct_quantile_32_examples']=dict(
        value=absmax(z.sum(-1).mean(-1)-v),slope=absmax(-.25*(z*t).sum(-1).mean(-1)-r))
    return res


def public(K,X,Y,p,seed):
    rng=np.random.default_rng(seed+22002)
    perm=np.random.default_rng(seed+32002)
    target=run(K,X,Y,p,None,'expected',grad=False)
    truth=Y.argmax(1)
    result={k:[] for k in modes}
    check=None
    for it in range(3):
        U=rng.random((len(X),16,4,4))
        # Independent of jitters. Random pairing is redundant for column-product arms.
        idx=perm.permuted(np.broadcast_to(np.arange(4)[:,None],U.shape),axis=-2)
        for k in np.roll(modes,it):
            t=clock()
            h,z,loss,g=run(K,X,Y,p,U,k,idx,False)
            elapsed=clock()-t
            pred=z.argmax(1)
            result[k].append(dict(correct=int(np.sum(pred==truth)),loss=loss,
                                  mse=float(np.mean((h-target[0])**2)),
                                  disagreement=int(np.sum(pred!=target[1].argmax(1))),
                                  sha256=hashlib.sha256(pred.astype('u1').tobytes()).hexdigest(),
                                  seconds=elapsed))
            if k=='iid' and it==0:
                rr=ten.evaluate(X,Y,p,'sampled',K.L,U)
                check=absmax(rr[1]-z)
                assert check<5.e-11
    return result,check

def gradients(K,X,Y,p,seed):
    rng=np.random.default_rng(seed+42201)
    perm=np.random.default_rng(seed+52201)
    direction=np.random.default_rng(seed+62201).normal(size=p.size)
    direction/=np.linalg.norm(direction)
    base=run(K,X,Y,p,None,'expected')
    fd={}
    res={k:[] for k in modes}
    for it in range(64):
        U=rng.random((len(X),16,4,4))
        idx=perm.permuted(np.broadcast_to(np.arange(4)[:,None],U.shape),axis=-2)
        for k in modes:
            h,z,c,g=run(K,X,Y,p,U,k,idx)
            res[k].append((h,c,g))
            if it==0:
                step=2.e-5
                a,b=[run(K,X,Y,p+t*direction,U,k,idx,False)[2] for t in (step,-step)]
                fd[k]=abs((a-b)/(2.*step)-float(g@direction))
                assert fd[k]<1.e-7
    result={}
    for k,obs in res.items():
        h,c,g=map(np.array,zip(*obs))
        vh=float(np.mean(np.var(h,axis=0,ddof=1)))
        vg=float(np.sum(np.var(g,axis=0,ddof=1)))
        bg=float(np.sum((g.mean(0)-base[3])**2))
        bh=float(np.mean((h.mean(0)-base[0])**2))
        result[k]=dict(hidden_variance=vh,gradient_trace=vg,
                       gradient_mean_diff_norm=float(np.sqrt(bg)),
                       gradient_squared_bias_est=bg-vg/len(g),
                       hidden_squared_bias_est=bh-vh/len(h),
                       loss_mean=float(c.mean()),loss_mean_delta=float(c.mean()-base[2]),
                       loss_sd=float(c.std(ddof=1)),finite_diff=fd[k])
    return result

def outer(K,X,Y,p,seed):
    # 32 independent blocks of four iid-risk gradient estimates.
    rng=np.random.default_rng(seed+72191)
    perm=np.random.default_rng(seed+72192)
    res={'iid':[],'lhs':[]}
    for _ in range(32):
        U=rng.random((4,len(X),16,4,4))
        shift=perm.permuted(np.broadcast_to(np.arange(4)[:,None,None,None,None],U.shape),axis=0)
        for k,v in [('iid',U),('lhs',.25*(U+shift))]:
            obs=[run(K,X,Y,p,q,'iid') for q in v]
            res[k].append([np.mean([a[2] for a in obs]),np.mean([a[3] for a in obs],axis=0)])
    info={}
    for k,x in res.items():
        c,g=map(np.array,zip(*x))
        info[k]=dict(mean_loss=float(c.mean()),loss_variance=float(np.var(c,ddof=1)),
                     gradient_trace=float(np.var(g,axis=0,ddof=1).sum()))
    delta=np.array([x[0]-y[0] for x,y in zip(res['lhs'],res['iid'])])
    info.update(paired_loss_difference=float(delta.mean()),paired_se=float(delta.std(ddof=1)/np.sqrt(len(delta))))
    return info

def main(data,out):
    os.sched_setaffinity(0,{1})
    assert all(t['num_threads']==1 for t in threadpool_info())
    src=ten.here/'WEIGHTS.npz'
    assert sha(src)=='d5cb93e611136602f22ed528ccc9f82e6eaad9cf42423f12e5062b98ecb1c24b'
    weights=np.load(src)
    x,y,s=raw_data(data/'inputs')
    X=np.c_[x.astype(float)/50-1,np.ones(len(y))]
    Y=np.eye(10)[y]
    fit=np.flatnonzero(s==0)[:128]
    pub=s==2
    with tempfile.TemporaryDirectory() as tmp:
        t=clock()
        K=Kernel(Path(tmp),ten.Lookup(Path(tmp)))
        build=clock()-t
        cases=[]
        for seed in seeds:
            p=weights[f'{seed}_expected']
            idx=fit[:32]
            check=direct_check(K,X[idx],Y[idx],p,np.random.default_rng(seed+8888).random((len(idx),16,4,4)))
            public_run,gap=public(K,X[pub],Y[pub],p,seed)
            grad=gradients(K,X[fit],Y[fit],p,seed)
            aux=outer(K,X[fit[:32]],Y[fit[:32]],p,seed)
            cases.append(dict(seed=seed,check=check,public=public_run,gradient=grad,
                              public_iid_gap=gap,outer=aux))
            print(seed,[sum(u['correct'] for u in public_run[k]) for k in modes],flush=True)
        summary={}
        for k in modes:
            obs=[v for case in cases for v in case['public'][k]]
            means={key:float(np.mean([r['gradient'][k][key] for r in cases])) for key in cases[0]['gradient'][k]}
            summary[k]=dict(gradient=means,correct=sum(r['correct'] for r in obs),
                            disagreement=sum(r['disagreement'] for r in obs),
                            loss=float(np.mean([r['loss'] for r in obs])),
                            mse=float(np.mean([r['mse'] for r in obs])),
                            median_seconds=float(np.median([r['seconds'] for r in obs])))
        pins={str(f.relative_to(here.parents[1])):sha(f) for f in [
            here/'PROTOCOL.md',here/'renew.c',here/'run.py',ten.here/'run.py',ten.here/'paths.c',
            Path(old.__file__),src,here.parents[1]/'label_audit/audit.py',
            here.parents[1]/'clocked_control/ANALYTIC_RESULT.json']}
        record=dict(summary=summary,cases=cases,moments=K.info,setup_seconds=build,
                    clipped=K.tails,uniforms_processed=K.draws,
                    cpu=sorted(os.sched_getaffinity(0)),pins=pins)
    out.write_text(json.dumps(record,ensure_ascii=False,sort_keys=True,indent=1,allow_nan=False)+'\n')
    for k,row in summary.items():
        print(k,row['correct'],row['gradient']['hidden_variance'],row['gradient']['gradient_trace'])

if __name__=='__main__':
    main(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else here/'RESULT.json')

