"""Independent high-precision physics, binary bisection over w=exp(c/2), and KKT checks."""
from pathlib import Path
import json,math,sys,hashlib
import mpmath as mp
import numpy as np
from scipy.special import expit
from label_audit.audit import raw_data
from hx_exact_reference import Parameters
from hx_cost_boundary.oracle import CostOracle

here=Path(__file__).resolve().parent
base=here.parent
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def peak(x):return float(abs(x).max())
def setup():
    mp.mp.dps=80
    src=read(base/'hx_cost_boundary/cases.json')
    rost=read(base/'hx_direct_gain_edit/ROSTER.json')
    sp=rost['frozen_cost_cell']
    cfg=next(c for c in src['configurations'] if c['name']==sp['configuration_name'])
    p=Parameters(**dict(src['base_parameters'],maturity=cfg['maturity'],liquidity=cfg['liquidity'],
        r=3/32,delta=5/64,sigma=.25,recovery=.1))
    q=CostOracle(p,reset_gap=cfg['reset_gap'],delay=cfg['delay'],span=cfg['span'])
    assert q.gamma==mp.mpf('1.5') and q.eta==mp.mpf(2)
    x=mp.mpf(.08)
    L=q.cost(-.004,'stationary')
    d=q.cost(-.016,'stationary')-L
    low,high=map(mp.mpf,sp['padded_bound_threshold_interval'])
    qmin=(1+q.gamma)*q.b*mp.exp(low)/2
    nmax=2*mp.exp(q.gamma*(high-sp['active_x_interval'][0]))/q.rho(high)
    mmax=2*q.gamma**2*nmax/qmin/q.rho(high)**2
    s,t=3/d/nmax,3/d/mmax
    c0=q.solve(L+mp.mpf('.75')*d,'stationary',guess=-.013)
    den=mp.exp(-.016)-mp.exp(-.004)
    Ex=q.extension(x)
    def A(c,u):
        v=(q.cost(c,'stationary')-L)/d
        U=Ex+q.derivative(c)/q.gamma*mp.exp(q.gamma*(c-x))
        N=mp.exp(q.gamma*(c-x))/q.rho(c)
        return mp.log(v/(1-v))-u[0]*s*U+u[1]*t*N
    def inv(v,u):return A(q.solve(L+mp.mpf(v)*d,'stationary',guess=-.010),u)
    gain=(.25,.25)
    Ap=mp.diff(lambda c:A(c,gain),c0)
    App=mp.diff(lambda c:A(c,gain),c0,2)
    curv=mp.exp(c0)*(Ap-App)/(den*Ap**3)
    tgt=[float(inv(mp.sigmoid(v),gain)) for v in (-1,1)]
    b,C,A0,D,T,reset,g,h=map(float,[q.b,q.f_minus/q.r,q.negative,q.positive,
        q.s*mp.exp(-q.a*q.gamma),q.s*q.reset_equity,q.gamma,mp.exp(-x*q.gamma)])
    M0=float(mp.exp(c0))
    V0=float(L);span=float(d);s0,t0,E0=map(float,[s,t,Ex])
    def eval_pair(w,a,u):
        w2=w*w
        w3=w2*w
        be=b*w2
        pos=D*w2*w2
        neg=A0/w3
        der=be-g*neg+2*pos
        rho=1-T*w3
        k=reset-C-be-neg-pos-rho*der/g
        logit=a+(u[0]*s0)*(E0+h*w3*der/g)-(u[1]*t0)*h*w3/rho
        v=expit(logit)
        return k-(V0+span*v),v
    def bisect(a,u):
        Z=np.empty_like(a)
        prob=np.empty_like(a)
        res=0.
        for j in range(0,len(a),128):
            chunk=a[j:j+128]
            lo=np.full_like(chunk,math.exp(-.008))
            hi=np.full_like(chunk,math.exp(-.002))
            for _ in range(44):
                c=.5*(lo+hi)
                test=eval_pair(c,chunk,u)[0]>0
                lo=np.where(test,c,lo)
                hi=np.where(test,hi,c)
            w=(lo+hi)/2
            err,p=eval_pair(w,chunk,u)
            Z[j:j+128]=(w*w-M0)/float(den)
            prob[j:j+128]=p
            res=max(res,peak(err))
        return Z,prob,res
    return bisect,dict(cut=float(c0),center_a=float(A(c0,gain)),curvature=float(curv),targets=tgt,den=float(den))

