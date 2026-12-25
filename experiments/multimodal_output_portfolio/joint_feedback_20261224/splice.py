"""Choose content after purchase without changing payment, inventory, or the public history."""
import base64
import json
import os
from pathlib import Path
import time
import zlib

from splice_bank import bank,prepare,offers,netvalue,np,require,read
from filtration import encode,Q,Price,U,V,BASE,PRICES,digest,references,groups
from splice_math import Guard,maximize,evaluate

METHODS=("base","fixed","pooled","robust","hard","motion","all")
FEES=np.array(PRICES[:3])/256.


def decode(text,f):
    w=np.frombuffer(zlib.decompress(base64.b64decode(text,validate=True)),"<u4").reshape(12,3,f,16)
    require((w.sum(-1)==Q).all() and np.max(w)<=Q,"units")
    return w/Q


def surface(p,y,fee,extra=0.):
    # The optional extra charge applies both late dates to every nonempty switch.
    cost=fee+extra*(np.arange(len(y))>0)[:,None]
    b=p.b[:,3]
    eta=p.b[:,2]
    node=p.r[3]
    aft=V(node(U(y[:,:,3]-cost,b)),p.b3[p.s.g[3][np.unique(node.g,return_index=True)[1]]])
    return p.r[2](.5*(U(y[:,:,2]-cost,eta)+U(aft[:,node.g],eta)))


def apply(p,a,policy):
    # Each row is a policy in a common menu, at the actual paid prefix.
    z=np.einsum("af,kfa->kf",a,policy)
    return U(p.root_value("gate",p.pool(z)),BASE)


def direct(p,y,fee,mask):
    a=surface(p,y,fee)
    return apply(p,a,mask)


def choose(p,y,fee):
    a=surface(p,y,fee)
    n=a.shape[1]
    idx=np.argmax(U(p.root_value("gate",p.pool(a[:8])),BASE))
    decisions=[np.zeros(n,int),np.full(n,idx),a[:8].argmax(0),
               np.where(a[8]>a[0],8,0),a.argmax(0)]
    return dict(zip(("base","fixed","pooled","motion","all"),np.eye(16)[decisions],strict=True))


def solve(s,y,g,a,b,c):
    guard=Guard(s,g)
    f=guard.now.n
    orders={k:np.empty((12,3,f,16)) for k in METHODS}
    diag=[]
    rng=np.random.default_rng(44261)
    begin=time.monotonic()
    for i in range(12):
        z=offers(a[i],b[i])
        v=netvalue(z,c[i])
        require(np.array_equal(v[0],y[1,24+i]),"initial")
        p=Price(s,y[:,24+i:25+i],np.ones(len(g))/len(g),"recursive")
        gap=0.
        for j,fee in enumerate(FEES):
            fitted=choose(p,v,fee)
            for k,w in fitted.items():
                orders[k][i,j]=w
            check=apply(p,surface(p,v,fee),orders["base"][i,j:j+1])
            original=U(p.root_value("gate",p.pool(p.choices(fee)[1])),BASE)
            gap=max(gap,float(abs(check-original).max()))
        x=np.stack([guard.gains(z[:8],c[i],fee)for fee in FEES])
        rob,hard,stats=maximize(x)
        for k,w in (("robust",rob),("hard",hard)):
            orders[k][i]=np.pad(w,((0,0),(0,0),(0,8)))
        names=METHODS[:5]
        raw=np.stack([orders[k][i]for k in names])
        bounds=np.stack([evaluate(x,w[:,:,:8])for w in raw])
        slack=1.e9
        stress=1.e9
        for sign in range(5):
            mix=rng.dirichlet(np.ones(20)*(.2 if sign%2 else 2.))
            w=mix[g]/np.bincount(g)[g]
            test=z.copy()
            if sign==1:
                test[:,:,:,3]=0.
            if sign==2:
                test[:,:,:,3]=rng.uniform(0.,1000.,size=z.shape[1:3])
            if sign==3:
                test[:,:,:,3]=np.max(z[0,:,:,:3],axis=-1)
            if sign==4:
                test[:,:,:,3]=rng.exponential(3.,size=z.shape[1:3])
            price=netvalue(test,c[i])
            h=Price(s,np.tile(price[None,:1],(2,1,1,1)),w,"recursive")
            value=sum(direct(h,price,fee,raw[:,j])for j,fee in enumerate(FEES))/6.
            slack=min(slack,float((value-value[0]-bounds@mix).min()))
            stress=min(stress,float(value[3]-value[0]))
        require(slack>=-2.e-10 and gap<1.e-12,"stress")
        diag.append(dict(**stats,stress=stress,slack=slack,source=gap,
                         bounds=dict(zip(names,bounds.min(1).tolist(),strict=True))))
        print(i,stats["q24"],stats["hard"],stats["upper"],stress,round(time.monotonic()-begin,2),flush=True)
    return orders,diag


def run(root):
    start=time.monotonic()
    dest=Path("splice-orders.json")
    require(not dest.exists(),"new")
    names=("SPLICE.md","splice.py","splice_bank.py","splice_math.py","filtration.py","filtration_math.py",
           "filtration_lp.py","tariff-plans.json","demand_plans.py","optional_motion.py","tree_policy.py",
           "grid_stream.py","demand-training.json","motion-training.json")
    sources={k:digest(k)for k in names}
    code,train,states=prepare()
    s,y,e,_,a,b,c,err=bank(code,train,states,train)
    g=groups(root)
    orders,checks=solve(s,y,g,a,b,c)
    require(all(digest(k)==v for k,v in sources.items()),"stable")
    with dest.open("x")as f:
        json.dump(dict(sources=sources,records=len(train),codes=s.codes,orders={k:encode(u)for k,u in orders.items()},
                       checks=checks,error=err,seconds=time.monotonic()-start),f,indent=2,sort_keys=True,allow_nan=False)
        print(file=f)


if __name__=="__main__":
    run(Path(os.environ["GRID_ROOT"]))
