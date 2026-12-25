"""One initial Q24 draw applies to two causal, equally paid physical paths."""
from types import SimpleNamespace
import numpy as np
from scipy.special import expit
from scipy.spatial.distance import cdist
import torch

from origin_plans import prepare,panel,subset,fingerprint
from origin_surface import Market,GRID,Calibration,net_quality,increment,U,V,require
from origin_population import sample,take,PRICES

Q=1<<24
RULES=[("fixed",i/16,0) for i in range(17)]+[("odds",n,p) for n in range(-6,7) for p in (1,2,4,0)]
LABELS=("old","local","half","posterior","even","nonzero","neighbors","average","protect",
        "off","old_paid","local_paid","average_paid","protect_paid")


def tick(x):
    return np.rint(np.clip(x,0.,1.)*Q)/Q


class Mixture:
    def __init__(self,a,w,b,s):
        x=np.concatenate([a.rows.x,b.rows.x])
        self.source=np.r_[np.zeros(len(w)),np.ones(len(s))]
        self.weights=.5*np.r_[w,s]
        self.enc=Calibration(x,np.concatenate([a.rows.y,b.rows.y]),self.weights,
                             a.rows.x.mean(0),a.rows.x.std(0))
        design=self.design(x)
        target=self.source
        coef=np.zeros(design.shape[1])
        reg=.001*np.eye(len(coef))
        reg[0,0]=0.
        def score(c):
            t=design@c
            return float(self.weights@(np.logaddexp(0.,t)-t*target)+.5*(c@reg@c))
        for step in range(80):
            p=expit(design@coef)
            grad=design.T@(self.weights*(p-target))+reg@coef
            if abs(grad).max()<1.e-11:
                break
            hess=(design.T*(self.weights*p*(1.-p)))@design+reg
            d=np.linalg.solve(hess,grad)
            alpha=1.
            while score(coef-alpha*d)>score(coef)-1.e-4*alpha*(grad@d)+1.e-14:
                alpha*=.5
                require(alpha>1.e-9,"line search")
            coef-=alpha*d
        require(abs(grad).max()<1.e-11,"logistic stationarity")
        self.coeff=coef
        self.info=dict(steps=step,residual=float(abs(grad).max()),penalized=score(coef))

    def design(self,x):
        z=self.enc.encode(x)
        u=[z[:,j]*z[:,k] for j in range(3) for k in range(j,3)]
        return np.column_stack((np.ones(len(x)),z,*u,x[:,1]==0))

    def portfolio(self,x,extra=False):
        t=self.design(x)@self.coeff
        def rule(k,n,p):
            if k=="fixed":
                return np.full(len(x),n)
            signal=t-n*np.log(2.)
            return expit(p*signal) if p else signal>=0.
        out=tick(np.stack([rule(*spec) for spec in RULES]))
        require(np.array_equal(out*Q,np.rint(out*Q)),"Q24")
        if not extra:
            return out
        z=self.enc.encode(x)
        parts=[]
        for lo in range(0,len(z),32):
            d=cdist(z[lo:lo+32],self.enc.knots)
            radius=np.partition(d,63,axis=1)[:,63]
            a=np.where(d<=radius[:,None],self.weights/np.maximum(.1,d),0.)
            parts.append((a@self.source)/a.sum(1))
        simple=tick(np.stack([expit(t),t>=0.,x[:,1]!=0.,np.concatenate(parts)]))
        return out,simple


def prior():
    code,train,state,meta=prepare()
    base=panel(code,train,train[:64])
    nets=[]
    for j in (4,12,20):
        net=subset(base,j,code["Origin"])
        net.load_state_dict({k:v[j:j+4] for k,v in state.items()})
        require(fingerprint(net)==meta["final"][j:j+4],"initial model")
        nets.append(net.eval())
    return nets


@torch.no_grad()
def levels(data,nets):
    p=SimpleNamespace(start=torch.tensor(data.start,dtype=torch.float32),
                      encoder=torch.tensor(data.rows.x,dtype=torch.float32),
                      origin_mean=torch.tensor(data.mu,dtype=torch.float32))
    return [m.initial(p)[1,:,None,:].numpy() for m in nets]


