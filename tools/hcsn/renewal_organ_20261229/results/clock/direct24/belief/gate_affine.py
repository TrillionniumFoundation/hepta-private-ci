"""Explore bounded decisions using only the two hypotheses selected by TRAIN."""
from pathlib import Path
import gzip,json,hashlib
import numpy as np
from r2_assign import m,open_fields,save,sha,draw,initial,trace,need,families

def two(x):
    u=np.ones((len(x),2))
    v=u.copy()
    p=np.array([.6,.75])
    h=np.array([0.,.1])
    for j in range(x.shape[1]):
        y=np.where(x[:,j,None]>0,p,1.-p)
        u,v=y*((1-h)*u+h*v),(1-y)*((1-h)*v+h*u)
    need(min(u.min(),v.min())>1e-250,'episode')
    return (u-v)/(u+v).sum(1,keepdims=True)
def apply(parent,full,rep,design,obs):
    w=full['runs'][rep][1]['witness']['field']
    a=np.asarray(w,'<f4')
    v=a[1].astype(float)-a[0].astype(float)
    return m.score(parent['prior_'+rep],design), design@v[:24]+obs@v[24:]
def run(d,src,data,book):
    root=open_fields(src)
    rows=[json.loads(s)for s in gzip.decompress((data/'TRAIN_EPISODES.jsonl.gz').read_bytes()).splitlines()]
    x=np.array([[1 if v=='+'else -1 for v in r['observations']]for r in rows],dtype='i1')
    b=two(x)
    y=np.array([r['label']for r in rows])
    s=np.array([r['kind']=='static'for r in rows])
    live=np.array([r['seed']in (12010000,12010004,12010007,12010010) for r in rows])
    full=json.loads(book.read_bytes())
    for k in ('hcsn','ewma'):
        old,new=apply(root,full,k,np.array([r['features'][k]for r in rows]),b)
        print(k,'anchors',np.round(np.c_[old[live],new[live],b[live],b[live].sum(1)],6))
        protected=(~s)|((old>0)==(y>0))
        print('weak',abs(old[protected]).min(),min(abs(new[protected])))
    state,decays=initial()
    rng=np.random.default_rng(683198433755)
    record={}
    for law in families:
        v=[]
        for j in range(16):
            x,y=draw(rng,4096,law)
            z,t=trace(x,state,decays)
            b=two(x)
            prior,pair=apply(root,full,'hcsn',m.features(z),b)
            ep,ec=apply(root,full,'ewma',m.features(t),b)
            c=x[:,:48].sum(1)
            g=(x[:,1:48]!=x[:,:47]).sum(1)
            v.append(np.c_[y,prior,pair,b,ep,ec,c,g])
        y,oh,nh,a,b,oe,ne,c,g=np.concatenate(v).T
        result={}
        for tag,old,new in [('hcsn',oh,nh),('ewma',oe,ne)]:
            prev=(old>0)==(y>0)
            vals={}
            for cut in (.775,.8,.825):
                # The stage evaluates candidate gates before a separate audit of all 354 constraints.
                narrow=(abs(a)>.60)&(abs(new)<.025)
                high=abs(a+b)>cut
                for name,test in [('linear',abs(a)>39/64+8*abs(new)),
                    ('tight', (abs(a)>39/64+8*abs(new))&(abs(new)<1/32)),
                    ('old', (abs(a)>39/64+8*abs(new))&(abs(old)>1/8)),
                    ('margin',(abs(a)>39/64+8*abs(new))&(abs(old)>1/8)&(abs(new)<1/32))]:
                    vote=np.where(high|test,new,old)
                    hit=(vote>0)==(y>0)
                    vals[str(cut)+'_'+name]=[float(hit.mean()-prev.mean()),float((prev&~hit).sum()/prev.sum())]
            result[tag]=vals
        record[law.name]=result
    save(d,'gate_affine.json',record)
