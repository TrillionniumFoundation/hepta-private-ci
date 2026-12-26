"""Maturity-conditioned dynamics, causal recurrent BP, and matched controls."""
from contract import *
import ctypes as ct
import tempfile,subprocess,json
from scipy.special import expit,softmax
import flow,experiment
HERE=Path(__file__).resolve().parent
MODES=("fixed","gain","horizon","both","linear")
class Engine(Fast):
    def __init__(self):
        super().__init__()
        with tempfile.TemporaryDirectory() as d:
            lib=Path(d)/'hermite.so'
            subprocess.run(["g++","-std=c++17","-O3","-shared","-fPIC",str(HERE/'eval.cc'),"-o",str(lib)],check=True)
            self.fn=ct.CDLL(str(lib)).calc
            arr=lambda t:np.ctypeslib.ndpointer(t,flags=('ALIGNED','C_CONTIGUOUS'))
            self.fn.argtypes=[arr(np.float64),ct.c_int,ct.c_double,ct.c_int,ct.c_int,
                              arr(np.float64),arr(np.int64),arr(np.float64),arr(np.float64)]
            self.fn.restype=ct.c_int
    def call(self,x,p):
        i,t=p
        n,k=x.shape
        if i.shape!=(k,) or t.shape!=i.shape or i.min()<0 or i.max()>=len(self.table):
            raise ValueError("wrong parameter shape or index")
        out=np.empty((4,n,k,2))
        if self.fn(self.table,self.table.shape[1],self.rate,n,k,x,i,t,out):raise ValueError("x outside table")
        return out

def settings(p):
    lm=np.log(10.)
    a=expit(p.get("term",np.full_like(p["b"],np.log(np.log(2.)/(lm-np.log(2.))))))
    s=expit(p.get("strength",np.zeros_like(a)))
    return lm*a,lm*a*(1-a),1.30*s,1.30*s*(1-s)

def init(d,h,seed,mode):
    p=flow.init("hx",d,h,10,np.random.default_rng(seed))
    if mode in ("horizon","both","linear"):
        p["term"]=np.full(h,np.log(np.log(2.)/np.log(5.)))
    if mode in ("gain","both","linear"):
        p["strength"]=np.zeros(h)
    return p

def run(e,X,p,mode,*,exact=False):
    n,T,d=X.shape
    h=p['b'].size
    m,dm,g,dg=settings(p)
    pack=e.prepare(m)
    if exact:
        hs=[Priced(b) for b in np.exp(m)]
        def evaluate(x):
            r=np.stack([w.forces(x[:,j],True) for j,w in enumerate(hs)],1)
            r[...,4:]*=np.exp(m)[None,:,None]
            return r.reshape(len(x),h,4,2).transpose(2,0,1,3)
    else:
        def evaluate(x):
            return e.call(x,pack)
    c0,dx0,db0,dxdb0=evaluate(np.full((1,h),.32))
    wire=np.zeros((n,T+1,h))
    x=np.full((n,h),.32)
    a=np.zeros_like(x)
    pre=X@p['win']+p['b']
    tape=[]
    hits=np.zeros((n,h),int)
    for j in range(T):
        v=np.tanh(pre[:,j]+wire[:,j]@p['w'])
        if mode=='linear':
            z=(x-.32)[...,None]*dx0
            dx=dx0
            db=(x-.32)[...,None]*dxdb0
        else:
            z,dx,db,_=evaluate(x)
            z=z-c0
            db=db-db0
        R=g*z[...,1]
        nx=.62*x+.38*(.32-.8*z[...,0]-R+a+.45*v)
        a=.848*a+.152*R
        wire[:,j+1]=.35*wire[:,j]+2.6*(nx-.32)
        hits+=(x>0)&(nx<=0)
        x=nx
        tape.append((v,z[...,1],dx,db))
    f=np.concatenate([wire[:,1:].mean(1),wire[:,-1]],1)
    logits=f@p["out"]+p["bias"]
    def reverse(dy):
        grad=dict(out=f.T@dy,bias=dy.sum(0))
        mean,r=np.split(dy@p['out'].T,2,axis=1)
        u=np.empty_like(pre)
        ax=aa=0.
        dgain=dterm=0.
        for j in reversed(range(T)):
            v,l,dx,db=tape[j]
            r=r+mean/T
            s=ax+2.6*r
            u[:,j]=.171*s*(1-v*v)
            r=.35*r+u[:,j]@p['w'].T
            gr=.152*aa-.38*s
            dgain=dgain+(gr*l).sum(0)
            dterm=dterm+(-.304*s*db[...,0]+gr*g*db[...,1]).sum(0)
            ax=.62*s-.304*s*dx[...,0]+gr*g*dx[...,1]
            aa=.38*s+.848*aa
        grad.update(win=X.reshape(-1,d).T@u.reshape(-1,h),b=u.sum((0,1)),
                    w=wire[:,:-1].reshape(-1,h).T@u.reshape(-1,h))
        if "strength" in p:grad["strength"]=dgain*dg
        if "term" in p:grad["term"]=dterm*dm
        return grad
    return logits,reverse,hits

def fit(e,name,mode,seed,sets):
    (X,y,_),(dev,yd,gd),(test,yt,gt)=sets
    p=init(X.shape[-1],16,seed,mode)
    moms=[{k:np.zeros_like(z) for k,z in p.items()} for _ in range(2)]
    rng=np.random.default_rng(seed+1000)
    it=0
    best=np.inf
    chosen=30
    for epoch in range(1,31):
        ix=rng.permutation(len(y))
        for start in range(0,len(y),48):
            rows=ix[start:start+48]
            z,bp,_=run(e,X[rows],p,mode)
            grad=softmax(z,1)
            grad[np.arange(len(rows)),y[rows]]-=1.
            grad=bp(grad/len(rows))
            it+=1
            experiment.adam(p,grad,*moms,it)
        if name=="digits":
            loss=experiment.ce(run(e,dev,p,mode)[0],yd)
            if loss<best:
                selected={k:v.copy() for k,v in p.items()}
                chosen,best=epoch,loss
    if name=="digits":p=selected
    z,_,hits=run(e,test,p,mode)
    reference=run(e,test,p,mode,exact=True)[0]
    meters=experiment.metrics(z,yt,gt)
    validation=experiment.metrics(run(e,dev,p,mode)[0],yd,gd)
    lm,_,g,_=settings(p)
    return dict(data=name,mode=mode,seed=seed,params=sum(v.size for v in p.values()),chosen=chosen,
                m=np.exp(lm).tolist(),gain=g.tolist(),test=meters,dev=validation,
                exact_max=float(np.max(abs(z-reference))),disagreements=int((z.argmax(1)!=reference.argmax(1)).sum()),
                crossings=float(hits.mean()/test.shape[1]),repeat=float((hits>=2).mean()))

if __name__=="__main__":
    name=sys.argv[1]
    data=experiment.load_data(name,HERE.parents[1]/'audio')
    engine=Engine()
    for seed in experiment.SEEDS:
        for mode in MODES:
            print(json.dumps(fit(engine,name,mode,seed,data),separators=(',',':'),allow_nan=False),flush=True)
