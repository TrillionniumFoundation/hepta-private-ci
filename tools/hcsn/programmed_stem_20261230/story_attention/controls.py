"""Shared frozen definitions, direct tables and explicit active-plane HCSN inference."""
import json, sys
from pathlib import Path
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from model import sha,need,addr,ids,DT,IN,SLOTS,BITS,R,SOURCE,WORDS
def pins():
    listing=json.loads((D/'PINS.json').read_bytes())
    for name,goal in listing.items():
        need(sha((D.parent/name).read_bytes())==goal)
    return len(listing)
pins()
sys.path.insert(0,str(D.parent/'story_tier'))
import read as tier
from write import planes,bank
N=11
T=128
P=23
def events():
    a,b=bank.events(N)
    return np.stack((a[SLOTS//T],b[SLOTS%T]),axis=1).astype(DT)

class Table:
    def __init__(self,labels):
        self.t=labels.reshape(R,23).copy()
        need(self.t.dtype==np.int8)
    def forward(self,x):
        return self.t[addr(x)].astype(DT)

class Packed:
    def __init__(self,labels):
        self.role=labels[:,:,:5].argmax(2).astype(np.uint8)
        self.word=[]
        for j,k,l in [(5,10,20),(10,15,20),(15,23,100)]:
            v=labels[:10,:l,j:k]
            self.word.append(((v>0)@(1<<np.arange(k-j))).astype(np.uint8))
    def forward(self,x):
        i,j=ids(x)
        out=np.zeros((len(i),23),dtype=DT)
        out[:,:5]=-1
        out[np.arange(len(i)),self.role[i,j]]=1
        for data,(a,b) in zip(self.word,((5,10),(10,15),(15,23))):
            use=(i<10)&(j<data.shape[1])
            vals=data[i[use],j[use]]
            out[use,a:b]=2*((vals[:,None]>>np.arange(b-a))&1)-1
        return out
    def nbytes(self):
        return sum(v.nbytes for v in self.word)+self.role.nbytes

class Hcsn:
    def __init__(self):
        self.d=2048
        self.layout=bank.compile_layout(self.d,30,N)
        A,H,bias,time,self.s=self.layout
        self.A=np.ascontiguousarray(A[::T,:N])
        self.H=np.ascontiguousarray(H[:T,20:27])
        self.bias=bias[:T]
        self.time=time[::T]
        self.W=planes()
        need(sha(self.W.tobytes())==json.loads((D.parent/'story_tier/WRITE_05.json').read_bytes())['planes'])
        self.byrow=np.ascontiguousarray(self.W.transpose(1,0,2))
        self.sum=self.byrow.sum(0)
        standard=events()[:1]
        b,_=self.state(standard)
        self.ref=(b[0,0],b[0,1])
        need(self.ref[0]>self.ref[1])
    def physical(self,x,gap=0,dt=.35):
        layout=self.layout if dt==.35 else bank.compile_layout(self.d,30,N,dt=dt)
        b,g,s=bank.physical(layout,self.d,x[:,0],x[:,-1],gap=gap)
        return s*((b*g)@self.W.reshape(P,-1).T)
    def state(self,x,dt=.35):
        # Advance every event. All channels in one source group have equal drives and time.
        time=self.time if dt==.35 else np.full_like(self.time,np.log((dt-.05)/(1-dt)))
        duration=np.float32(.05)+np.float32(.95)/(1+np.exp(-time))
        a=np.full((len(x),N),.5,dtype=DT)
        b=a.copy()
        for event in x.transpose(1,0,2):
            u=event/np.sqrt((event*event).sum(axis=1,keepdims=True)/self.d+np.float32(1e-6))
            b,a=bank.step(u[:,:N]@self.A.T,duration,b,a)
        g=1/(1+np.exp(-(u[:,20:27]@self.H.T+self.bias)))
        return 6*(b-np.float32(.375)),g
    def dense(self,b,g):
        return self.s*((b[:,:,None]*g[:,None,:]).reshape(len(b),-1)@self.W.reshape(P,-1).T)
    def forward(self,x):
        return self.dense(*self.state(x))
    def contracted(self,x):
        # For a single clean source and one query, one peak plus a common off-response.
        b,g=self.state(x)
        sel=np.argmax(b,axis=1)
        high=b[np.arange(len(b)),sel]
        low=b.min(axis=1)
        return self.s*((high-low)[:,None]*(self.byrow[sel]@g[:,:,None])[:,:,0] +
                       low[:,None]*(g@self.sum.T))
    def refreshed(self,b,g):
        # Only use the current B state, not the original source or elapsed ticks.
        floor=np.median(b,axis=1,keepdims=True)
        tag=b!=floor
        valid=(tag.sum(axis=1)==1)
        rebalanced=np.where(tag,self.ref[0],self.ref[1])
        score=self.dense(rebalanced,g)
        score[~valid]=0
        return score,int(valid.sum())
    def counts(self):
        a,h,b,t,s=self.layout
        arrays={'drive':a,'gate':h,'bias':b,'time':t,'outputs':self.W}
        return {k:dict(shape=list(x.shape),nonzero=int(np.count_nonzero(x)),count=x.size)
                for k,x in arrays.items()}

def counter(x,gap,kind):
    need(type(gap)==int and 0<=gap<=64 and kind in ('empty','queries','source'))
    if gap==0:return x
    v=np.zeros((len(x),gap+2,32),DT)
    v[:,0],v[:,-1]=x[:,0],x[:,1]
    if kind=='queries':v[:,1:-1]=-x[:,1:2]
    if kind=='source':
        v[:,1:-1,:11]=np.roll(x[:,0:1,:11],1,axis=-1)
    return v
