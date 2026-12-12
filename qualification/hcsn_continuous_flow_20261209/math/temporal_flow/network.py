"""Two moving populations with trainable positive inter-population delays.

Only the sender's past stored emissions and local frozen readouts are sent.
The pathwise future-value method is never called by this model.
"""
from dataclasses import dataclass
import numpy as np
from . import discrete as D,flow as F

G=F.Mesh(n=12,m=8,dt=.04)
OBS=[0,3,5,1]  # b, C, N, previous event rate
PS=np.stack([F.DEFAULT,[.39,.34,.87,1.09,.70,.18,.33,-.06,.26,.35,-.10,.06]])
SPAN=np.array([.068,.055,.06,.065,.05,.035,.075,.17,.30,.35,.15,.11])
INIT=np.stack([F.equilibrium(G,p,-.18) for p in PS])
BASE=np.array([D.observe(G,p,s)[0][OBS] for p,s in zip(PS,INIT)])
SCALE=np.array([2.5,2.,.7,.65])
READ=np.array([10.,10.,3.,4.])
TW=np.array([[-.1,.08,.03,-.04],[.53,.23,-.16,.12]])
TD=np.array([.088,.084])
HEAD=np.array([.03,0.,0.,0.,0.])
SIZE=39

@dataclass
class Config:
    p:np.ndarray
    W:np.ndarray
    lag:np.ndarray
    v:np.ndarray
    spine:np.ndarray
    dpa:np.ndarray
    dW:np.ndarray
    dlag:np.ndarray
    weights:np.ndarray
    slopes:np.ndarray


def decode(raw,*,channels=True,cut=False):
    if np.shape(raw)!=(SIZE,) or not np.isfinite(raw).all():
        raise ValueError('invalid free parameters')
    rt=np.tanh(raw)
    ps=PS+SPAN*rt[:24].reshape(2,12)
    dp=SPAN*(1-rt[:24].reshape(2,12)**2)
    gate=np.array([1.,float(channels),float(channels),1.])
    ps[:,9:11]*=gate[1]
    dp[:,9:11]*=gate[1]
    for p in ps:G.check(p)
    W=(TW+.35*rt[24:32].reshape(2,4))*gate
    dW=.35*(1.-rt[24:32].reshape(2,4)**2)*gate
    if cut:
        W[1]=0.
        dW[1]=0.
    lag=TD+.018*rt[32:34]
    dlag=.018*(1-rt[32:34]**2)
    weights,slopes=F.spline(np.arange(1,5)[None,:]-lag[:,None]/G.dt)
    slopes=-slopes/G.dt
    v=(HEAD+raw[34:])*np.r_[gate,1.]
    return Config(ps,W,lag,v,gate,dp,dW,dlag,weights,slopes)


