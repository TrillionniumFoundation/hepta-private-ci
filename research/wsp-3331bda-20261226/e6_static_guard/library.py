"""Design an eight-item static portfolio, no external law or settlement labels."""
from shared import (np,TRAIN,sample,survey,try_bias,common,reload_actor,clock,
                    first,record,load,tag,sys,HERE)
from scipy.optimize import minimize
from scipy.special import ndtr,logsumexp
from fractions import Fraction as F

N=512
K=8
DX=.0005
POINTS=np.arange(1,721)*DX
D0=np.array([.002,.006,.014,.03,.06,.12,.24,.36])
SETUPS=('single','greedy','uniform','bp','hybrid')

def develop():
    panel=sample(TRAIN,N)
    inputs=[]
    for name in ('plain','stress'):
        for p in panel[name]:
            info,useful=survey(p,first(p))
            candidates=try_bias(POINTS,info,useful)
            row=np.zeros(len(POINTS))
            for d,z,h in candidates:
                # A small per-accepted-task reward prevents ignoring rare cheap hits.
                row[int(round(d/DX))-1]=float(z)+.002
            inputs.append(row)
    a=np.array(inputs)
    return a,tag(panel)

def merit(A,coords):
    return float(np.max(A[:,coords],axis=1).sum())

def greedy(A):
    v=np.zeros(len(A))
    ids=[]
    gains=[]
    upper=[]
    for _ in range(K):
        deltas=np.maximum(0.,A-v[:,None]).sum(axis=0)
        top=np.sort(deltas)[-K:]
        upper.append(float(v.sum()+sum(top)))
        deltas[ids]=-np.inf
        j=int(np.argmax(deltas))
        ids.append(j)
        v=np.maximum(A[:,j],v)
        gains.append(float(v.sum()))
    return ids,gains,min(min(upper),float(A.max(axis=1).sum()))

def smooth(A,d,t,s):
    # Convolve each piecewise constant objective with a normalized Gaussian.
    edges=DX*(np.arange(A.shape[1]+1)+.5)
    z=(edges[:,None]-d[None,:])/t
    w=np.diff(ndtr(z),axis=0)
    dw=-np.diff(np.exp(-.5*z*z),axis=0)/(np.sqrt(2*np.pi)*t)
    h=A@w
    normal=logsumexp(h/s,axis=1)
    alpha=np.exp(h/s-normal[:,None])
    f=-s*normal.sum()
    g=-(alpha*(A@dw)).sum(axis=0)
    return f,g

def project(x):
    return np.maximum(0,np.minimum(len(POINTS)-1,np.rint(x/DX).astype(int)-1))

def train(A,seeds):
    C=np.ascontiguousarray(A[A.max(axis=1)>0])
    best=None
    calls=[]
    for i,seed in enumerate(seeds):
        x=seed.copy()
        for j in range(5):
            if j:
                width,temp=[(.02,.005),(.005,.001),(.001,.0004),(.00025,.0001)][j-1]
                opt=minimize(lambda u:smooth(C,u,width,temp),x,jac=True,method='L-BFGS-B',
                       bounds=[(DX,POINTS[-1])]*K,
                       options=dict(maxiter=96,maxfun=128,maxls=20,ftol=1e-13,gtol=1e-9))
                x=opt.x
                calls.append(int(opt.nfev))
            ids=project(x)
            score=merit(A,ids)
            if best is None or score>best['score']:
                best=dict(score=score,seed=i,stage=j,ids=ids.tolist())
    return best,dict(stages=calls,calls=sum(calls))

def schedule():
    t=clock()
    A,panel=develop()
    t0=clock()
    ids,curve,upper=greedy(A)
    t1=clock()
    trial=np.random.default_rng(TRAIN+71)
    starts=[D0,np.linspace(.006,.354,K)]+[trial.uniform(.001,.36,K) for i in range(3)]
    bp,note=train(A,starts)
    t2=clock()
    hybrid,extra=train(A,[POINTS[ids]])
    t3=clock()
    use=dict(single=ids[:1],greedy=ids,uniform=project(D0).tolist(),bp=bp['ids'],hybrid=hybrid['ids'])
    data=dict(panel=panel,training_pairs=N,proxy=tag(A.tolist()),nonzero=int(sum(A.max(axis=1)>0)),
              greedy_curve=curve,upper_estimate=upper,bp=note,warm=extra,bp_pick=bp,hybrid_pick=hybrid,arms={})
    for key,choices in use.items():
        vals=POINTS[choices].tolist()
        data['arms'][key]=dict(offsets=vals,score=merit(A,choices),distinct=len(set(vals)),
               archives=[reload_actor(common(d))[1] for d in vals])
    time=dict(training_inputs=(t0-t)/1e9,greedy=(t1-t0)/1e9,bp=(t2-t1)/1e9,warm=(t3-t2)/1e9)
    return data,time

if __name__=='__main__':
    mode=sys.argv[1]
    data,timing=schedule()
    print(timing,data['nonzero'],data['upper_estimate'])
    for k,z in data['arms'].items():
        print(k,z['offsets'],z['score'])
    print(record('bank.json',data,mode))
    if mode!='verify':
        print(record('build_cost.json',timing,mode))
