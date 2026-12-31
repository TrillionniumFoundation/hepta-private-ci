"""Direct analysis and synthesis of source and type axes in a common 32-coordinate interface."""
import math,sys,json,hashlib
from pathlib import Path
import numpy as np
D=Path(__file__).resolve().parent
E=D.parent
sys.path[:0]=[str(D),str(E)]
from stem_capacity import bank
from stem import advance
from tier_intent.compile import sources
SITES=np.array(list(range(12))+[17,18,19]+list(range(27,31)))
ASK=np.arange(20,27)
ETA=2.**-12
C=28
HEADS=('PERC','MEM','PRED','CTRL','VERIFY','ACT','LEARN')
SHAPES={'05':(30,2048,'0.5B'),'10':(38,2560,'1B')}
def h(b):return hashlib.sha256(b).hexdigest()
def signed(values,k):return (2*((np.asarray(values)[...,None]>>np.arange(k))&1)-1).astype('f8')
def sig(z):
    e=np.exp(-abs(z))
    return np.where(z>=0,1.,e)/(1.+e)
class Layout:
    def __init__(self,key):
        self.key=key
        self.L,self.W,self.size=SHAPES[key]
        self.N=self.W//128
        self.I=self.W*self.L
        self.tags=np.array([12,13,14,15,16]+([31] if self.N==20 else []))
        self.numtypes=2**len(self.tags)
        self.codes=signed(np.arange(self.numtypes),len(self.tags))
        self.source=np.zeros((self.N,32))
        for s in range(self.N):
            if s<19:self.source[s,SITES[s]]=1
            else:self.source[s,0]=-1
        assert not self.source[:,self.tags].any() and not self.source[:,ASK].any()
        self.rx=math.sqrt(1/self.W+1.e-6)
        self.rq=math.sqrt((len(self.tags)+7)/self.W+1.e-6)
        self.drive=.8*self.source*self.rx
        self.time=.25*self.drive
        self.tb=math.log(.30/.65)
        self.gb=-6*math.log(128)-14*len(self.tags)
        x=self.source@self.drive.T/self.rx
        dt=.05+.95*sig(self.tb+self.source@self.time.T/self.rx)
        s=np.full(x.shape,.5)
        b,a=advance(x,s,s,dt.ravel()[0]) if np.ptp(dt)==0 else self.transition(x,dt)
        b,a=advance(np.zeros_like(b),b,a,.35)
        self.U=6*(b-.375)
        self.inv=np.linalg.solve(self.U,np.eye(self.N))
        self.scale=ETA*math.sqrt(self.L)*129/128
    @staticmethod
    def transition(x,dt):
        b=np.zeros_like(x);a=np.zeros_like(x)
        for t in np.unique(dt):
            sel=dt==t
            b[sel],a[sel]=advance(x[sel],.5,.5,float(t))
        return b,a
    def gate(self,i):
        z=np.zeros((128,32))
        z[:,self.tags]=self.rq*14*self.codes[i]
        z[:,ASK]=self.rq*math.log(128)*bank.CODES
        return z
    def pairs(self,idx):
        idx=np.asarray(idx)
        assert idx.ndim==1 and idx.dtype.kind in 'iu' and len(idx)>0 and idx.min()>=0 and idx.max()<self.W*self.numtypes
        q=np.zeros((len(idx),32),dtype='<f4')
        q[:,self.tags]=self.codes[idx//self.W]
        q[:,ASK]=bank.CODES[idx%128]
        return np.vstack((self.source[(idx%self.W)//128].astype('<f4'),q))
    def encode(self,t):
        assert t.shape==(self.W,C) and np.isin(t,[0,1]).all()
        p=(2*t.astype('f8')-1).reshape(self.N,128*C)
        return np.ascontiguousarray(((self.inv@p)*self.scale).reshape(self.W,C).T)
    def describe(self):
        return dict(tier=self.size,source_gram=np.linalg.matrix_rank(self.source).item(),
            dimensions=[self.L,self.W],tags=self.tags.tolist(),source_width=self.N,
            x_duration=(.05+.95*sig(self.tb+self.source@self.time.T/self.rx))[0].tolist(),
            response=self.U[0].tolist(),rank=int(np.linalg.matrix_rank(self.U)),
            condition=float(np.linalg.cond(self.U)),inverse_err=float(abs(self.inv@self.U-np.eye(self.N)).max()),
            max_row_norm=float(abs(self.inv).sum(1).max()))
if __name__=='__main__':
    print(json.dumps({k:Layout(k).describe() for k in SHAPES},indent=1,sort_keys=True))
