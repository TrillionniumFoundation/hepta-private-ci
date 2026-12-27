"""Exact rollout differentiation for a two-decision conditional readout portfolio."""
import sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import network as g
from network import np,MODES,SEEDS,ETA,WIDTH
from train import balanced,CHECK,COEFF
from repair import edit

CLOCKS=("feedback","committed")
COST=np.array([0,*WIDTH])
CAP=1060
PRICE=.004/(32*964)
STAGE=54*32+56*5
BASE=54*32+STAGE+32*sum(WIDTH)
BRANCHES=[(a,b) for a in range(5) for b in range(5)
          if (a or b==0) and COST[a]+COST[b]<=CAP]
A,B=np.array(BRANCHES).T
IND=np.full((5,5),-1,dtype=int)
IND[A,B]=np.arange(len(A))
ACT=IND[1:]>=0
MAC=BASE+(A>0)*STAGE+32*(COST[A]+COST[B])
AGE=np.array([[2 if b==m else 1 if a==m else 0 for m in range(1,5)] for a,b in BRANCHES])


def middle(x):
    return g.side([x[0],x[0],x[1]])


def prepare(x,y):
    prep=g.prepare(x,y,1)
    mid=middle(x)
    prep["mid_mu"]=mid.mean(0)
    prep["mid_sd"]=np.maximum(mid.std(0),.01)
    return prep


def inputs(prep,x):
    z=g.inputs(prep,x)
    mid=(middle(x)-prep["mid_mu"])/(prep["mid_sd"]*24**.5)
    return z+[mid,x[1][:,4:104]]


def start(seed,h=32):
    p=g.start(seed,h,(54,54,54))
    del p["actor"],p["prior"]
    rng=np.random.default_rng(seed+6982)
    p["first"]=rng.normal(0.,.01,(h+24,5))
    p["second"]=rng.normal(0.,.01,(h+24,5))
    p["prior"]=np.zeros(5)
    p["bias"]=np.zeros((4,5))
    return p


def obs(x,h,k):
    return np.c_[h/h.shape[1]**.5,x[6 if k==1 else 3]]


def actors(p,x,history,clock):
    u=obs(x,history[1][0],1)
    index={"committed":1,"feedback":2}[clock]
    v=obs(x,history[index][0],index)
    first=g.softmax(u@p["first"]+p["prior"])
    logits=(v@p["second"])[:,None,:]+p["bias"]
    logits[:,~ACT]=-np.inf
    second=g.softmax(logits.reshape(-1,5)).reshape(logits.shape)
    joint=first[:,A].copy()
    joint[:,1:]*=second[:,A[1:]-1,B[1:]]
    return u,v,index,first,second,joint


def actions(first,second):
    a=first.argmax(1)
    b=second[np.arange(len(a)),np.maximum(a-1,0)].argmax(1)
    return IND[a,np.where(a==0,0,b)]


def emit_all(p,prep,x,history,y,quant):
    outs=[]
    residual=[]
    penalty=[]
    for k in range(3):
        pred=[g.raw(p,prep,history[k][0],x[[4,7,5][k]],j) for j in range(4)]
        cost,diff=g.errors(pred,y,prep["variance"],quant)
        outs.append(pred)
        residual.append(diff)
        penalty.append(cost)
    stage=np.stack(penalty,axis=1)
    quality=np.exp(-stage[:,AGE,np.arange(4)])
    loss=1.-.15*quality.sum(2)-.4*quality.prod(2)+PRICE*(MAC-BASE)[None,:]
    return outs,residual,stage,quality,loss


def evaluate(p,prep,mode,clock,x,y):
    history=g.roll(p,mode,x)
    _,_,_,first,second,joint=actors(p,x,history,clock)
    _,_,stage,_,loss=emit_all(p,prep,x,history,y,True)
    return loss,joint,actions(first,second),stage


