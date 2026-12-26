"""One-cycle eight-owner prices, on trusted in-memory frames."""
from struct import Struct

import numpy as np

from ..direct_bitstar.protocol import Position
from ..direct_line.dyadic import prepare
from ..direct_plane.wire import install,projected_reply,single,upstream
from ..direct_rows.measure import measure
from ..direct_shards.wire import body,frame
from ..model import check
from ..teacher_transfer.scoring import group


MODES = ("task","event","shift","flipped","affine")
RETURN = 151
RECEIPT = 152
LABEL = Struct("<B")


def packet(kind,owner,n,v):
    vector = np.asarray(v,dtype="<f8")
    check(vector.ndim==1 and np.isfinite(vector).all(),"finite")
    msg = frame(kind,owner,n,vector.tobytes(),bits=64,seq=1)
    decoded = np.frombuffer(body(msg,kind,owner,n,bits=64,seq=1),"<f8")
    check(decoded.shape==vector.shape and np.array_equal(decoded,vector),"decoded")
    return decoded,len(msg)


def distribute(coeff):
    fee,ack = 0,0
    for i in range(1,8):
        actual,cost = packet(RETURN,i,1,coeff)
        fee += cost
        echo = frame(RECEIPT,i,1,LABEL.pack(RETURN),seq=1)
        check(body(echo,RECEIPT,i,1,seq=1)==bytes([RETURN]),"echo")
        ack += len(echo)
    return actual,dict(returned=fee,ack=ack)


def terms(mode,x,y,ids,w):
    y = y.astype(float)
    m = group(y,ids)
    n = len(m)
    if mode=="task":
        return n,[m.sum()]
    if mode=="event":
        return len(y),[y.sum()]
    p = np.clip(np.c_[np.ones(len(x)),x]@w,0.,1.)
    if mode=="shift":
        return n,[group(y-p,ids).sum()]
    if mode=="flipped":
        return n,[group(1.-y-p,ids).sum()]
    check(mode=="affine","unknown mode")
    return n,[m.sum(),group(p,ids).sum(),group(p*p,ids).sum(),group(p*y,ids).sum()]


def affine(u):
    y,p,q,c = u
    variance = q-p*p
    check(variance>=-1.e-13,"invalid moments")
    slope = 0. if variance<=1.e-14 else float(np.clip((c-p*y)/variance,0.,1.))
    return np.array([y-slope*p,slope])


def calibrate(blocks,mode,w=None):
    total = cost = 0
    values = []
    for owner,(x,y,ids) in enumerate(blocks):
        n,z = terms(mode,x,y,ids,w)
        if owner:
            z,c = packet(140+MODES.index(mode),owner,n,z)
            cost += c
        values.append(z)
        total += n
    avg = np.sum(values,axis=0)/total
    param = affine(avg) if mode=="affine" else avg
    restored,paid = distribute(param)
    return restored,dict(upload=cost,**paid)


def ridge(blocks,width):
    check(width in (17,321),"shape")
    rows,labels = [],[]
    fee = 0
    for i,(x,y,_) in enumerate(blocks):
        if i:
            (x,y),info,_ = measure(i,x,y)
            fee += min(info["lengths"].values())
        rows.append(np.c_[np.ones(len(x)),x[:,:width-1]])
        labels.append(y)
    a,b = np.concatenate(rows),np.concatenate(labels).astype(float)
    h,q = a.T@a+4.*np.eye(width),a.T@b
    w = np.linalg.solve(h,q)
    check(np.max(abs(h@w-q))<1.e-8,"ridge solve")
    result,cost = distribute(w)
    return result,dict(upload=fee,**cost)


def cold(blocks):
    # Offer only complete exchanges with the same old prefix checks.
    quotes = []
    for i,(x,y,_) in enumerate(blocks):
        _,info,_ = measure(i or 1,x,y)
        quotes.append(min(info["lengths"].values()))
    credit = sum(quotes[1:])
    rows = [(np.c_[np.ones(len(x)),x],y.astype(float)) for x,y,_ in blocks]
    try:
        h,v,z,active,_,paid,nxt,nominal = upstream(rows,quotes,1,Position(0),[None]*8,"plain")
    except ValueError as e:
        if str(e) not in {"opening","opening not prepaid","unfunded full exchange"}:
            raise
        return None,dict(status=str(e),credit=credit,paid=0)
    inputs = [prepare(*rows[i]) for i in range(8)]
    center,radius,paid["reply"] = projected_reply(inputs,v,z,active,1)
    params = (*single(h,v,center,radius),0.)
    w,charges = install(v,z,params,active,nxt,1)
    paid.update(charges)
    check(not active and paid.total()<=nominal<=credit,"admission")
    return w,dict(status="complete",credit=credit,paid=paid.total(),ledger=dict(paid))
