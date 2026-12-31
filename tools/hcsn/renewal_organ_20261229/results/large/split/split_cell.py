"""Post-readout branches for an unchanged DirectProgram. No application table or labels."""
import math
import numpy as np
from hcsn.leased_stem_20261230.model import affine_coefficients

def require(c,why):
    if not c:raise ValueError(why)

def fixed(x,dtype='<f8'):
    a=np.ascontiguousarray(x,dtype=dtype)
    return np.frombuffer(a.tobytes(),dtype=dtype).reshape(a.shape)

def keys(k):
    return fixed(2*((np.arange(1<<k)[:,None]>>np.arange(k-1,-1,-1))&1)-1,'f4')

def decoder():
    v=np.eye(9)
    v[[0,4,8]]*=4/3
    for i in (1,5):
        v[i,i+1]=1
        v[i:i+3]*=2
    return fixed(v,'f4')

READ=decoder()
LEFT=keys(4)
RIGHT=keys(5)
D=math.exp(-.75)
A=D*D
B=math.exp(-.5)
G=(D-A)/4
C=(1-B)*2/3
P=11/24
PULSE=P*(1-D)

def weights(table):
    t=np.asarray(table)
    require(t.dtype.kind in 'fiu' and t.shape==(512,16) and np.all((t==1)|(t==-1)),'real sign table')
    return fixed(t,'f4')

def pack(table):
    """One little-endian 16-bit weight per address, fixed sign order."""
    t=weights(table)
    vals=((t>0).astype('i8')@(1<<np.arange(16,dtype='i8')))
    return fixed(vals,'<u2')

def signs(p,t):
    if t.ndim==2:return p@t
    # Exactly one p=1. No indirect memory access by address.
    value=int(p@t)
    return 2.*((value>>np.arange(16,dtype='i8'))&1)-1.

def raw9(y):
    """Only for the original DirectProgram coordinate heads, not Stem.direct() memory."""
    v=np.asarray(y)
    require(v.dtype.kind=='f' and v.shape in ((9,),(28,)),'raw heads')
    return READ@v[:9].astype('f8')

def hidden9(h,projection):
    """Projection is input_projection.weight of the unchanged DirectProgram."""
    w=np.asarray(projection)
    u=np.asarray(h)
    require(w.ndim==2 and w.shape[1]==32 and w.dtype==np.dtype('f4') and
            u.ndim==1 and u.dtype==np.dtype('f8') and len(u)>=len(w),'hidden features')
    return (64./len(w))*(w[:,:9].T@u[:len(w)])

def pulse(v):
    u=np.asarray(v)
    require(u.shape==(9,) and u.dtype==np.dtype('f8') and np.all(np.isfinite(u)),'analog nine')
    require(np.max(np.abs(abs(u)-1))<.06,'probe range')
    left=np.clip(8*((LEFT@u[:4])*.25-.8),0,1)
    right=np.clip(8*((RIGHT@u[4:])*.2-.8),0,1)
    return (left[:,None]*right[None,:]).reshape(-1)

def renew(B0,A0,pre):
    coeff=affine_coefficients(.825+256.*pre,np.full_like(pre,64.),.05,1.)
    return (coeff['db']*B0+coeff['g']*A0+coeff['rb'],coeff['da']*A0+coeff['ra'])

def initial(kind):
    if kind=='fold':return np.full(512,.5),np.zeros(16),np.zeros(16)
    if kind in ('dense','tiny'):
        n=513 if kind=='dense' else 16
        return np.full(n,.5),np.full(n,.5)
    raise ValueError('kind')

def audited_step(kind,state,v,t):
    """Returns scores, next-state. t=weights(table), state=initial(kind) or a same-kind successor."""
    dense=t.shape==(512,16) and t.dtype==np.dtype('f4') and np.all((t==1)|(t==-1))
    short=kind in ('tiny','fold') and t.shape==(512,) and t.dtype==np.dtype('<u2')
    require((dense or short) and not t.flags.writeable,'validated weights')
    require(len(state)==len(initial(kind)) and
        all(a.shape==b.shape and a.dtype==np.dtype('f8') and np.isfinite(a).all()
            for a,b in zip(state,initial(kind))),'typed state')
    require(all(np.all((a>=0)&(a<=1)) for a in state[:1 if kind=='fold' else 2]),'physical box')
    return step(kind,state,pulse(v),t)

def step(kind,state,p,t):
    """Fast path for validated state, pulse and table. Coordinates never index the table."""
    if kind=='dense':
        b,a=renew(*state,np.r_[1.-2*p,1.])
        return 3*((b[-1]-b[:-1])@t),(b,a)
    if kind=='tiny':
        b,a=renew(*state,signs(p,t))
        return 16*(b-5/12),(b,a)
    if kind=='fold':
        ready,z,h=state
        q=p@ready-1/3
        impulse=C+(B-A)*q
        row=signs(p,t)
        rnext=np.minimum(1.,A*ready+(1-A)/3+impulse*p)
        znext=D*z-G*h+(PULSE+G*q)*row
        hnext=A*h+impulse*row
        return 3*znext,(rnext,znext,hnext)
    raise ValueError('kind')

def factor(head,newcols,oldcols,s):
    """head=actual edited 16xD F32 readout rows. cols=ordered selected columns D x 513."""
    w=np.asarray(head,'f8')
    return w,s*(w@newcols.astype('f8')),s*(w@oldcols.astype('f8'))

def analog(factors,parent_h,parent_mix,child_boundary):
    """Optional analog reconstruction from immutable parent taps and the dense branch."""
    w,f,g=factors
    return w@parent_h+f@(3*(child_boundary-.375))-g@parent_mix
