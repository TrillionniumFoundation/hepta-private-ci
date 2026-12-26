"""Joint conditional ridge solve, protected by a rigorous objective-change interval."""
from fractions import Fraction as F
from struct import Struct
from time import perf_counter_ns

import numpy as np

from ..direct_history.wire import pack,unpack
from ..direct_lexical.wire import encode as lexical,restore
from ..direct_shards.wire import N,body,frame
from ..model import check
from .exact import P,REPLY,aggregate,decode,encode,interval,loss,norm,projected


DIRECTION,TERMS,INSTALL = range(94,97)
SCALAR = Struct("<f")
EXTRA = 497


def matrix(state):
    b = np.zeros((P,P),np.int64)
    b[np.triu_indices(P)] = state[:-P]
    b += np.triu(b,1).T
    b.flat[::P+1] += 4
    return b,state[-P:]


def fit(b,q,v2,terms):
    z = np.asarray(terms,float)
    c,d,e = z[:P],z[P],z[P+1]
    initial,slope = np.linalg.solve(b,np.column_stack((q,c))).T
    denominator = (e-c@slope)+4.*float(v2)
    ok = bool(v2>0 and np.isfinite(denominator) and denominator>0)
    alpha = (d-c@initial)/denominator if ok else 1.
    if not np.isfinite(alpha) or abs(alpha)>np.finfo(np.float32).max:
        alpha,ok = 1.,False
    return initial,slope,float(alpha),float(denominator),ok


def model(beta,v,alpha):
    w = np.zeros(N)
    w[:P] = beta
    w[65:] = float(alpha)*v
    check(np.isfinite(w).all(),"installed coefficients")
    return w


def verify_product(v,alpha):
    check(np.array_equal(v,v.astype("<f4")) and float(alpha)==float(np.float32(alpha)) and
          np.isfinite(v).all() and np.isfinite(alpha),"exact binary32 operands")
    # A finite binary32 product fits exactly in binary64.


def send_direction(lex,seq):
    raw = lexical(lex,4)
    value = restore(raw,4)
    paid = 0
    for node in range(1,8):
        packet = frame(DIRECTION,node,1,raw,bits=4,seq=seq)
        other = restore(body(packet,DIRECTION,node,1,bits=4,seq=seq),4)
        check(other.tobytes()==value.tobytes(),"direction")
        paid += len(packet)
    return value,paid


def replies(exact,seq):
    encoded = [encode(v) for v in exact[1:]]
    ready = perf_counter_ns()
    packets = [frame(TERMS,node,1,raw,bits=8,seq=seq) for node,raw in enumerate(encoded,1)]
    paid = sum(map(len,packets))
    centers,radii = [exact[0]],[[F(0)]*(P+2)]
    for node,packet in enumerate(packets,1):
        c,r = decode(body(packet,TERMS,node,1,bits=8,seq=seq))
        check(all(abs(a-b)<=s for a,b,s in zip(c,exact[node],r,strict=True)),"outward")
        centers.append(c)
        radii.append(r)
    return aggregate(centers),aggregate(radii),paid,ready


def choose(state,base,v,center,radius):
    b,q = matrix(state)
    v2 = norm(v)
    raw,slope,alpha,den,ok = fit(b,q,v2,center)
    candidates = {"unchanged":(base,1.)}
    for key,a in (("fixed",1.),("joint",alpha)):
        a = float(np.float32(a))
        beta = unpack(pack(raw-a*slope,8),P,8) if ok else base
        candidates[key] = beta,a
    solved = perf_counter_ns()
    lo,hi = interval(b,q,v2,base,*candidates["joint"],center,radius)
    take = bool(ok and hi<0)
    candidates["guard"] = candidates["joint"] if take else candidates["unchanged"]
    return candidates,dict(take=take,valid=ok,den=den,lo=float(lo),hi=float(hi)),(lo,hi),solved


def install(beta,v,alpha,seq):
    verify_product(v,alpha)
    raw = pack(beta,8)+SCALAR.pack(alpha)
    w = model(beta,v,alpha)
    paid = 0
    for node in range(1,8):
        blob = frame(INSTALL,node,1,raw,bits=8,seq=seq)
        reply = body(blob,INSTALL,node,1,bits=8,seq=seq)
        decoded = unpack(reply[:-SCALAR.size],P,8)
        scalar, = SCALAR.unpack(reply[-SCALAR.size:])
        check(model(decoded,v,scalar).tobytes()==w.tobytes(),"installation")
        paid += len(blob)
    return w,paid


def audit(state,sources,exact,models,v,decision,bounds):
    b,q = matrix(state)
    terms = aggregate(exact)
    ideal,slope,a,den,ok = fit(b,q,norm(v),terms)
    check(not np.any(v) or ok and den+1.e-10>=4.*float(norm(v)),"true Schur complement")
    optimum = model(ideal-a*slope,v,a)
    initial = loss(sources,models["unchanged"])
    fixed = loss(sources,models["fixed"])-initial
    change = loss(sources,models["joint"])-initial
    lo,hi = bounds
    check(lo<=change<=hi and (not decision["take"] or change<0),"actual change")
    actual = loss(sources,models["guard"])-initial
    check(actual==(change if decision["take"] else F(0)) and actual<=0,"guard")
    best = float(loss(sources,optimum)-initial)
    check(best<=min(0.,float(change),float(fixed))+1.e-7,"unrounded projected minimum")
    return dict(**decision,fixed=float(fixed),joint=float(change),guard=float(actual),minimum=best,
                missed=bool(change<0 and not decision["take"]),harm=bool(actual>0))
