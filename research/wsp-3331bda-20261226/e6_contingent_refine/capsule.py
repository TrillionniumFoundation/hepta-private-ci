"""Binary64 readout only. Requires an immutable trusted resident parent."""
from prior import (np,BASE_WORDS,MODEL,CTX,RADIUS,MARGIN,CLEAN,sha256,tag,serial,
                   singleton,check,present,certify,encoded,F)
from bp import edited
from native import restore

MAGIC=b'E6rd1'
SIZE=4*49*8
PARENT=sha256(CLEAN).digest()


def binding(p,tree):
    return MAGIC+PARENT+bytes.fromhex(tag(p))+bytes.fromhex(tag(serial(singleton(tree))))


def package(p,tree,d):
    if d.shape!=(4,49) or not np.isfinite(d).all():
        raise ValueError('invalid input')
    words=edited(d)
    if not np.isfinite(words).all():
        raise ValueError('overflow')
    return binding(p,tree)+words.astype('<f8',copy=False).tobytes()


def exact_l2(words):
    """All finite stored values are binary rationals; align once before summing."""
    pieces=[]
    scale=1
    for x,y in zip(BASE_WORDS.flat,words.flat,strict=True):
        if x==y:
            continue
        a,b=float(x).as_integer_ratio()
        c,d=float(y).as_integer_ratio()
        q=max(b,d)
        pieces.append((a*(q//b)-c*(q//d),q))
        scale=max(scale,q)
    norm=F(sum((x*(scale//q))**2 for x,q in pieces),scale**2)
    return norm


def read(p,tree,payload,expect):
    if sha256(payload).digest()!=expect:
        raise ValueError('content')
    head=binding(p,tree)
    if len(payload)!=len(head)+SIZE or not payload.startswith(head):
        raise ValueError('binding')
    w=np.frombuffer(payload,dtype='<f8',offset=len(head)).reshape(4,49)
    if not np.isfinite(w).all():
        raise ValueError('nonfinite')
    cost=exact_l2(w)
    if cost>RADIUS**2:
        raise ValueError('radius')
    net=dict(MODEL['network'],w2=w[:,:48].tolist(),b2=w[:,48].tolist())
    child=dict(MODEL,network=net)
    if restore(child)!=MODEL:
        raise ValueError('changed parent')
    actor=CTX.deploy['NumpyPolicy'](child)
    actual=np.column_stack((actor.network['w2'],actor.network['b2']))
    if actual.astype('<f8',copy=False).tobytes()!=payload[-SIZE:]:
        raise ValueError('decode')
    return actor,dict(archive=expect.hex(),l2=float(np.sqrt(float(cost))),restored=True,
                      footprint=len(payload),words=int(np.count_nonzero(w!=BASE_WORDS)))


def verify(p,tree,d):
    try:
        packet=package(p,tree,d)
        actor,proof=read(p,tree,packet,sha256(packet).digest())
    except ValueError as err:
        return False,dict(reason=str(err))
    if present(p,actor)!=tree:
        return False,dict(**proof,reason='replay')
    states,actions,labels=check(p,tree)
    actions.update({h:4+int(v) for h,v in labels.items()})
    gap=10.
    for h,y in actions.items():
        s=states[h]
        q=actor.predict(p,s)['q']
        mask=CTX.legal(p,s)
        gap=min(gap,q[y]-max(z for j,z in enumerate(q) if mask[j] and y!=j))
    if gap<MARGIN/8:
        return False,dict(**proof,reason='gap')
    return True,dict(**proof,nodes=len(states),gap=float(gap))


def parent_unchanged():
    if encoded(MODEL)!=CLEAN:
        raise ValueError('parent anchor changed')
