from pathlib import Path
import csv,sys,json,hashlib
import numpy as np
p=Path(__file__).resolve().parent
sys.path.insert(0,str(p.parent/'window'))
from policy import stream
def features(a):return np.stack([a[k]for k in 'gap highest second length distinct known len1'.split()],axis=1)
def model(key):
    z=np.load(p.parent/'rank'/(key+'.npz'));return z['nodes'],z['roots']
def predict(weights,x):
    nodes,roots=weights
    a=np.ascontiguousarray(x,dtype='<f4').view('<u4')
    assert a.max()<2**31
    n=len(a);out=np.zeros(n,dtype=np.int64);row=np.arange(n)
    for root in roots:
        pos=np.full(n,root)
        while True:
            r=row[nodes[pos,0]>=0]
            if len(r)==0:break
            f,lim,left,right,_=nodes[pos[r]].T
            pos[r]=np.where(a[r,f]<=lim,left,right)
        out+=nodes[pos,4]
    return np.rint(out*(10000./(2**38*256))).astype(int)
def read(name,part='test'):return np.genfromtxt(p/(name+part+'.csv'),delimiter=',',names=True,dtype=None)
def block(scores,base,den=40,width=64,accept=None):
    acts=[]
    for out,m,g in stream(zip(scores,base),width,den,accept):acts.extend(out)
    return np.array(acts,dtype=int)
def top(s,n):
    take=np.zeros(len(s),int);take[np.argsort(-s,kind='stable')[:n]]=1
    return take
def compare(gains,groups):
    # Cluster bootstrap for a per-question contrast. Jointly resample numerator and denominator.
    m=np.bincount(groups);mass=np.bincount(groups,weights=gains)
    s=np.random.default_rng(121315).integers(0,len(m),(10000,len(m)))
    a=mass[s].sum(1)/m[s].sum(1)
    return [round(x*100,5)for x in np.percentile(a,[2.5,97.5])]+[int(mass.min()),int(mass.max())]
def routes(x):
    base=(x[:,0]<=52698).astype(int);n=len(base);k=sum(base)
    a={'gap':base,'cheap':np.zeros(n,int),'paid':np.ones(n,int),'random':top(np.random.default_rng(913).random(n),k)}
    for name in ['same','pool']:
        s=predict(model(name),x);a[name]=block(s,base);a[name+'free']=block(s,base,0);a[name+'full']=top(s,k)
    assert all(y.sum()==k for method,y in a.items()if method not in ('cheap','paid'))
    return a
def score(name,a,plans):
    ref=plans['same'];hits=lambda r:np.where(r,a['paid'],a['cheap'])
    for k,y in plans.items():
        h=hits(y);delta=hits(ref)-h
        yield [name,k,len(a),len(set(a['group'])),int(y.sum()),int(h.sum()),int(len(y)-sum(h)),round(sum(h)-.02*sum(y),3),sum(y!=ref),sum(delta),*compare(delta,a['group']),hashlib.sha256(bytes(map(int,y))).hexdigest()]
if __name__=='__main__':
    with (p/'scores.csv').open('w')as f:
        w=csv.writer(f,lineterminator='\n');w.writerow('task method n groups buys hit failed net changed_vs_same same_minus_method lower_pp upper_pp worst_group best_group sha'.split())
        for key in ['wiki','ins','code']:
            a=read(key);plans=routes(features(a))
            for row in score(key,a,plans):
                if row[1]in ('gap','same','pool','cheap','paid'):print(*row[:-1],flush=True)
                w.writerow(row)