class Arms:
    def __init__(self,d,old,fitted,active,shares,off=False):
        start=old[:,0].astype(float)
        original=(old+active.offset.astype(np.float32)).clip(0.,1.)
        weight=active.off_order if off else active.order
        self.left=old.astype(float)+np.cumsum(weight*(original-old),axis=1)
        self.right=fitted[:,None]+increment(fitted,weight,active.offset)*shares
        self.text=active.off_text if off else active.text
        self.fee=active.fee
        self.scale=d.scale
        self.target=d.rows.y[:,None]
        self.change=self.right-self.left
        require(min(self.left.min(),self.right.min())>=-2.e-7 and
                max(self.left.max(),self.right.max())<=1.+2.e-7,"admissible paths")
        if not off:
            require(abs(self.quality(np.zeros((1,len(start))))[0]-active.raw).max()<2.e-10,"exact endpoint")

    def quality(self,policy):
        mix=self.left+self.change*policy[...,None,None]
        return net_quality(self.text,np.square(mix-self.target)/self.scale,self.fee)

    def surface(self,market,policy):
        return np.concatenate([market.value(self.quality(policy[j:j+6]))for j in range(0,len(policy),6)])


def fit_gate(a,w,b,part,record,nets):
    k=record["fold"]
    fit=[j for j in range(26)if j%5!=k]
    idx,s=sample(part,fit)
    train=take(b,idx)
    gate=Mixture(a,w,train,s)
    markets=(Market(a.rows.features,w),Market(train.rows.features,s))
    states=[gate.enc.predict(d.rows.x) for d in (a,train)]
    actions=[gate.portfolio(d.rows.x) for d in (a,train)]
    init=[levels(d,nets) for d in (a,train)]
    rows=[]
    for j in range(3):
        par=GRID[record["models"][j]["recursive"]]
        arms=[Arms(d,init[t][j],states[t],d.book[j][0],par) for t,d in enumerate((a,train))]
        ce=np.stack([x.surface(m,v) for x,m,v in zip(arms,markets,actions,strict=True)])
        require(ce.shape==(2,69) and np.isfinite(ce).all(),"policies")
        gains=ce-ce[:,[0,16]].max(1,keepdims=True)
        smallest=gains.min(0)
        avg=ce.mean(0)
        best=int(np.argmax(smallest))
        expected=int(np.argmax(avg))
        gap=0.
        for t,market in enumerate(markets):
            for p in (best,expected):
                v=arms[t].quality(actions[t][p:p+1])[0]
                gap=max(gap,float(abs(market.scalar(v)-ce[t,p])))
        require(gap<2.e-10,"separate reductions")
        rows.append(dict(prices=ce.tolist(),check=gap,protect=best,average=expected,
                         guaranteed=float(smallest[best]),cost=float(avg[expected]-avg[best])))
    return gate,dict(fold=k,classifier=gate.info,choices=rows)


def forecast(d,nets,gate,record,solution):
    joint,simple=gate.portfolio(d.rows.x,True)
    anchors=gate.enc.predict(d.rows.x)
    initial=levels(d,nets)
    result=[]
    for j,q in enumerate(solution["choices"]):
        par=GRID[record["models"][j]["recursive"]]
        blank,paid=d.book[j]
        old=initial[j]
        rule=np.vstack([joint[[0,16,8]],simple,joint[[q["average"],q["protect"]]]])
        primary=Arms(d,old,anchors,blank,par).quality(rule)
        off=Arms(d,old,anchors,blank,par,True).quality(rule[8:9])
        alternate=Arms(d,old,anchors,paid,par).quality(rule[[0,1,7,8]])
        result.append((np.concatenate((primary,off)),alternate,blank.pay,blank.send,rule[-2:]))
    return result


def value(d,results,index,w):
    price=Market(d.rows.features[index],w)
    rows=[]
    shares=[]
    for primary,alternate,pay,send,policy in results:
        v=price.value(primary[:,index])
        extra=[]
        for j,u in enumerate((0,1,7,8)):
            cells=[]
            for f,fee in enumerate(PRICES):
                used=send[index,f]
                yes=pay[index,f]
                y=np.where(used[:,None],alternate[j,index],primary[u,index])
                y[:,2:]-=yes[:,None]*(fee/256.)
                cells.append(price.scalar(y,yes))
            extra.append(float(V(np.mean(U(np.array(cells),.45)),.45)))
        rows.append(np.r_[v,extra])
        shares.append(policy[:,index]@w)
    return np.stack(rows),np.stack(shares)
