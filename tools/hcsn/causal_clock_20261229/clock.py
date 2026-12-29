"""Two typed clocks for the frozen four-mode filter. Integer ms; no fitting."""
from hashlib import sha256
import ctypes as ct
from pathlib import Path
import sys
import numpy as np

ROOT=Path(__file__).resolve().parent
RISK=ROOT.parent/'causal_risk_20261229'
STEM=ROOT.parent/'causal_stem_20261229'
sys.path[:0]=[str(RISK),str(STEM)]
from policy import MODES
from stem import step, check, Q

HOUR=3_600_000
RETENTION=-np.log(.75)
OFFSET=3/8
SCALE=1/16


def compile_rates():
    prior,low,high,pi=MODES.T
    equilibrium=OFFSET+SCALE*pi
    rate=.5/equilibrium
    hit=rate-.5
    drive=.825-.5*np.log((1.-hit)/.375)
    boundary=(9+4*equilibrium*hit)/16
    return np.stack((equilibrium,rate,hit,drive,boundary,RETENTION/rate))


FIELD=compile_rates()


def flow(exposure):
    """Closed triangular flow per mode; no min/max time saturation."""
    amount=np.asarray(exposure,dtype=float)
    check(np.isfinite(amount).all() and (amount>=0).all(),'exposure')
    eq,rate,hit,_,steady,_=FIELD
    d=amount[...,None]*RETENTION
    time=d/rate
    da=np.exp(-d)+np.zeros_like(rate)
    db=np.exp(-.75*time)
    g=.1875*hit*db*(-np.expm1(-(rate-.75)*time))/(rate-.75)
    rb=-np.expm1(-.75*time)*steady-g*eq
    ra=-np.expm1(-d)*eq
    return db,g,rb,da,ra


def quantize(coeff):
    db,g,rb,da,_=coeff
    qda=np.floor(Q*da+.5).astype(np.int64)
    qra=np.floor((Q-qda)*FIELD[0]+.5).astype(np.int64)
    q=tuple(np.floor(v*Q).astype(np.int64) for v in (db,g,rb))+(qda,qra)
    check((np.stack(q)>=0).all() and (sum(q[:3])<=Q).all() and (qda+qra<=Q).all(),
          'guarded row sums')
    return q


class Native:
    def __init__(self, tmp):
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_core_api import build_core
        code=(ROOT/'q24_clock.hepta').read_bytes()
        path=Path(tmp)/'clock.so'
        result=build_core(assemble_program(code),path,backend='native',kind='shared',
                          foreign_buffer_exports=(('q24_clock',1<<20),))
        check(result['ok'] and result['artifact_sha256']==sha256(path.read_bytes()).hexdigest(),
              'native build')
        self.report={k:result[k] for k in ('core_sha256','artifact_sha256','artifact_bytes',
                                           'implementation_sha256')}
        self.report.update(calls=0,pairs=0,source=sha256(code).hexdigest())
        self.lib=ct.CDLL(str(path.resolve()))
        self.call=self.lib.q24_clock
        self.call.argtypes=ct.c_void_p,ct.c_uint64,ct.c_void_p,ct.c_uint64
        self.call.restype=ct.c_uint64

    def __call__(self,q,b,a):
        rows=np.stack((b,a,*q),axis=-1)
        check(rows.dtype==np.int64 and rows.min()>=0 and rows.max()<=Q and
              (sum(q[:3])<=Q).all() and (sum(q[3:])<=Q).all(),'numeric domain')
        buf=np.ascontiguousarray(rows,dtype='<u8').reshape(-1,7)
        out=np.empty((len(buf),2),'<u8')
        for i in range(0,len(buf),16384):
            x,y=buf[i:i+16384],out[i:i+16384]
            check(self.call(x.ctypes.data,x.nbytes,y.ctypes.data,y.nbytes)==0,'HIA status')
            self.report['calls']+=1
            self.report['pairs']+=len(x)
        converted=out.astype(np.int64).T.reshape(2,*b.shape)
        check(np.array_equal(converted,step(q,b,a)),'HIA arithmetic')
        return tuple(converted)


def softmax(x,axis=-1):
    t=np.exp(x-x.max(axis=axis,keepdims=True))
    return t/t.sum(axis=axis,keepdims=True)


