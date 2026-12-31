"""A regenerating latch on the frozen active HCSN channels. No examples or query labels."""
from pathlib import Path
import sys,math,hashlib,ctypes
import numpy as np
D=Path(__file__).resolve().parent
BASE=D.parent/'story_attention'
for name,h in {
    'controls.py':'8faed38d731ff6dfb71ae32eff6b0b4fded88fb23b21d72403192525db0786f7',
    'model.py':'6d8044c07649bc681654b6636e149f12ba94f1fce0294f8313d74ba876562a77',
    'PINS.json':'7021aa9744d736f7db66c33f858202be3ab0604a169e4ee0463ba550083f405d',
    'crossing.py':'d17883470635446eef498373bdac14144136db7ff1f8c5330a6676e3ca0e5fda'}.items():
    if hashlib.sha256((BASE/name).read_bytes()).hexdigest()!=h:raise ValueError('source mismatch')
sys.path.insert(0,str(BASE))
from controls import bank,Hcsn,DT,need
from hia_theta import _native_lerp,positive_grid,Q
UNIT=4096
LOW,HIGH=UNIT//4,UNIT//2
READ=2.**-12
RESIDUAL=2.**-15
MARGIN=2.**-9
ALARM=Q//32
MAX_STEPS=16384
MAX_GEN=1024
WAKE=7*UNIT//2
DTYPES=('hia','sum','fixed8','fixed12','fixed64','none','pulse8','register','replay')

def ticks(delta):
    need(type(delta) in (float,int) and .25<=delta<=.5)
    return round(delta*UNIT)

def table():
    rates,_,_=positive_grid()
    need((rates==1).sum()==1 and Q==1<<24)
    t=np.arange(LOW,HIGH+1)/UNIT
    lam=.5+(.625+.5*.825)*math.exp(-1.65)
    g=np.rint(-np.expm1(-t)*Q)
    u=np.rint(np.exp(-lam*t)*Q)
    v=np.rint(-np.expm1(-lam*t)*(.5/lam)*Q)
    return np.stack([g,u,v],axis=1).astype('<u4')