@dataclass
class Trace:
    config:Config
    states:np.ndarray
    signals:np.ndarray
    H:list
    tape:list
    mean:np.ndarray
    dmean:np.ndarray
    score:float

    def vjp(self,*,bar=1.,observed=None):
        """Cotangents for the score plus any trajectory output functional."""
        c=self.config
        T=len(self.tape)
        signs=np.zeros_like(self.signals)
        if observed is not None:signs+=observed
        g=np.zeros(SIZE)
        v=(self.signals[-1,1,OBS]-BASE[1])*READ
        g[34:]=bar*np.r_[v*c.spine,1.]
        signs[-1,1,OBS]+=bar*c.v[:4]*READ
        gw=np.zeros((2,4))
        gl=np.zeros(2)
        gs=np.zeros_like(INIT)
        gp=np.zeros_like(PS)
        gx=np.zeros(T)
        for t in range(T,-1,-1):
            for i in range(2):
                local=self.H[t][i].T@signs[t,i]
                gs[i]+=local[:-6]
                gp[i,:6]+=local[-6:]
                if not t:continue
                src=1-i
                old,step,du=self.tape[t-1][i].vjp(gs[i])
                gs[i]=old
                gp[i]+=step
                if i==0:gx[t-1]=du
                gw[i]+=du*self.mean[t-1,i]
                gl[i]+=du*(c.W[i]@self.dmean[t-1,i])
                for delay in range(1,min(t-1,4)+1):
                    signs[t-1-delay,src,OBS]+=du*c.W[i]*c.weights[i,delay-1]*SCALE
        g[:24]=(gp*c.dpa).ravel()
        g[24:32]=(gw*c.dW).ravel()
        g[32:34]=gl*c.dlag
        return g,gx,gs

    def jvp(self,g,x,s):
        c=self.config
        T=len(self.tape)
        dp=c.dpa*g[:24].reshape(2,12)
        dw=c.dW*g[24:32].reshape(2,4)
        dl=c.dlag*g[32:34]
        ds=np.zeros_like(self.states)
        ds[0]=s
        dy=np.zeros_like(self.signals)
        for t in range(T+1):
            for i in range(2):
                dy[t,i]=self.H[t][i]@np.r_[ds[t,i],dp[i,:6]]
                if t==T:continue
                delta=dl[i]*self.dmean[t,i]
                for delay in range(1,min(t,4)+1):
                    delta+=c.weights[i,delay-1]*SCALE*dy[t-delay,1-i,OBS]
                drive=dw[i]@self.mean[t,i]+c.W[i]@delta
                if i==0:drive+=x[t]
                ds[t+1,i]=self.tape[t][i].jvp(ds[t,i],dp[i],drive)
        value=(g[34:38]*c.spine)@((self.signals[-1,1,OBS]-BASE[1])*READ)+g[38]
        value+=c.v[:4]@(dy[-1,1,OBS]*READ)
        return value,dy,ds


def forward(c,x,start=INIT):
    x=np.asarray(x,dtype=float)
    T=len(x)
    if x.shape!=(T,) or np.shape(start)!=INIT.shape or np.any(start[:,:-2]<0):
        raise ValueError('invalid drive or initial states')
    states=np.zeros((T+1,2,G.size))
    states[0]=start
    sig=np.zeros((T+1,2,len(F.OUTPUT)))
    H=[]
    ops=[]
    mean=np.zeros((T,2,4))
    dmean=np.zeros_like(mean)
    for t in range(T+1):
        local=[]
        items=[]
        for i in range(2):
            o=D.observe(G,c.p[i],states[t,i])
            sig[t,i]=o[0]
            local.append(o[1])
            if t==T:continue
            for m in range(1,min(t,4)+1):
                v=(sig[t-m,1-i,OBS]-BASE[1-i])*SCALE
                mean[t,i]+=c.weights[i,m-1]*v
                dmean[t,i]+=c.slopes[i,m-1]*v
            drive=(x[t] if i==0 else 0.)+c.W[i]@mean[t,i]
            new,op=F.step(G,c.p[i],states[t,i],drive,o)
            states[t+1,i]=new
            items.append(op)
        H.append(local)
        if t<T:ops.append(items)
    val=c.v[-1]+c.v[:4]@((sig[-1,1,OBS]-BASE[1])*READ)
    return Trace(c,states,sig,H,ops,mean,dmean,float(val))


def dataset():
    rng=np.random.default_rng(20261210)
    def create(count,a,b):
        pairs=[]
        for _ in range(count):
            amp=rng.uniform(a,b)
            shape=np.r_[0.,rng.uniform(.7,1.3,size=5),0.]
            pulse=shape*amp*np.sin(np.pi*np.arange(7)/6)**2
            x=np.r_[pulse,-pulse,np.zeros(6)]
            pairs.extend((x,-x))
        inputs=np.array(pairs)
        assert np.array_equal(np.sort(inputs[::2]),np.sort(inputs[1::2]))
        return inputs,np.tile([1.,0.],count)
    return create(8,.7,1.35),create(16,1.4,2.)