def audit(root):
    saved=read(here/'RESULT.json')
    assert sha(here/'WEIGHTS.npz')==saved['weights_sha256']
    assert sha(here/'SOURCE_MANIFEST.json')==saved['pins']
    for rel,h in read(here/'SOURCE_MANIFEST.json')['files'].items():assert sha(base/rel)==h
    arrays=np.load(here/'WEIGHTS.npz',allow_pickle=False)
    x,y,split=raw_data(root)
    fit=split==0
    raw=x.astype(float)
    a=(raw-raw[fit].mean(0))/raw[fit].std(0)
    X=np.column_stack((a,np.ones(len(a))))
    assert peak(a-(x/100.-arrays['mean'])/arrays['sd'])<1e-11
    bisection,p=setup()
    errors={k:peak(np.asarray(v)-saved[k]) for k,v in p.items()}
    assert max(errors.values())<1e-10
    Y=np.where(y[fit,None]==np.arange(10),*p['targets'][::-1])
    Q=np.array([X[fit,j]*X[fit,k]*(1. if k==j else np.sqrt(2.))
                for j in range(17) for k in range(j,17)]).T
    normal=peak(Q.T@(Q@arrays['beta']-Y)/len(Q)+.001*arrays['beta'])
    assert normal<1e-11
    C=arrays['vec']; V=arrays['eig']
    E=peak(C.transpose(0,2,1)@C-np.eye(17))
    assert E<1e-11
    assert np.all(np.diff(abs(V),axis=1)<=0)
    def projection(r):
        M=np.concatenate([v[:,:r] for v in C],axis=1)
        return M
    Xf=X[fit]
    Z=(Xf@projection(17)).reshape(-1,10,17)
    projection_error=peak((Z**2*V).sum(2)-Q@arrays['beta'])
    assert projection_error<1e-10
    result=dict(independent_physics_differences=errors,quad_stationarity=normal,projection_error=projection_error,
                projector_error=E,weights_sha256=saved['weights_sha256'],models={})
    for tag,r in [('direct',9),('full',17)]:
        P=projection(r)*1.5
        assert peak(P-arrays['P_'+tag])<1e-12
        z=X@P
        H,_,res=bisection(np.column_stack((z,-z))+p['center_a'],(.25,.25))
        W,b=arrays['U_'+tag],arrays['b_'+tag]
        a=H@W+b
        sd=H[fit].std(0)
        mean=H[fit].mean(0)
        Hstd=np.column_stack(((H[fit]-mean)/sd,np.ones(fit.sum())))
        Wstd=np.row_stack((W*sd[:,None],b+mean@W))
        kkt=peak(Hstd.T@(a[fit]-Y)/fit.sum()+.001*Wstd)
        _,prob,err=bisection(a,(.25,.25))
        pred=prob.argmax(1)
        assert np.array_equal(pred,arrays['pred_'+tag])
        assert max(res,err,kkt)<1e-9
        rec=dict(rank=r,hidden_res=res,out_res=err,stationarity=kkt,
                 hidden_roots=int(H.size),output_roots=int(prob.size),different_winners=0)
        for i,k in enumerate(('fit','validation','public')):
            w=split==i
            correct=int((pred[w]==y[w]).sum())
            assert correct==saved['models'][tag][k]['correct']
            rec[k]=correct
        result['models'][tag]=rec
    result['passed']=True
    return result

if __name__=='__main__':
    result=audit(Path(sys.argv[1]))
    print(json.dumps(result,indent=2))
    if len(sys.argv)>2:
        with Path(sys.argv[2]).open('x') as f:json.dump(result,f,indent=2)

