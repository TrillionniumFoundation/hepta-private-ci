"""A posteriori checks on exposed F64 states. No changes to model, HIA, or DB.
Checks only arithmetic residuals. Stream, fixed hidden and drive invariants
and applicable time domain are separate obligations, not enforced here.
"""
from functools import lru_cache
from lease_elapsed import canonical_elapsed
from lease_setup import need
from lease_theta import S,exp_floor
B=2**180
def dy(x):
    a,b=float(x).as_integer_ratio()
    need(B%b==0,'numeric guard: coordinate not representable')
    return a*(B//b)
@lru_cache(maxsize=256)
def modes(rates,dt):
    u,v=dt.as_integer_ratio()
    result=[]
    for rate in rates:
        # Exact rational -rho*dt, bracket at denominator 10^160.
        a,b=rate.as_integer_ratio()
        num=-u*a*S*S;den=v*b
        l,_=exp_floor(num//den)
        _,h=exp_floor(-((-num)//den))
        result.append((max(0,l),min(S,h)))
    return result
class LocalCheck:
    def __init__(self,m):
        self.rates=tuple(map(float,m.rates))
        self.weights=tuple(map(dy,m.memory_weights))
        self.identity=m.core_id
        self.records=0;self.peaks=[0,0,0];self.denoms=B*S,B*B,B*B
    def observe(self,m,state,elapsed,output,after,features,heads=(4,5)):
        """Call on an uncommitted transition. Reject noncanonical durations."""
        need(type(elapsed) is float and elapsed==canonical_elapsed(elapsed),'canonical interval required')
        need(m.core_id==self.identity==after.core_id==state.core_id and after.cursor==state.cursor+1,'state pair')
        need(len(features)==71 and len(output)==28 and after.memory.shape==state.memory.shape==(4,15),'shape')
        need(tuple(features[-3:])==(after.receipt,float(after.receipt==0),1.),'receipt projection')
        interval=modes(self.rates,elapsed)
        peak=[0,0,0]
        for i in range(4):
            x=dy(after.boundary[-1,i])
            z=0
            for j,(l,h) in enumerate(interval):
                p=dy(state.memory[i,j]);q=dy(after.memory[i,j])
                # Absolute value is convex, so test both extremes.
                peak[0]=max(peak[0],abs((q-x)*S-(p-x)*l),abs((q-x)*S-(p-x)*h))
                z+=q*self.weights[j]
            peak[1]=max(peak[1],abs((dy(features[i+64])+B)*B-2*z))
        f=tuple(map(dy,features))
        for ix in heads:
            value=sum(dy(v)*x for v,x in zip(m.readout[ix],f,strict=True))
            peak[2]=max(peak[2],abs(dy(output[ix])*B-value))
        for i,tolerance in enumerate([201,1,2]):
            need(peak[i]*10**14<=tolerance*self.denoms[i],'numeric guard residual '+str(i))
        self.records+=1
        self.peaks=list(map(max,zip(self.peaks,peak)))
    def stats(self):
        return dict(checked_events=self.records,peaks=[x/y for x,y in zip(self.peaks,self.denoms)])
