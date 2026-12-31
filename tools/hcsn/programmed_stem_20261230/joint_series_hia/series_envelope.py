"""Positive shared update in the projective metric, all bounds rounded out."""
from settings import np, check
from series_oracle import S,C,P

H = 2**32
B = 2**14
M = 4*H//S


def tv(x,y):
    d = x.astype("<i8") - y.astype("<i8")
    check(np.all(d.sum(1)==0),"mass mismatch")
    return np.abs(d).sum(1)//2


def ceil(a,b):
    return (a+b-1)//b


def error_to_ideal(trace,target,scalar=False):
    """Upper bound H times d(target,Tq(prior)) given a HIA quotient trace."""
    a = trace[:,80,None].astype("<i8")
    z = trace[:,16:32].astype("<i8")+C
    r = trace[:,32:48].astype("<i8")
    w = target.astype("<i8")
    check((w>=C).all() and (z>=C).all() and (w<=S).all() and (z<=S).all())
    check(((a>0)&(a<=S*S)).all() and ((r>=0)&(r<a)).all())
    # Ideal is z+r/a. Keep each mul and ceil below signed 2^63.
    coarse = (w-z)*B
    up = np.maximum(0,coarse-(r*B)//a)
    down = np.maximum(0,ceil(r*B,a)-coarse)
    pos = ceil(up*(H//B),z).max(1)
    neg = ceil(down*(H//B),w).max(1)
    result = pos+neg
    if scalar:
        for i,(ai,zi,ri,wi) in enumerate(zip(a.tolist(),z.tolist(),r.tolist(),w.tolist())):
            # An independent scalar check against exact rational residuals.
            exact = [b*ai[0]+s for b,s in zip(zi,ri)]
            given = [b*ai[0] for b in wi]
            plus = max(ceil(H*max(0,v-u),u) for u,v in zip(exact,given))
            minus = max(ceil(H*max(0,u-v),v) for u,v in zip(exact,given))
            check(result[i]>=plus+minus,"rounding direction")
    return result


def advance(old,recursive,teacher,target,scalar=False):
    """The driver starts old at zero and uses at most 256 updates."""
    check(old.dtype==np.int64 and ((0<=old)&(old<=256*2048*H)).all())
    r = error_to_ideal(recursive,recursive[:,:16],scalar)
    t = error_to_ideal(teacher,target,scalar)
    new = ceil(248*old,249)+r+t
    check((tv(recursive[:,:16],target)*M<=new).all(),"TV envelope")
    return new,r,t


def observed_bound(w,u,upper):
    """Optional posterior bound with access to *both* current priors."""
    x,y = w.astype("<i8"),u.astype("<i8")
    pos = ceil(np.maximum(x-y,0)*H,y).max(1)
    neg = ceil(np.maximum(y-x,0)*H,x).max(1)
    return np.minimum(upper,pos+neg)
