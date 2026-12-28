"""Concave two-date control with an observable partial fill and early delivery."""
import numpy as np
from resource_opt import C,Problem,aggregate,require

STYLES=('single','preset','confirmed','cue','full')
VIEWS=('phase','plain','shock4')
RATES=(0.,.25,.5,.75)
RISKS=('fixed','neutral')


def tasks():
    for k in VIEWS:
        for j,eta in enumerate(RATES):
            for risk in RISKS:
                for mode in STYLES:
                    yield f'{k}_{j}_{risk}_{mode}',(k,eta,risk,mode)


def paths(eta):
    # final bit 1 means there is still time to purchase the prefix
    for j,d in enumerate((.5,1.)):
        for cont,p in enumerate((eta,1.-eta)):
            if p>0:
                yield j,d,cont,.5*p


class Fill(Problem):
    def __init__(self,q,w,g,view,eta,risk,mode):
        require(view in VIEWS and eta in RATES and mode in STYLES and risk in RISKS,'spec')
        self.events=list(paths(eta))
        self.view,self.mode,self.eta=view,mode,eta
        blind=view=='shock4'
        early=np.zeros_like(g) if blind else g//2
        m=len(self.events)
        self.rows=len(w)
        super().__init__(np.tile(q,(m,1,1,1)),np.concatenate([w*p for _,_,_,p in self.events]),
                         np.tile(early,m),np.tile(g,m),'feedback',16.,risk,1./16)
        self.na=1 if blind or mode=='single' else 2
        self.nb=dict(single=1,preset=self.na,confirmed=2*self.na,cue=4,full=8)[mode]
        size=self.d=4*(self.na+self.nb)
        self.lower=np.zeros(size)
        self.upper=np.ones(size)
        eye=np.eye(size)
        self.late={}
        self.early={}
        A,B=[],[]
        for group in range(4):
            i=0 if self.na==1 else group//2
            a=eye[4*i:4*i+4]
            self.early[group]=a
            for j,d in enumerate((.5,1.)):
                u=dict(single=0,preset=i,confirmed=i*2+j,cue=group,full=group*2+j)[mode]
                b=eye[4*(self.na+u):4*(self.na+u+1)]
                self.late[group,j]=b
                both=d*a+b
                A.extend([*both,C@both])
                B.extend([1.]*4+[15.])
        self.A,self.B=map(np.array,(A,B))
        self.charge=np.repeat([a for _,_,a,_ in self.events],len(w))
        self.confirm=np.repeat([j for j,_,_,_ in self.events],len(w))
        self.frac=np.repeat([d for _,d,_,_ in self.events],len(w))
        self.proposal=np.stack([self.early[k] for k in self.last])
        self.map=np.stack([self.proposal*self.frac[:,None,None],
            np.stack([self.late[k,j]*p for k,j,p in zip(self.last,self.confirm,self.charge,strict=True)])],2)
        self.cost=C@self.map.sum(2)
        require(self.cost.shape==(self.n,self.d) and abs(self.w.sum()-1.)<1.e-12,'origins')

    def aggregate(self,u):
        return aggregate(u-self.charge/256.,self.w,self.risks[0])

    def assess(self,x,y=None):
        v,w,d,q,g,net=super().assess(x,y)
        return v,w,d,q,g,net-self.charge/256.

    def extract(self,x):
        require((self.A@x<=self.B+1.e-10).all() and x.min()>=0.,'resource')
        a,b=np.moveaxis(self.map@x,2,0)
        return a,b

    def wrong_fill(self,x):
        a,b=self.extract(x)
        alt=np.stack([self.late[k,1-j]@x*p for k,j,p in
                   zip(self.last,self.confirm,self.charge,strict=True)])
        bad=((a+alt).max(1)>1.+1.e-10)|((a+alt)@C+self.charge>16.+1.e-10)
        return dict(inadmissible=int(bad.sum()),probability=float(self.w@bad),
                    changed=int((np.max(abs(alt-b),axis=1)>1.e-8).sum()),
                    maximum=float(abs(alt-b).max()))


def account(task,a,b):
    require(a.min()>=0 and b.min()>=0 and np.max(a+b)<=1+1.e-10 and
            np.all(b[task.charge==0]==0),'amounts')
    debit=(a+b)@C
    use=debit+task.charge
    require(use.max()<=16+1.e-10,'hard cap')
    z=np.stack([a,b,np.ones_like(b)],2)
    q=1.-np.einsum('nki,nkij,nkj->nk',z,task.q,z)
    charge=task.charge+debit/16
    y=q.mean(1)/2+q.min(1)/2-charge/256
    w=task.w
    ce=float(aggregate(y,w,1.)[0])
    return dict(ce=ce,mean=float(w@y),quality=(w@q).tolist(),price=float(w@charge),
                early=float(w@a@C),requested=float(w@(a/task.frac[:,None])@C),
                late=float(w@b@C),average=float(w@use),peak=float(use.max())),y


def fit(root,receipt,dest,report):
    import json,time
    from stop_price import digest,write
    start=time.perf_counter()
    require(digest(root/'training.npz')==json.loads(receipt.read_bytes())['training'],'panel')
    dest.mkdir(mode=0o700)
    rows={}
    with np.load(root/'training.npz',allow_pickle=False) as d:
        for name,(view,eta,risk,mode) in tasks():
            task=Fill(d['q'],d['w'],d[view],view,eta,risk,mode)
            x,solver=task.fit()
            r,u=account(task,*task.extract(x))
            require(abs(r['ce' if risk=='fixed' else 'mean']-solver['value'])<1.e-11,'value')
            path=dest/(name+'.npy')
            with path.open('xb') as stream:
                np.save(stream,x,allow_pickle=False)
            rows[name]=dict(file=digest(path),solver=solver,train=r,
                            wrong=task.wrong_fill(x))
            print(name,r['ce'],solver['gap'],round(time.perf_counter()-start,2),flush=True)
    write(report,dict(source=digest(receipt),models=rows,elapsed=time.perf_counter()-start))
