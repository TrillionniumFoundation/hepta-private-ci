"""Outward integer enclosures for both coordinates of the actual selected Q32 step."""
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from curvature_offer import S,Q,L,BETA,N,LEVELS,DEPTH,check,credit,evaluate,packed,sample

HERE = Path(__file__).resolve().parent
BITS = 160
W = 1 << BITS
ZERO = (0,0)
BOTH = (0,1)


def word(x):
    n,d = float(x).as_integer_ratio()
    check(W%d==0)
    return n*(W//d)


B = word(BETA)


def product(n,h):
    # h is a signed raw Q32 coordinate or displacement.
    a,b = divmod(n*h,S)
    check(b==0)
    return a


def point(x):
    return x,x


def upper(x):
    return -((-x)>>BITS)


def plus(u,v):
    return u[0]+v[0],u[1]+v[1]


def minus(u,v):
    return u[0]-v[1],u[1]-v[0]


def scale(p,u):
    a,b = p*u[0],p*u[1]
    if p<0:
        a,b = b,a
    return a>>BITS,upper(b)


def times(u,v):
    vals = u[0]*v[0],u[0]*v[1],u[1]*v[0],u[1]*v[1]
    return min(vals)>>BITS,upper(max(vals))


def norm(u):
    return max(abs(u[0]),abs(u[1]))


def mix(p,v):
    return ((p*v[0][0]+(W-p)*v[1][0])>>BITS,upper(p*v[0][1]+(W-p)*v[1][1]))


def transition(r,z,gamma):
    return plus(point(r),times(z,plus(point(B),scale(gamma,z))))


def enclose(data,x,h,depth=DEPTH,full=True):
    r,p,q,d,terminal,prior,gamma = data
    phi = [q[j]+product(d[j],x[j]) for j in BOTH]
    slope = [product(d[j],h[j]) for j in BOTH]
    after = [phi[j]+slope[j] for j in BOTH]
    reward = [r[j]+product(p[j],x[j]) for j in BOTH]
    delta = [product(p[j],h[j]) for j in BOTH]
    future = [reward[j]+delta[j] for j in BOTH]
    check(all(0<=v<=W for v in [*phi,*after,prior]))
    v = new = list(map(point,terminal))
    deriv = [ZERO,ZERO]
    err = [0,0]
    for _ in range(depth):
        z = [mix(phi[j],v) for j in BOTH]
        new = [transition(future[j],mix(after[j],new),gamma) for j in BOTH]
        if full:
            span = minus(*v)
            tangent = minus(*deriv)
            next_d,next_e = [],[]
            for j in BOTH:
                a = plus(scale(slope[j],span),mix(phi[j],deriv))
                b = norm(scale(slope[j],tangent))+upper(after[j]*err[0]+(W-after[j])*err[1])
                k = plus(point(B),scale(2*gamma,z[j]))
                next_d.append(plus(point(delta[j]),times(k,a)))
                next_e.append(upper(norm(k)*b)+upper(abs(gamma)*upper((norm(a)+b)**2)))
            deriv,err = next_d,next_e
        v = [transition(reward[j],z[j],gamma) for j in BOTH]
    actual = minus(mix(prior,new),mix(prior,v))
    return actual,mix(prior,deriv),upper(prior*err[0]+(W-prior)*err[1])


def small(data,x,h,depth):
    # Independent exact rational evaluation at short horizons. State 0 and state 1
    # use opposite transfer signs, without any interval arithmetic.
    r,p,q,d,term,pr,g = data
    def value(step):
        v = [Fraction(t,W) for t in term]
        dv = [0,0]
        for _ in range(depth):
            res,dres = [],[]
            for j in BOTH:
                y = Fraction(x[j]+step*h[j],S)
                t = Fraction(q[j],W)+y*Fraction(d[j],W)
                s = Fraction(d[j]*h[j],W*S)
                z = t*v[0]+(1-t)*v[1]
                dz = t*dv[0]+(1-t)*dv[1]+s*(v[0]-v[1])
                res.append((r[j]+p[j]*y+B*z+g*z*z)/W)
                dres.append((Fraction(p[j]*h[j],S)+(B+2*g*z)*dz)/W)
            v,dv = res,dres
        return [pr*arr[0]+(W-pr)*arr[1] for arr in (v,dv)]
    val,slope = value(0)
    diff = value(1)[0]-val
    a,t,e = enclose(data,x,h,depth)
    check(a[0]<=diff<=a[1] and t[0]<=slope<=t[1] and abs(diff-slope)<=e)


def select(ref):
    kind,seed = ref["kind"],ref["seed"]
    gates = []
    def remember(g,k,m,allow):
        gates.append((g.ravel(),k.ravel(),m.ravel(),allow.ravel()))
    run = evaluate(kind,seed,N,False,remember)
    for key in ("inputs","offers","integers","invalid"):
        check(ref[key]==run[key])
    check(len(gates)==LEVELS and not run["invalid"])
    arrays,raw = sample(kind,N,seed)
    train = [v[:,:4] if v.shape[1]==12 else v for v in arrays]
    _,grad,_ = credit(train,raw.astype(np.float64)/S,np)
    size = np.max(abs(grad),axis=1,keepdims=True)
    direction = grad/np.where(size>0,size,1)
    steps = np.zeros((N,2),dtype=np.int64)
    params = np.zeros((N,4),dtype=np.int64)
    used = np.zeros(N,dtype=bool)
    offers = sha256()
    for level,(g,k,m,allow) in enumerate(gates):
        target = np.clip(raw[:,0,:]+np.rint(direction*2**(27-level)).astype(np.int64),-L,L)
        offers.update(packed(target))
        delta = target-raw[:,0,:]
        check(np.array_equal(m,np.max(abs(delta),axis=1)))
        check(np.array_equal(allow,(m>0)&(g*S>k*m)))
        take = (~used)&allow
        params[take] = np.stack([g,k,m,0*g+level+1],axis=1)[take]
        steps[take] = delta[take]
        used |= take
    check(offers.hexdigest()==ref["offers"])
    check(np.bincount(params[:,3],minlength=LEVELS+1).tolist()==ref["results"]["envelope"]["levels"])
    check(sha256(packed(steps)).hexdigest()==ref["results"]["envelope"]["projection"])
    return arrays,raw[:,0,:],steps,params


def world(arrays,i,j):
    values = [[word(x) for x in a[i,j]] for a in arrays[:5]]
    return (*values,word(arrays[5][i,j,0]),word(arrays[6][i,0,0]))


def tag(item):
    return json.dumps(item,separators=(",",":"),sort_keys=True,allow_nan=False).encode()+b"\n"


def audit(ref):
    arrays,raw,steps,params = select(ref)
    tally = dict(accepted=0,held=0,slope_floor=0,penalty_ceiling=0,margin_positive=0,
                 actual_positive=0,actual_above_half_slope=0,exact_short_tests=0,
                 future_positive=0,future_negative=0,future_uncertain=0,
                 future_below_minus_1e_12=0,future_threshold_unresolved=0)
    limits = {}
    failures = []
    records = sha256()
    def minimum(k,num,i):
        if k not in limits or num<limits[k][0]:
            limits[k] = [num,i]
    for i in range(N):
        x,h = [list(map(int,row[i])) for row in (raw,steps)]
        g,k,m,level = map(int,params[i])
        if i<16:
            for length in (1,2,3,4):
                row = world(arrays,i,0)
                for step in (h,[S//128,-S//64]):
                    small(row,x,step,length)
                    tally["exact_short_tests"] += 1
        if not level:
            check(h==[0,0] and g==k==m==0)
            tally["held"] += 1
            records.update(tag([i,0]))
            continue
        check(0<m==max(map(abs,h))<=2**27 and g*S>k*m)
        check(all(abs(x[j]+h[j])<=L for j in BOTH))
        tally["accepted"] += 1
        low = high = tlo = thi = error = 0
        for j in range(4):
            a,b,e = enclose(world(arrays,i,j),x,h)
            low += a[0]
            high += a[1]
            tlo += b[0]
            thi += b[1]
            error += e
        margins = dict(slope_floor=tlo*S*Q-4*g*m*W,
                       penalty_ceiling=4*k*m*m*W-2*error*S*S*Q,
                       margin_positive=tlo-2*error,actual_positive=low,
                       actual_above_half_slope=2*low-thi)
        for name,num in margins.items():
            minimum(name,num,i)
            passed = num>=0 if name in ("slope_floor","penalty_ceiling") else num>0
            tally[name] += int(passed)
            if not passed and len(failures)<8:
                failures.append([i,name,num])
        # Directly enclose eight follow-up changes without using their gradients.
        fl,fh = 0,0
        for j in range(4,12):
            (u,v),_,_ = enclose(world(arrays,i,j),x,h,full=False)
            fl += u
            fh += v
        tally["future_positive" if fl>0 else "future_negative" if fh<0 else "future_uncertain"] += 1
        if fh*10**12 < -8*W:
            tally["future_below_minus_1e_12"] += 1
        elif fl*10**12 < -8*W:
            tally["future_threshold_unresolved"] += 1
        minimum("future",fl,i)
        records.update(tag([i,level,x,h,g,k,m,low,high,tlo,thi,error,fl,fh]))
    check(tally["held"]+tally["accepted"]==N)
    return dict(kind=ref["kind"],inputs=ref["inputs"],projection=ref["results"]["envelope"]["projection"],
                counts=tally,first_failures=failures,minima=limits,records=records.hexdigest(),
                prior_future_declines=ref["results"]["envelope"]["future_loss"])


def main():
    source = (HERE/"curvature_cpu.json").read_bytes()
    check(sha256(source).hexdigest()=="c82bfa56ef9fe3b6c1cc5dfa76b457c9082caed3472d70e366aa5f20d39c31d4")
    ref = json.loads(source)
    check(sha256((HERE/"curvature_offer.py").read_bytes()).hexdigest()==ref["source"])
    check(ref["calls"]=={"ndu_allow":2*LEVELS*N})
    return dict(bits=BITS,horizon=DEPTH,source=ref["source"],data=[audit(v) for v in ref["data"]])


if __name__=="__main__":
    print(json.dumps(main(),sort_keys=True,indent=2,allow_nan=False))
