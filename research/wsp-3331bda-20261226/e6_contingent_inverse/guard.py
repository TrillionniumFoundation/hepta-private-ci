"""Exact sparse capsule and per-path binary64-to-real readout transfer."""
from inverse import (F,BASE,CTX,CLEAN,MODEL,check,present,serial,singleton,tag,
                     sha256,np,RADIUS)
from sparse import W,layers,D,GAP
from math import factorial
from struct import pack,iter_unpack

PARENT=sha256(CLEAN).digest()
TOL=F(1,1<<17)
ONE=1<<52

def dyadic(row):
    pieces=[float(x).as_integer_ratio() for x in row]
    q=max(b for a,b in pieces)
    return [a*(q//b) for a,b in pieces],q

def dot(x,y):
    a,b=x
    c,d=y
    return F(sum(u*v for u,v in zip(a,c,strict=True)),b*d)

def ceil(a,b):
    return -((-a)//b)

def tanh_half(z):
    """Enclose exp(abs(z)/16), square four times, then use a monotone ratio."""
    if not abs(z)<=12:
        raise ValueError('logit domain')
    n,d=abs(z.numerator),16*z.denominator
    a=b=l=r=ONE
    for k in range(1,17):
        a=(a*n)//(d*k)
        b=ceil(b*n,d*k)
        l+=a
        r+=b
    r+=ceil(2*ONE,factorial(17))
    for _ in range(4):
        l=(l*l)//ONE
        r=ceil(r*r,ONE)
    lo=F(l-ONE,l+ONE)
    hi=F(r-ONE,r+ONE)
    return (lo,hi) if z>=0 else (-hi,-lo)

def transfer(rows,h,q):
    v=dyadic(h)
    y=[dot(row,v) for row in rows]
    a,b=tanh_half(y[3])
    diffs=[abs(F(v)-w) for v,w in zip(q[:4],[F(0)]+y[:3],strict=True)]
    diffs.extend([abs(F(q[4])+a),abs(F(q[4])+b),abs(F(q[5])-a),abs(F(q[5])-b)])
    if max(diffs)>TOL:
        raise ValueError('transfer')
    return float(max(diffs))

def bind(p,t):
    return b'E6s1'+PARENT+bytes.fromhex(tag(p))+bytes.fromhex(tag(serial(singleton(t))))

def payload(p,t,d):
    if d.shape!=W.shape or not np.isfinite(d).all():
        raise ValueError('numbers')
    w=W+d
    ids=np.flatnonzero(w!=W)
    return bind(p,t)+b''.join(pack('<Hd',int(i),w[i]) for i in ids)

def unpack(p,t,packet,expect):
    if sha256(packet).digest()!=expect:
        raise ValueError('digest')
    header=bind(p,t)
    if not packet.startswith(header):
        raise ValueError('binding')
    raw=packet[len(header):]
    if len(raw)>1960 or len(raw)%10:
        raise ValueError('word budget')
    w=W.copy()
    prev=-1
    sq=F(0)
    for j,x in iter_unpack('<Hd',raw):
        if not prev<j<len(W) or not np.isfinite(x) or x==W[j]:
            raise ValueError('invalid edit')
        sq+=(F(x)-F(W[j]))**2
        w[j]=x
        prev=j
    if sq>RADIUS**2:
        raise ValueError('radius')
    u,v=layers(w)
    net=dict(MODEL['network'],w1=u[:,:85].tolist(),b1=u[:,85].tolist(),
             w2=v[:,:48].tolist(),b2=v[:,48].tolist())
    child=dict(MODEL,network=net)
    actor=CTX.deploy['NumpyPolicy'](child)
    params=actor.network
    values=np.r_[np.column_stack((params['w1'],params['b1'])).ravel(),
                 np.column_stack((params['w2'],params['b2'])).ravel()]
    if values.tobytes()!=w.tobytes():
        raise ValueError('decode')
    return actor,v,dict(archive=expect.hex(),bytes=len(packet),n=len(raw)//10,
                first=int(np.count_nonzero(w[:D]!=W[:D])),norm=float(sq)**.5)

def verify(p,t,d):
    try:
        packet=payload(p,t,d)
        actor,v,info=unpack(p,t,packet,sha256(packet).digest())
        if present(p,actor)!=t:
            return False,dict(**info,reason='replay')
        states,acts,labels=check(p,t)
        acts.update({h:4+int(x) for h,x in labels.items()})
        rows=[dyadic(row) for row in v]
        gap=F(10)
        error=0.
        u=actor.network
        for h,s in states.items():
            pred=actor.predict(p,s)
            q=pred['q']
            x=np.r_[CTX.public_features(p,s),pred['mass'],pred['bank']]
            hidden=np.r_[np.tanh(u['w1']@x+u['b1']),1.]
            error=max(error,transfer(rows,hidden,q))
            y=acts[h]
            best=max(z for j,z in enumerate(q) if j!=y and CTX.legal(p,s)[j])
            gap=min(gap,F(q[y])-F(best))
        info.update(nodes=len(states),gap=float(gap),error=error)
        if gap<F(GAP):
            return False,dict(**info,reason='gap')
        return True,info
    except (ValueError,OverflowError) as e:
        return False,dict(reason=str(e))
