"""Recompute each local unregularized response from exact rows outside the proposal."""
import numpy as np

from ..direct_pcg.certificate import D,M
from ..direct_roots.metric import lower
from ..model import check
from .difference import displacement,metric,normalized,reference,secant


FIELDS = ("nominal","radius","actual","clipped","rejected","relative_radius","truth_l2",
          "error_l2","relative_error","projection_l2","positive")


def magnitude(v):
    return float(np.linalg.norm(v))


def local(rows,x):
    return [item.gradient(item.residual(x)) for item in rows[1:]]


def diagnostics(integer,decoded,base,d,history,name):
    floor,terms,cache = [],[],[]
    for seq,x,packets in history:
        prior = reference(name,history[:seq-1])
        floor.append(lower(metric(base,decoded,x,packets,seq,name,prior),d))
        if name=="secant":
            continue
        actual = local(integer,x)
        if prior is not None:
            idx,prev,received = prior
            before = cache[idx-1]
            difference = displacement(x,prev)
            for node,(owner,g,h,u,v) in enumerate(
                    zip(decoded,received,packets,before,actual,strict=True),1):
                observed = secant(difference,g,h)
                c,r,dot,radius = observed
                truth = [a-b for a,b in zip(v,u,strict=True)]
                check(all(abs(y-t)<=e for y,t,e in zip(c,truth,r,strict=True)),"component interval")
                true_dot = sum(s*t for s,t in zip(difference,truth,strict=True))
                check(abs(dot-true_dot)<=radius and true_dot>=0,"curvature interval")
                w,count = normalized(observed,owner.diagonal,name=="flipped",seq,node)
                if dot<=radius:
                    check(not w.any() and count==0,"fallback")
                else:
                    check(true_dot>0,"positive")
                target = np.asarray([v/M for v in truth])
                error = np.asarray([(y-t)/M for y,t in zip(c,truth,strict=True)])
                if true_dot==0:
                    check(not any(truth),"null space")
                    ideal = np.zeros_like(target)
                else:
                    ideal = target/np.sqrt(true_dot/(D*M))
                terms.append([dot/(D*M),radius/(D*M),true_dot/(D*M),count,int(dot<=radius),
                              radius/dot if dot>0 else None,magnitude(target),magnitude(error),
                              magnitude(error)/magnitude(target) if true_dot else None,
                              magnitude(w-ideal),int(dot>0)])
        cache.append(actual)
    return min(floor),terms
