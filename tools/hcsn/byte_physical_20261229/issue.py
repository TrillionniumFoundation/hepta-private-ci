"""Per-byte causal experts. Only the current and past prefix are accessible at issue time."""
from collections import defaultdict,Counter
from pathlib import Path
import json,tempfile,zipfile,sys
import numpy as np
from ..byte_panel_20261229.panel import Core,Q,source,reference,static,need,fingerprint
from ..standalone_20261228.hcsn import encode

DOC=Path(__file__).resolve().parents[3]/'research/hcsn_byte_physical_20261229'
PLAN='59ca9a7dbd88df67f3ae46d03a6071c5d72035dd75bc547f4d01e426a1d6d549'
LOCK='1f77d60835dacca0e49c084622b268cd9ac68745bcf0684f2f937ea9860fe731'
METHODS=['order2','order6','event','local','equal','bayes','share','instant','dual']
META='SEAL.json'

def lock():
    need(fingerprint((DOC/'PLAN.md').read_bytes())==PLAN and
         fingerprint((DOC/'LOCK.json').read_bytes())==LOCK,'plan')
    return json.loads((DOC/'LOCK.json').read_bytes())

def dump(p,data):
    with p.open('x') as out:
        out.write(json.dumps(data,sort_keys=True,indent=2,allow_nan=False)+'\n')

def softmax(x):
    q=np.exp(x-x.max(axis=-1,keepdims=True))
    return q/q.sum(axis=-1,keepdims=True)

def segments(archive):
    meta=lock()
    need(archive.stat().st_size==meta['byte_count'] and fingerprint(archive.read_bytes())==meta['sha256'],'archive')
    with zipfile.ZipFile(archive) as z:
        for row in meta['books']:
            text=z.read(row['path'])
            need(len(text)==row['bytes'] and fingerprint(text)==row['sha256'],'bytes')
            merged=sorted(row['event']+row['physical'])
            need(len(merged)==52 and merged[-1]+385<=len(text) and
                 all(v-u>=385 for u,v in zip(merged,merged[1:])),'overlap')
            for i in row['physical']:yield text[i:i+385]

class Experts:
    def __init__(self,tab,core):
        self.tab=tab
        self.hia=core
        self.rows=defaultdict(dict)
        self.local=defaultdict(Counter)
        self.ctx=b''
        self.t=-1
    def accept(self,x):
        self.t+=1
        for k in range(len(self.ctx)+1):
            key=self.ctx[len(self.ctx)-k:]
            self.local[key][x]+=1
            if k<2:continue
            d=self.rows[key]
            t,p=d.get(x,(self.t,Q))
            d[x]=(self.t,self.hia.apply(p,self.t-t,1))
        self.ctx=(self.ctx+bytes((x,)))[-6:]
    def issue(self):
        # Freeze all dynamic pseudo-counts before the next observation.
        ctx=self.ctx
        mass={}
        alpha=Q
        for k in range(len(ctx),1,-1):
            d=self.rows.get(ctx[-k:])
            if d:
                alpha=Q*(2**(6-k))
                mass={w:self.hia.apply(p,self.t-t,0)//(2*Q) for w,(t,p) in d.items()}
                break
        lr=[self.local.get(ctx[len(ctx)-k:]) for k in range(len(ctx)+1)]
        local=[(dict(c),len(c),sum(c.values())+len(c)) for c in lr if c]
        table=self.tab
        denom=alpha+sum(mass.values())
        def observe(y):
            p=static(table,ctx[-2:],y)
            high=static(table,ctx,y)
            event=(alpha*high+mass.get(y,0))/denom
            q=p
            for row,t,n in local:q=(row.get(y,0)+t*q)/n
            return np.asarray([p,high,event,q])
        return observe

def credit(p):
    # All offsets within a frame are causal. w[j] is still independent of p[j].
    n=len(p)
    r=np.zeros((n,4))
    ll=np.log(p)
    r[1:]=np.clip((ll-ll.mean(1,keepdims=True))[:-1]*.5,-1.,1.)
    q=np.zeros_like(p)
    q[0]=.25
    slow=r.copy()
    fast=r.copy()
    for j in range(1,n):
        a=q[j-1]*p[j-1]
        q[j]=(31/32)*(a/a.sum())+1/128
        slow[j]=.875*slow[j-1]+.125*r[j]
        fast[j]=.5*fast[j-1]+.5*r[j]
    logits=np.log(q)
    x=np.zeros((n,16),dtype='<f4')
    x[:,:4]=r
    x[:,4:8]=logits/8
    bayes=softmax(np.vstack([np.zeros(4),ll.cumsum(0)[:-1]]))
    vectors=[np.full_like(p,.25),bayes,q,softmax(logits+.25*r),softmax(logits+.125*(slow+fast))]
    cheap=np.column_stack([p,*[(v*p).sum(1) for v in vectors]])
    return encode(x),cheap

def trial(tab,core,seq,check_mass=False):
    policy=Experts(tab,core)
    p=[]
    for j in range(len(seq)-1):
        policy.accept(seq[j])
        query=policy.issue()
        if check_mass and j in (0,17,63,191,255,383):
            need(np.max(abs(np.stack([query(y) for y in range(256)]).sum(0)-1))<1.e-12,'mass')
        p.append(query(seq[j+1]))
    x,c=credit(np.stack(p))
    need(np.isfinite(x).all() and abs(x).max()<=1 and (c>0).all() and (c<=1).all(),'domain')
    return x,c

def run(base,archive,out):
    out.mkdir(exist_ok=False)
    chapters=source(base,11)[:8]
    tab=reference(chapters)
    batch=[]
    matches=0
    with tempfile.TemporaryDirectory() as d:
        core=Core(d,out/'q24.bin')
        for i,seq in enumerate(segments(archive)):
            matches+=int(any(seq in s for s in chapters))
            x,c=trial(tab,core,seq,True)
            j=(63,127,191,255)[i%4]
            alt=seq[:j+1]+bytes(255-k for k in seq[j+1:])
            x2,c2=trial(tab,core,alt,False)
            need(np.array_equal(x[:j+1],x2[:j+1]) and np.array_equal(c[:j],c2[:j]),'future')
            batch.append((x,c))
    data={k:np.stack(a) for k,a in zip(('frame','prob'),zip(*batch))}
    need(data['frame'].shape==(64,384,32) and data['prob'].shape==(64,384,len(METHODS)),'layout')
    pins={}
    for name,v in data.items():
        path=out/(name+'.npy')
        np.save(path,v,allow_pickle=False)
        pins[name]=fingerprint(path.read_bytes())
    r=dict(plan=PLAN,lock=LOCK,arrays=pins,exact_matches=matches,items=64,steps=384,
           normalization_checks=384,prefix_comparisons=64,hits_including_checks=core.n,
           hia=core.receipt,historical_keys=len(tab),time_table=core.weights,methods=METHODS)
    dump(out/META,r)
    print(json.dumps(r,sort_keys=True))

def load(out):
    seal=json.loads((out/META).read_bytes())
    need(seal['plan']==PLAN and seal['lock']==LOCK and seal['methods']==METHODS,'binding')
    def value(name):
        f=out/(name+'.npy')
        need(fingerprint(f.read_bytes())==seal['arrays'][name],'data')
        return np.load(f,allow_pickle=False)
    return value('frame'),value('prob')

if __name__=='__main__':
    run(*map(Path,sys.argv[1:]))
