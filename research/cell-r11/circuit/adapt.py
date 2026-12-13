"""Compare hard and weighted decisions. All credit arrays are strictly left-shifted."""
import csv,sys,math,json,gzip
import numpy as np
from scipy.stats import t
from pathlib import Path
import online as q

def bits(window):
    n,hexstr,train,gap=window
    past=np.frombuffer(bytes.fromhex(train),dtype='u1')
    rec=np.frombuffer(bytes.fromhex(hexstr),dtype='u1')
    bases=((rec[:,None]&63)>>np.arange(6))&1
    major=np.where(bases.sum(1)==3,bases[:,5],bases.sum(1)>3)
    context=2*((rec>>6)&1)+major
    rows=[list(2*past.astype(int)-1)]
    # Inclusive label prefixes never feed the current prediction.
    y=(rec>>7).astype(int)
    signs=np.r_[2*past.astype(int)-1,np.zeros(gap,dtype=int),2*y-1]
    clocks=[]
    for p in q.PERIODS:
        phase=signs.copy()
        for k in range(p):
            z=phase[k::p]
            z[:]=np.cumsum(z)-z
        clocks.append(np.where(phase[-len(y):]==0,major,phase[-len(y):]>0))
    x=np.column_stack([bases,*clocks])
    gain=(x==y[:,None]).astype(int)
    cum=np.cumsum(gain,axis=0)-gain
    short=cum-cum[np.maximum(0,np.arange(len(y))-32)]
    matching=cum.copy()
    mass=np.arange(len(y))
    den=mass.copy()
    for c in range(4):
        z=context==c
        matching[z]+=2*(np.cumsum(gain[z],axis=0)-gain[z])
        den[z]+=2*np.arange(z.sum())
    frozen=np.broadcast_to(cum[n],cum.shape)
    S=np.stack([cum,short,matching,frozen])[:,n:]
    W=np.stack([mass,np.minimum(32,mass),den,np.full_like(mass,n)])[:,n:,None]
    assert S.min()>=0 and (S<=W).all() and W.min()>0
    return x[n:],major[n:],S/W,y[n:]

def predict(w,prior):
    x,b,s,y=bits(w)
    logits=(np.array([2,8,32])[None,:,None,None]*s[:,None,:,:]).reshape(12,len(y),16)
    alpha=np.r_[np.full(6,1/12),np.full(10,1/20)]
    sides=[]
    for sl in (slice(None),slice(0,6),slice(6,None)):
        weight=alpha[sl]*np.exp(logits[:,:,sl])
        diff=(weight*(2*x[:,sl]-1)).sum(2)
        z=np.where(np.abs(diff)<=weight.sum(2)*1e-13,b,diff>0)
        sides.append(z)
    def choose(z,v):
        weight=np.exp(8*(v-v.max()))
        value=weight@(2*z-1)
        return np.where(np.abs(value)<=weight.sum()*1e-13,b,value>0)
    top=[choose(sides[0],prior[0]),choose(sides[0],np.zeros(12)),
         choose(sides[1],prior[1]),choose(sides[2],prior[2])]
    arms=np.stack(sides)
    score=(np.stack(top)==y).mean(1)
    update=(arms==y).mean(2)
    return score,update,np.sum(top[0]!=top[1]),len(y),np.stack(top)

def report(name):
    rows=json.loads(gzip.decompress(Path(name+'.json.gz').read_bytes()))
    previous=list(csv.DictReader(open(name+'.prior.csv')))
    assert len(previous)==6*len(rows)
    extra=[k for k in previous[0] if k not in ('window','series','raw')and not k.startswith('fixed_')]
    names=['meta','reset','bases','clocks',*q.NAMES,*['old_'+k for k in extra]]
    out=[]
    change=0
    for group,sid,windows in rows:
        prior=np.zeros((3,12))
        for j,(w,base) in enumerate(zip(windows,q.policy(windows),strict=True)):
            v=previous[len(out)]
            assert int(v['window'])==j+1 and v['series']==sid
            pred,delta,changed,n,points=predict(w,prior)
            assert n==base[1]
            for i,key in enumerate(q.BASE):
                assert abs(base[3+i]/n-float(v['fixed_'+key]))<1e-12
            change+=changed
            out.append([group,sid,j+1,n,changed,*pred,*[a/n for a in base[3:]],*[float(v[k])for k in extra]])
            prior+=delta
    with open(name+'.second.csv','w')as f:
        wr=csv.writer(f,lineterminator='\n')
        wr.writerow(['cluster','series','window','n','changed',*names]);wr.writerows(out)
    vals=np.array([[np.mean([r[5:]for r in out if r[0]==g and r[2]==i],axis=0)
                    for i in range(1,7)]for g in sorted({r[0]for r in out})])
    n=len(vals)
    records=[]
    count=4*(len(names)-1)
    for j in [0,4,5,6]:
        z=vals.mean(1) if not j else vals[:,j-1]
        for i,key in enumerate(names[1:],1):
            a=z[:,0]-z[:,i]
            mean=a.mean()
            se=a.std(ddof=1)/np.sqrt(n)
            p=t.sf((mean-.001)/se,n-1) if se else float(mean<=.001)
            records.append([j,key,n,z[:,0].mean(),z[:,i].mean(),mean,mean-t.ppf(1-.05/count,n-1)*se,p,0])
    maximum=0.
    for i,row in enumerate(sorted(records,key=lambda r:r[-2])):
        maximum=min(1.,max(maximum,row[-2]*(count-i)))
        row[-1]=maximum
    with open(name+'.second.tests.csv','w')as f:
        wr=csv.writer(f,lineterminator='\n')
        wr.writerow('window comparator clusters meta reference gain lower p holm'.split());wr.writerows(records)
    print(name,change,sum(v[3]for v in out),sum(v[-1]<.05 for v in records),'of',count)
    print(sorted(zip(names,np.round(vals.mean((0,1)),6).tolist()),key=lambda r:-r[1])[:9])
    print('direct',records[0])
if __name__=='__main__':
    for name in sys.argv[1:]: report(name)