class Bank:
    """A batch of independent workflows; each hypothesis owns four modes."""
    def __init__(self,n,op=step,prior=None):
        self.n=n
        self.op=op
        probs=MODES[:,0] if prior is None else np.asarray(prior,dtype=float)
        check(probs.shape==(4,) and np.isfinite(probs).all() and
              (probs>=0).all() and abs(probs.sum()-1)<1e-12,'mode weights')
        shape=(n,2,4)
        dtype=np.int64 if op is not None else np.float64
        self.b=np.full(shape,3*(Q if op is not None else 1)/8,dtype)
        self.a=self.encode(np.broadcast_to(MODES[:,3],shape))
        with np.errstate(divide='ignore'):
            self.logmass=np.broadcast_to(np.log(probs/2),shape).copy()

    def encode(self,p):
        a=OFFSET+SCALE*p
        return np.floor(Q*a+.5).astype(np.int64) if self.op is not None else a

    def posterior(self):
        w=softmax(self.logmass.reshape(self.n,8)).reshape(self.n,2,4)
        return w.sum(-1)

    def view(self,count,ms):
        # A read-only projection from the most recent informative observation.
        intervals=np.broadcast_to(np.asarray(ms),(self.n,))
        counters=np.broadcast_to(np.asarray(count),(self.n,))
        for v in (intervals,counters):
            check(v.dtype.kind in 'iu' and (v>=0).all(),'unsigned integer clock')
        exposure=np.stack((counters,intervals/HOUR),axis=1)
        params=flow(exposure)
        if self.op is None:
            db,g,rb,da,ra=params
            b,a=db*self.b+g*self.a+rb, da*self.a+ra
            p=(a-OFFSET)/SCALE
        else:
            b,a=self.op(quantize(params),self.b,self.a)
            p=(a/Q-OFFSET)/SCALE
        p=np.clip(p,0,1)
        hazard=MODES[:,1]+(MODES[:,2]-MODES[:,1])*p
        risk=(softmax(self.logmass)*hazard).sum(2)
        mixed=(risk*self.posterior()).sum(1)
        return np.column_stack((risk,mixed)),b,p

    def assimilate(self,count,ms,y):
        z=np.broadcast_to(np.asarray(y),(self.n,))
        check(z.dtype.kind in 'iu' and np.isin(z,[0,1]).all(),'binary outcome')
        forecasts,b,p=self.view(count,ms)
        event=z[:,None,None]==1
        high=p*np.where(event,MODES[:,2],1-MODES[:,2])
        likelihood=high+(1-p)*np.where(event,MODES[:,1],1-MODES[:,1])
        logs=self.logmass+np.log(likelihood)
        self.logmass=logs-logs.max(axis=(1,2),keepdims=True)
        self.b,self.a=b,self.encode(high/likelihood)
        return forecasts


class Stream:
    """Exactly one ledger per workflow. Missing result is an unobserved event."""
    def __init__(self,op=step):
        self.bank=Bank(1,op)
        self.anchor=None
        self.pending=0
        self.seen={}
        self.now=None

    def predict(self,ms,additional_events=0):
        if type(ms) is not int or ms<0 or (self.now is not None and ms<self.now):
            raise ValueError('out-of-order clock')
        if type(additional_events) is not int or additional_events<0:
            raise ValueError('invalid count')
        if self.anchor is None:
            return self.bank.view(0,0)[0][0]
        return self.bank.view(self.pending+additional_events,ms-self.anchor)[0][0]

    def observe(self,identity,ms,y):
        if type(identity) is not str or not identity or type(ms) is not int or ms<0:
            raise ValueError('event identity')
        if y is not None and (type(y) is not int or y not in (0,1)):
            raise ValueError('observation')
        if identity in self.seen:
            if self.seen[identity]!=(ms,y):
                raise ValueError('conflicting duplicate')
            return False
        if self.now is not None and ms<self.now:
            raise ValueError('out-of-order event')
        if y is None:
            self.pending+=1
        else:
            elapsed=0 if self.anchor is None else ms-self.anchor
            count=0 if self.anchor is None else self.pending+1
            self.bank.assimilate(count,elapsed,y)
            self.pending=0
            self.anchor=ms
        self.now=ms
        self.seen[identity]=(ms,y)
        return True
