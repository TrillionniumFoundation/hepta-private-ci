"""Reconstruct old Q24 sensor weights and typed task fields from a physical projection."""
from pathlib import Path
import sys,json
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from geometry import D,E,h,Layout
from logic import order,decode,RESIDUAL,LIMITS,AUG
from confluence_budget.budget import Budget,base
from confluence.reader import Readout
from selective_edit import gate as G
def need(v):
    if not v:raise ValueError('unrecognized weight field')
class Restored:
    def __init__(self,key,raw):
        meta=json.loads((D/'FIELDS.json').read_bytes())[key]
        need(type(raw)==bytes and h(raw)==meta['image'])
        layout=Layout(key)
        flat=np.frombuffer(raw,'u1').reshape(layout.I,28)[order(layout)].ravel()
        need(h(flat.tobytes())==meta['logical'] and h(flat[:61440*28].tobytes())==meta['shared'])
        flat.flags.writeable=False
        count=24*1024*28
        t=flat[:count].reshape(24,1024,28)
        need(h(t.tobytes())==AUG)
        sensor=Budget(t)
        prior=json.loads((E/'confluence/CHILD.json').read_bytes())['metadata']['target']
        self.earlier=Readout(base(t).tobytes(),prior)
        self.tau=sensor.tau
        self.rows=[]
        self.digest=meta['image']
        for k,(a,r,y) in zip(RESIDUAL,sensor.keys,strict=True):
            s=a.size*k
            v=decode(flat[count:count+s].reshape(-1,k))
            count+=s
            delta=np.where(v>=2**(k-1),v-2**k,v).reshape(a.shape)
            need((abs(delta)<=r).all())
            w=np.frombuffer((a+delta).astype('<i4').tobytes(),'<i4').reshape(a.shape)
            self.rows.append((w,y))
        need(count==t.size+LIMITS[0])
        self.units=flat[count:count+LIMITS[1]].reshape(4,17,17,8)
        count+=LIMITS[1]
        self.controller=flat[count:count+LIMITS[2]].reshape(4096,28)
        count+=LIMITS[2]
        need(not flat[count:61440*28].any())
        self.archive=flat[61440*28:]
    @classmethod
    def read(cls,folder,key):return cls(key,(Path(folder)/('read'+key+'.u8')).read_bytes())
    def classify(self,x,augment=True):
        need(x.ndim==3 and x.shape[0]==3 and x.shape[2]==384 and 0<x.shape[1]<=128)
        p=[G.scores(v,w[:40],y[:40]) for v,(w,y) in zip(x,self.rows,strict=True)]
        if not augment:return G.agree([G.high(u) for u in p])
        q=[G.scores(v,w,y) for v,(w,y) in zip(x,self.rows,strict=True)]
        return G.fuse(p,q,list(self.tau))['selective']
def audit(model,codes,labels):
    from seed.sense import Digit
    target=Digit()
    ref=json.loads((E/'confluence_sense/RESULTS.json').read_bytes())
    need(model.tau==tuple(target.tau))
    counts={};total=0
    for k,modal in enumerate(('pen','optical','voice')):
        x=codes[k]
        y=labels[k]
        need(h(x.tobytes())==ref['inputs']['q24'][k])
        a,b=model.rows[k];w,c=target.rows[k]
        need(a.tobytes()==w.tobytes() and np.array_equal(b,c))
        rows={}
        for name,n in [('parent',40),('augmented',len(w))]:
            s=G.scores(x,a[:n],b[:n])
            need(np.array_equal(s,G.scores(x,w[:n],c[:n])))
            ix=G.high(s)
            m=dict(correct=int((ix==y).sum()),wrong=int(((ix>=0)&(ix!=y)).sum()),refused=int((ix<0).sum()))
            need(m==ref['real'][modal][name]['original'])
            rows[name]=dict(scores=h(s.astype('<i8').tobytes()),**m)
        total+=w.size
        counts[modal]=dict(keys=len(a),parameters=h(a.tobytes()),cases=len(x),results=rows)
    return dict(coefficients=total,labels=sum(len(w) for w,c in model.rows),fields=counts,thresholds=list(model.tau),
             controller=h(model.controller.tobytes()),units=h(model.units.tobytes()),earlier=model.earlier.digest)
def main(work,cache,make=None):
    if make:
        sys.path.insert(0,str(E/'confluence_sense'))
        from fixtures import real
        codes,labels,_=real(*make)
        cache.mkdir(exist_ok=False)
        for i in range(3):np.savez(cache/f'cache{i}.npz',x=codes[i],y=labels[i])
    else:
        codes=[];labels=[]
        for i in range(3):
            with np.load(cache/f'cache{i}.npz',allow_pickle=False) as data:
                codes.append(data['x']);labels.append(data['y'])
    models={k:Restored.read(work/'joint',k) for k in ('05','10')}
    a,b=[audit(m,codes,labels) for m in models.values()]
    assert a==b
    print(json.dumps(dict(agreement=a,digests={k:v.digest for k,v in models.items()}),indent=1,sort_keys=True))
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    work,cache,*files=map(Path,sys.argv[1:])
    main(work,cache,files)