class Kernel:
    """All persistent arrays here are source-independent weights and pulse templates."""
    def __init__(self,native=True):
        self.h=Hcsn()
        self.t=table()
        need(hashlib.sha256(self.t.tobytes()).hexdigest()=='37cdcbf54842a5f1ddde51d4f89c157f1410aa68215e95c057b22bc81ca89e6a')
        self.t.flags.writeable=False
        self._fn=_native_lerp() if native else None
        self.canon_dt=np.float32(.05)+np.float32(.95)/(1+np.exp(-self.h.time))
        self.canon_dt.flags.writeable=False
    def start(self,x,state=None):
        u=x/np.sqrt((x*x).sum(1,keepdims=True)/2048+np.float32(1e-6))
        drive=u[:,:11]@self.h.A.T
        if state is None:
            a=np.full_like(drive,.5)
            b=a.copy()
        else:b,a=state
        b,a=bank.step(drive,self.canon_dt,b,a)
        if state is None:
            # Fresh active plane. The two smallest A coordinates are separated by >.062.
            i=x[:,:11].argmax(1)
            p=np.arange(len(x))
            aa=a.copy()
            aa[p,i]=np.inf
            need(np.all(a[p,i].astype(float)+.062<aa.min(1).astype(float)))
            need(np.all((a>=.25)&(a<1)) and np.all((b>=0)&(b<=1)))
        return b,a
    def excite(self,code):
        x=np.zeros((len(code),32),DT)
        x[np.arange(len(code)),code]=1
        return x
    def terminal(self,x,y):
        # One independent query per stored row or the complete cross product.
        b,a=self.start(x)
        b,a=bank.step(np.zeros_like(b),self.canon_dt,b,a)
        u=y/np.sqrt((y*y).sum(1,keepdims=True)/2048+np.float32(1e-6))
        gate=1/(1+np.exp(-(u[:,20:27]@self.h.H.T+self.h.bias)))
        return self.h.dense(np.repeat(6*(b-np.float32(.375)),len(y),axis=0),
                   np.tile(gate,(len(b),1))).reshape(len(b),len(y),-1)
    def tick(self,z,g):
        need(self._fn is not None)
        value=int(self._fn(int(z),0,int(g)))
        need(value==int(z)*(Q-int(g))//Q)
        return value
def valid_sources(x):
    return (type(x)==np.ndarray and x.dtype==DT and x.ndim==2 and x.shape[1]==32 and 0<len(x)<=11
            and not x[:,11:].any() and np.isin(x[:,:11],[0,1]).all() and (x.sum(1)==1).all())
def valid_queries(y):
    return (type(y)==np.ndarray and y.dtype==DT and y.ndim==2 and y.shape[1]==32 and 0<len(y)<=128
            and not y[:,:20].any() and not y[:,27:].any() and np.isin(y[:,20:27],[-1,1]).all())
def sense(a,probe=None):
    if not np.all((a>=.25)&(a<1)):return None,0.
    if probe is not None:
        need(probe.shape==a.shape and probe.dtype==DT and np.isfinite(probe).all())
        a=a.astype(float)+probe
    order=np.partition(a,1,axis=1)
    gap=order[:,1].astype(float)-order[:,0].astype(float)
    if np.any(gap<MARGIN):return None,float(gap.min())
    return np.argmin(a,axis=1),float(gap.min())

class Cell:
    """A synchronous cohort with independent rows and a shared declared clock. All rows fail closed together."""
    def __init__(self,k,x,mode='hia',ttl=MAX_STEPS*HIGH,limit=MAX_GEN):
        need(mode in DTYPES and valid_sources(x))
        need(type(limit)==int and 0<=limit<=MAX_GEN and type(ttl)==int and 0<ttl<=MAX_STEPS*HIGH)
        if mode=='hia':need(k._fn is not None)
        self.k=k
        self.mode=mode
        self.limit=limit
        self.ttl=ttl
        self.age=self.local=self.steps=self.run=self.gen=0
        self.z=Q
        self.failure=None
        if mode=='register':self.code=x[:,:11].argmax(1).astype(np.uint8)
        elif mode=='replay':self.source=x.copy()
        else:self.b,self.a=k.start(x)
    def _stop(self,why):
        self.failure=why
        return False
    def _wake(self,g):
        if self.mode=='hia':
            try:self.z=self.k.tick(self.z,g)
            except ValueError:
                self._stop('timer_fault')
                return False
            return self.z<=ALARM
        if self.mode=='sum':return self.local>=WAKE
        if self.mode in ('pulse8','fixed8'):return self.run>=8
        if self.mode=='fixed12':return self.run>=12
        if self.mode=='fixed64':return self.run>=64
        return False
    def advance(self,now,*,kick=None,probe=None):
        """now is an absolute, monotone integer theta timestamp. kick and probe inject synthetic faults only."""
        if self.failure:return False
        if type(now)!=int or not LOW<=now-self.age<=HIGH:return self._stop('missing_or_invalid_time')
        for fault in (kick,probe):
            if fault is not None and (self.mode in ('register','replay') or type(fault)!=np.ndarray
                    or fault.shape!=self.a.shape or fault.dtype!=DT or not np.isfinite(fault).all()):
                return self._stop('invalid_fault_shape')
        if now>self.ttl or self.steps>=MAX_STEPS:return self._stop('expired')
        delta=now-self.age
        self.age=now
        self.steps+=1
        self.local+=delta
        self.run+=1
        if self.mode in ('register','replay'):return True
        d=np.float32(delta/UNIT)
        g,u,v=map(int,self.k.t[delta-LOW])
        b,a=bank.step(np.zeros_like(self.b),d,self.b,self.a)
        if kick is not None:
            need(kick.shape==a.shape and kick.dtype==DT)
            a=a+kick
        if not (np.all((a>=.25)&(a<1)) and np.all((b>=0)&(b<=1))):
            return self._stop('nonfinite_or_range')
        # In [.25,1), an F32 value times a Q24 integer, plus a Q24 integer, is exact in F64.
        target=(u*self.a.astype(float)+v)/Q
        if np.max(abs(a.astype(float)-target))>RESIDUAL:return self._stop('step_residual')
        self.b,self.a=b,a
        if not self._wake(g):return self.failure is None
        if self.gen>=self.limit:return self._stop('generation_limit')
        if self.mode=='hia' and (self.local>4*UNIT or self.run>14):
            return self._stop('clock_out_of_contract')
        i,margin=sense(self.a,probe)
        if i is None:return self._stop('ambiguous_refresh')
        # Re-inject the CURRENT decoded source. No stored source vector or ID in any regenerative arm.
        event=self.k.excite(i)
        old=(self.b,self.a) if self.mode=='pulse8' else None
        self.b,self.a=self.k.start(event,old)
        self.local=self.run=0
        self.gen+=1
        self.z=Q
        return True
    def read(self,now,y,*,probe=None):
        need(valid_queries(y))
        if self.failure or type(now)!=int:return None
        if now>self.ttl:self._stop('expired')
        if self.failure or now!=self.age:return None
        if self.mode=='register':
            if not (self.code<11).all():return None
            x=self.k.excite(self.code)
        elif self.mode=='replay':
            if not valid_sources(self.source):return None
            x=self.source
        else:
            i,margin=sense(self.a,probe)
            if i is None:return None
            x=self.k.excite(i)
        return self.k.terminal(x,y)
    def bytes(self):
        return sum(v.nbytes for v in vars(self).values() if isinstance(v,np.ndarray))
