"""Separate coherent output, sensor and policy. All actions selected before receiving labels."""
import math
from itertools import product
import numpy as np
from window_control import SETS,FEE,require
from action_metrics import weights

HIST=tuple((sum(1<<i for i in sub),s) for sub in SETS
           for s in range(16) if not s&~sum(1<<i for i in sub))
INDEX={h:i for i,h in enumerate(HIST)}
MASK=np.array([m for m,s in HIST])
VALUE=np.array([s for m,s in HIST])
# None is stop. The two follow-up entries are selected by the observable first answer.
FIXED=[(None,None,None)]
FIXED.extend((i,None,None) for i in range(4))
FIXED.extend((i,j,j) for i,j in SETS[5:])
PLANS=FIXED.copy()
for i in range(4):
    remain=[None,*[j for j in range(4) if j!=i]]
    for a,b in product(remain,repeat=2):
        if (i,a,b) not in PLANS:
            PLANS.append((i,a,b))
require(len(PLANS)==65 and len(FIXED)==11,'plan count')


def attributes(video,audio,text):
    require(video.shape[1:]==(5,224,224,3) and audio.shape==(len(video),16000),'input')
    visual=video.astype(np.int16)
    time=np.abs(np.diff(visual,axis=1)).sum((1,2,3,4))
    image=visual[:,2].sum((1,2,3))
    sound=np.square(audio.astype(float)).sum(1)
    return np.stack([np.array([len(t.encode()) for t in text]),image,sound,time],-1)


class World:
    def __init__(self,bits,labels):
        require(np.array_equal(bits,bits.astype(bool)) and bits.shape==(*labels.shape,4),'signals')
        self.bits=bits
        self.id=bits@(1<<np.arange(4))
        self.same=labels[:,:,None]==labels[:,None,:]
        self.n,self.k=labels.shape
        self.gain=self.same/8+np.eye(self.k)[None]*.875
        self.compatible=(self.id[:,None,:]&MASK[None,:,None])==VALUE[None,:,None]
        self.i=np.arange(self.n)[:,None]
        self.z=np.arange(self.k)[None,:]
        self.shape=(self.n,self.k)

    def history(self,plan):
        i,a,b=plan
        if i is None:
            return np.zeros(self.shape,int),np.full(self.shape,33)
        bit=self.bits[:,:,i].astype(bool)
        fee=40+FEE[i]
        out=np.empty(self.shape,int)
        price=np.empty(self.shape,int)
        for x,j in enumerate((a,b)):
            mask=(1<<i)+(0 if j is None else (1<<j))
            table=np.array([INDEX[mask,r&mask] for r in range(16)])
            use=bit==x
            out[use]=table[self.id[use]]
            price[use]=fee+(1 if j is None else FEE[j])
        return out,price

    def freeze(self,p,neutral=False):
        require(p.shape==self.shape and p.min()>0 and abs(p.sum(1)-1).max()<1e-12,'prior')
        loss=-self.gain if neutral else np.exp(-self.gain)
        score=(self.compatible*p[:,None,:])@loss
        choose=score.argmin(-1)
        done=[]
        for plan in PLANS:
            h,price=self.history(plan)
            reply=choose[self.i,h]
            pay=loss[self.i,self.z,reply]
            total=pay+price/256 if neutral else pay*np.exp(price/256)
            done.append((total*p).sum(-1))
        cost=np.stack(done,-1)
        return choose,cost

    def act(self,decision,decoder,row,read):
        i,a,b=PLANS[int(decision)]
        if i is None:
            return int(decoder[row,0]),33,0
        x=read(i)
        require(x in (0,1),'reader')
        j=[a,b][x]
        fee=40+FEE[i]
        mask=1<<i
        s=x<<i
        if j is not None:
            require(j!=i and fee+FEE[j]<=64,'budget')
            y=read(j)
            require(y in (0,1),'answer')
            mask|=1<<j
            s|=y<<j
            fee+=FEE[j]
        else:
            fee+=1
        return int(decoder[row,INDEX[mask,s]]),fee,mask

    def report(self,p,target,group,subset):
        choose,cost=self.freeze(p)
        other,ncost=self.freeze(p,True)
        preset=cost[:,:len(FIXED)].argmin(1)
        root=cost.argmin(1)
        require(np.all(cost.min(1)<=cost[:,:len(FIXED)].min(1)+1e-13),'order')
        plans=dict(stop=(np.zeros_like(root),choose),preset=(preset,choose),
                   feedback=(root,choose),neutral=(ncost.argmin(1),other))
        sets={'all':weights(group)}
        if subset.any():
            sets['nontrivial']=weights(group,subset)
        report={}
        for name,(route,dec) in plans.items():
            choice=[]
            for row in range(self.n):
                seen=set()
                def reader(m):
                    require(m not in seen and len(seen)<2,'observability')
                    seen.add(m)
                    return int(self.bits[row,target[row],m])
                item=self.act(route[row],dec,row,reader)
                require(len(seen)==item[2].bit_count(),'reads')
                choice.append(item)
            key,price,mask=np.array(choice).T
            g=self.gain[self.i.ravel(),target,key]
            ce=np.exp(price/256-g)
            counts=np.array([m.bit_count() for m in mask])
            report[name]={}
            for k,w in sets.items():
                report[name][k]=dict(ce=-math.log(w@ce),price=float(w@price),joint=float(w@(key==target)),
                    caption=float(w@self.same[self.i.ravel(),target,key]),
                    purchases=[float(w@(counts==i)) for i in range(3)],
                    route_contingent=float(w@np.array([PLANS[j][1]!=PLANS[j][2] for j in route])))
        w=sets['all']
        return dict(scores=report,nll=float(-w@np.log(p[self.i.ravel(),target])),
            expected={k:-math.log(w@cost[self.i.ravel(),route])
                for k,(route,_) in plans.items() if k!='neutral'})


def test():
    rng=np.random.default_rng(170)
    n,k=4,12
    static=np.ones((n,k,4),int)
    text=rng.integers(5,size=(n,k))
    group=np.array([0,0,1,2])
    w=World(static,text)
    p=rng.dirichlet(np.ones(k),n)
    results=w.report(p,np.zeros(n,dtype=int),group,group!=0)
    require(all(row['all']['price']==33 for row in results['scores'].values()),'uninformative')
    checks=0
    for neutral in (True,False):
        z=World(rng.integers(2,size=static.shape),text)
        dec,c=z.freeze(p,neutral)
        for i in range(n):
            for a in range(len(PLANS)):
                val=0.
                for t in range(k):
                    j,d,m=z.act(a,dec,i,lambda b:int(z.bits[i,t,b]))
                    h=float(text[i,j]==text[i,t])/8+.875*(j==t)-d/256
                    val+=p[i,t]*(-h if neutral else math.exp(-h))
                    checks+=1
                require(abs(val-c[i,a])<1e-13,'integral')
    print(checks,'conditional paths and uninformative sensor checked')


if __name__=='__main__':
    test()
