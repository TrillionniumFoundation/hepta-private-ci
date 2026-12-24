"""Solve all observable stopping patterns. Do not reveal a cue on stopped paths."""
import hashlib
import json
import time
from pathlib import Path
import numpy as np

from resource_opt import require,aggregate,Problem
from downside import Driver,weight,verify_native

RISKS=('fixed','neutral','constant','forward')
MODES=('single','preset','feedback')
FEES=(0,1,4)
CAP=16
PRICE=1./16


def patterns(mode):
    return (0,3) if mode=='single' else (0,1,2,3)


def flags(code):
    require(code in range(4),'pattern')
    return np.array([code&1,code>>1])


class Paid(Problem):
    def __init__(self,q,w,f,g,mode,fee,risk,code):
        require(code in patterns(mode) and fee in FEES and risk in RISKS,'study parameters')
        super().__init__(q,w,f,g,mode,CAP,'fixed',PRICE)
        self.mode=mode
        self.risk=risk
        self.mask=flags(code)
        self.fees=fee*self.mask[self.first]
        self.audit=None
        self.expose=False
        n,m={'single':(1,1),'preset':(2,1),'feedback':(2,2)}[mode]
        active=np.repeat(self.mask[:n],m)
        self.B[4::5]-=active*fee
        self.upper[n*4:]=np.repeat(active,4)
        self.groups=[]
        if risk in ('constant','forward'):
            for j in range(2):
                z=np.flatnonzero(f==j)
                if not len(z):
                    continue
                mass=w[z].sum()
                leaves=[]
                for k in range(2):
                    idx=np.flatnonzero((g==2*j+k)&(f==j))
                    if len(idx):
                        p=w[idx].sum()
                        leaves.append((k,idx,p,Driver(w[idx]/p)))
                require(sum(len(t[1]) for t in leaves)==len(z),'timing')
                branch=Driver([t[2]/mass for t in leaves])
                self.groups.append((j,z,mass,Driver(w[z]/mass),leaves,branch))
            self.start=Driver([t[2] for t in self.groups])

    def aggregate(self,gross):
        net=gross-self.fees/256.
        if self.risk in ('fixed','neutral'):
            return aggregate(net,self.w,float(self.risk=='fixed'))
        values=[]
        grads=np.empty_like(net)
        for j,z,_,law,leaves,branch in self.groups:
            p=(.5+j)/2.
            lam=weight(p,self.risk)
            if self.mask[j] or self.expose:
                after=[]
                for k,idx,_,leaf in leaves:
                    v,grads[idx]=leaf.solve(net[idx],weight((p+k)/2,self.risk),self.audit)
                    after.append(v)
                u,g=branch.solve(np.asarray(after),lam,self.audit)
                for b,(_,idx,_,_) in zip(g,leaves,strict=True):
                    grads[idx]*=b
            else:
                # No second event, no preference update, no conditioning on its signal.
                u,grads[z]=law.solve(net[z],lam,self.audit)
            values.append(u)
        root,d=self.start.solve(np.array(values),weight(.5,self.risk),self.audit)
        for a,(_,z,*_) in zip(d,self.groups,strict=True):
            grads[z]*=a
        require(grads.min()>=-1e-14 and abs(grads.sum()-1)<1e-11,'marginal')
        return root,grads

    def assess(self,x,y=None):
        v,w,d,q,g,u=super().assess(x,y)
        return v,w,d,q,g,u-self.fees/256.

    def measure(self,x,audit=None):
        require(x.min()>=0 and (x<=self.upper+1e-12).all() and (self.A@x<=self.B+1e-11).all(),
                'feasible policy')
        self.audit=audit
        v,_,_,q,_,net=self.assess(x)
        self.audit=None
        self.expose=True
        try:
            counter=self.assess(x)[0]
        finally:
            self.expose=False
        used=self.cost@x
        exact=q.sum(1)/8+q.min(1)/2-(self.fees+self.price*used)/256.
        require(np.max(used+self.fees)<=CAP+1e-10 and np.max(abs(exact-net))<1e-13,'net')
        p=self.mask[self.first]
        return dict(value=float(v),ce=float(aggregate(net,self.w,1.)[0]),
            mean=float(self.w@net),expected_resource=float(self.w@(used+self.fees)),
            max_resource=float(np.max(used+self.fees)),paid=float(self.w@p),
            billed=float(self.w@(self.fees+self.price*used)),reveal_only=float(counter-v),
            quality=(self.w@q).tolist()),net


def settings():
    for view in ('plain','phase','joined'):
        for risk in RISKS:
            for fee in FEES:
                for mode in MODES:
                    yield f'{view}_{risk}_{fee}_{mode}',(view,risk,fee,mode)


def solve(q,w,f,g,mode,fee,risk,audit):
    records={}
    rules={}
    for code in patterns(mode):
        task=Paid(q,w,f,g,mode,fee,risk,code)
        x,d=task.fit()
        summary,_=task.measure(x,audit)
        require(abs(summary['value']-d['value'])<1e-10,'accounting')
        records[code]=dict(**summary,gap=d['gap'],iterations=d['steps'])
        rules[code]=x
    pick=max(records,key=lambda j:records[j]['value'])
    gap=max(t['value']+t['gap'] for t in records.values())-records[pick]['value']
    return rules,dict(selected=pick,gap=float(gap),options=records)


def train(root,receipt,exe,build,dest,report):
    # This stage consumes only frozen sufficient statistics.
    def digest(path):
        return hashlib.sha256(path.read_bytes()).hexdigest()
    def write(path,record):
        with path.open('x') as f:
            print(json.dumps(record,sort_keys=True,indent=2,allow_nan=False),file=f)
    start=time.perf_counter()
    item=json.loads(receipt.read_bytes())
    require(digest(root/'training.npz')==item['training'] and
            digest(root/'gates.json')==item['gates'],'training receipt')
    data=np.load(root/'training.npz',allow_pickle=False)
    _,ids,counts=np.unique(data['person'],return_inverse=True,return_counts=True)
    w=1./(len(counts)*counts[ids])
    require(len(counts)==7 and len(w)==29,'subjects')
    dest.mkdir(mode=0o700)
    results={}
    audit=[]
    for key,(view,risk,fee,mode) in settings():
        sol,r=solve(data['q'],w,data[view+'_f'],data[view+'_g'],mode,fee,risk,audit)
        file=dest/(key+'.npz')
        with file.open('xb') as stream:
            np.savez(stream,**{str(k):x for k,x in sol.items()})
        results[key]=dict(**r,file=digest(file))
        if len(results)%9==0:
            print(len(results),round(time.perf_counter()-start,3),max(t['gap'] for t in results.values()),
                flush=True)
    native=verify_native(exe,build,audit)
    write(report,dict(source=digest(receipt),native=native,build=digest(build),models=results,
          elapsed=time.perf_counter()-start))


if __name__=='__main__':
    import sys
    train(*(Path(x) for x in sys.argv[1:]))