def train_step(p,prep,mode,clock,x,y,alpha,eta):
    history=g.roll(p,mode,x)
    u,v,index,first,second,joint=actors(p,x,history,clock)
    outs,residual,_,quality,loss=emit_all(p,prep,x,history,y,False)
    objective,rho,delta=g.objective(loss,joint,alpha,eta)
    # delta is the derivative at log path probabilities up to a common normalizer.
    d=np.zeros((len(alpha),5,5))
    d[:,A,B]=delta
    d1=d.sum(2)
    d2=d[:,1:]-second*d1[:,1:,None]
    d2sum=d2.sum(1)
    grad={name:np.zeros_like(z) for name,z in p.items()}
    grad["first"]=u.T@d1
    grad["prior"]=d1.sum(0)
    grad["second"]=v.T@d2sum
    grad["bias"]=d2.sum(0)
    h=len(p["threshold"])
    dh=[np.zeros_like(s[0]) for s in history]
    dh[1]+=d1@p["first"][:h].T/h**.5
    dh[index]+=d2sum@p["second"][:h].T/h**.5
    factor=rho[:,:,None]*(.15*quality+.4*quality.prod(2,keepdims=True))
    for k in range(3):
        weights=(factor*(AGE==k)).sum(1)
        state=history[k][0]/h**.5
        for j,sl in enumerate(g.SLICES):
            signal=outs[k][j]
            err=residual[k][j]
            weight=weights[:,j:j+1]
            if j==0:
                vec=err*weight
                delta=signal*(vec-(signal*vec).sum(1,keepdims=True))
            else:
                delta=err*(weight*(2./(WIDTH[j]*prep["variance"][j]**.5)))
                delta*=((signal>0)&(signal<1))
            grad["head"][:,sl]+=state.T@delta
            grad["base"][sl]+=delta.sum(0)
            dh[k]+=delta@p["head"][:,sl].T/h**.5
    da=np.zeros_like(dh[-1])
    for k in (2,1,0):
        _,release,dv,dtheta=history[k]
        dr=-.75*dh[k]
        if mode!="linear":
            dr+=da*np.sign(release)
        delta=dh[k]+dr*dv
        dth=dr*dtheta
        grad["threshold"]+=dth.sum(0)/(1+np.exp(-p["threshold"]))
        grad["w"+str(k)]=x[k].T@delta
        grad["b"+str(k)]=delta.sum(0)
        if k:
            dh[k-1]+=.7*delta
            if mode!="linear":
                da=.8*da+.15*dth
    return float(objective),grad


def fit(train,dev,mode,clock,seed,eta,end=128,rate=.025):
    a,x,y=train
    b,u,v=dev
    if min(a)<0 or max(a)>=48 or min(b)<48 or max(b)>=64:
        raise ValueError("actor boundaries")
    prep=prepare(x,y)
    x=inputs(prep,x)
    u=inputs(prep,u)
    alpha=balanced(a)
    beta=balanced(b)
    p=start(seed)
    init={k:z.copy() for k,z in p.items()}
    mom={k:np.zeros_like(z) for k,z in p.items()}
    sq={k:np.zeros_like(z) for k,z in p.items()}
    risk=np.inf
    choices=[]
    for t in range(end+1):
        value,grad=train_step(p,prep,mode,clock,x,y,alpha,eta)
        if t in CHECK or t==end:
            loss,joint,paths,_=evaluate(p,prep,mode,clock,u,v)
            mf=np.exp(ETA*loss)
            ce=float(np.log(beta@mf[np.arange(len(b)),paths])/ETA)
            soft=float(np.log(beta@(joint*mf).sum(1))/ETA)
            fixed=int(np.argmin(beta@mf))
            choices.append([t,value,ce,soft,fixed,float(np.log(beta@mf[:,fixed])/ETA)])
            if ce<risk:
                best={k:z.copy() for k,z in p.items()}
                which=len(choices)-1
                risk=ce
        if t==end:
            break
        for k in p:
            lr=rate*(.35 if k=="base" else 2. if k in ("first","second","prior","bias") else 1.)
            mom[k]=.9*mom[k]+.1*grad[k]
            sq[k]=.999*sq[k]+.001*grad[k]**2
            p[k]-=lr*(mom[k]/(1-.9**(t+1)))/(np.sqrt(sq[k]/(1-.999**(t+1)))+1.e-8)
    for k in ("w0","w1","w2"):
        assert np.array_equal(best[k][3],init[k][3])
    selected=edit(best,prep,"average")
    movement={k:float(np.linalg.norm(best[k]-init[k])) for k in best}
    return selected,prep,dict(dev=choices,pick=which,change=movement,digest=g.hash_model(selected))
