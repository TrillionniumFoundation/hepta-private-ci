"""Prove collision of full binary64 Markov states after an unrestricted idle tail."""
from dataclasses import replace
from hashlib import sha256
import struct
import numpy as np
from async_bound import need

def bits(z):return struct.unpack('<Q',struct.pack('<d',z))[0]
def real(i):return struct.unpack('<d',struct.pack('<Q',i))[0]
def ab(s):return s.boundary.tobytes()+s.ready.tobytes()
def same(a,b):
    return a.core_id==b.core_id and a.cursor==b.cursor and bits(a.physical_time)==bits(b.physical_time)and (
      ab(a)==ab(b)and a.receipt==b.receipt and a.receipt_cursor==b.receipt_cursor and
      a.memory.tobytes()==b.memory.tobytes())
def collapse(m,h):
    def step(s,x=None):return h.pulse(m,s,x,1.5)[1]
    def seed(w):
        s=m.initial()
        for c in w:s=step(s,int(c))
        return s
    a,b=seed('110'),seed('101')
    need(not same(a,b),'distinct initial states')
    first=None
    for t in range(1,1000):
        old=ab(a)
        a,b=step(a),step(b)
        if ab(a)==ab(b):
            if first is None:first=t
            if t>first and old==ab(a):break
    else:raise ValueError('no common stationary A/B')
    # A/B now invariant under idle: no dependence on theta, cursor, time or receipt.
    # Compare active scalar pairs by the original HIA binary64 arithmetic.
    d=np.exp(-m.rates*1.5)
    g=-np.expm1(-m.rates*1.5)
    ini=(a.memory,b.memory)
    out=np.empty_like(a.memory)
    counts=np.zeros_like(out,dtype=int)
    calls=0;active_pairs=0
    for k,j in np.ndindex(out.shape):
        x,y=(bits(r[k,j])for r in ini)
        drive=float(a.boundary[-1,k]);p,q=float(d[j]),float(g[j])
        dc,gc,bc=bits(p),bits(q),bits(drive)
        const=q*drive
        active_pairs+=int(x!=y)
        def next64(u):
            nonlocal calls
            calls+=1
            v=h.boundary(u,bc,dc,gc,0)
            need(v==bits((p*real(u))+const),'cross-rounding')
            return v
        while x!=y and counts[k,j]<150000:
            x,y=next64(x),next64(y);counts[k,j]+=1
        need(x==y,'uncollapsed mode')
        out[k,j]=real(x)
    n=int(counts.max())
    # Reconstruct a common, actually reachable entire state at the first theta meeting.
    for k,j in np.ndindex(out.shape):
        x=bits(out[k,j]);u=bits(float(a.boundary[-1,k]));p,q=bits(d[j]),bits(g[j])
        for _ in range(n-int(counts[k,j])):
            y=h.boundary(x,u,p,q,0);calls+=1
            if x==y:break
            x=y
        out[k,j]=real(x)
    need(n>0 and np.all(out>0) and np.all(out<1),'mode domain')
    out.flags.writeable=False
    def rebuild(s):
        return replace(s,memory=out,cursor=s.cursor+n,physical_time=s.physical_time+1.5*n)
    x,y=rebuild(a),rebuild(b)
    m.validate_state(x);m.validate_state(y)
    need(same(x,y) and same(step(x),step(y)),'full collision')
    need(x.cursor==3+t+n and x.physical_time==1.5*x.cursor,'exact time')
    return dict(pulses=['110','101'],targets=[2,1],elapsed=1.5,
        first_AB_equal_after_idles=first,stationary_certified_after_idles=t,
        first_state_equal_after_idles=t+n,physical_time=x.physical_time,cursor=x.cursor,
        unequal_theta_modes_at_stationarity=active_pairs,extra_ticks_per_mode=counts.tolist(),
        HIA_theta_scalar_checks_and_reconstruction=calls,
        equal_cursor_time_receipt=True,equal_all_256_AB=True,equal_all_theta=True,
        equal_continuation=True,abc_sha256=sha256(ab(x)+out.tobytes()).hexdigest())
