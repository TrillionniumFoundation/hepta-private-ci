"""Enclose all controls for the stored contract interpolation polynomial."""
from fractions import Fraction as F
from math import floor,ceil,factorial
from functools import lru_cache
import json
import contact_train as ct

S = 10**12
H = S//200
D = 32*S//100
V = ct.V0
C0 = F(float(V[1]))
P0 = F(float(V[2]))
EPS = 10**3  # absolute per-coordinate errors <= 1e-9
TABLE = ct.TABLE["contract"]


def bounds(a,b):
    return floor(S*a),ceil(S*b)


def build():
    knots = [F(float(x)) for x in TABLE.x]
    bins = {}
    for j,(l,r) in enumerate(zip(knots,knots[1:])):
        if r<-2 or l>2: continue
        segment = []
        for k in range(3):
            c = [F(float(u)) for u in TABLE.c[:,j,k]]
            w = r-l
            # Power form on [0,w] converted exactly to Bernstein ordinates.
            y = c[3]
            q = [y,y+c[2]*w/3,y+2*c[2]*w/3+c[1]*w*w/3,
                 y+c[2]*w+c[1]*w*w+c[0]*w**3]
            segment.append((min(q),max(q)))
        for i in range(floor(l*S/H),floor(r*S/H)+1):
            if i not in bins:
                bins[i] = segment
            else:
                bins[i] = [(min(u[0],v[0]),max(u[1],v[1])) for u,v in zip(bins[i],segment)]
    return bins


BINS = build()


@lru_cache(None)
def terms(i):
    if not -2*S<=i*H<(2*S): raise ValueError("table")
    (ml,mh),(cl,ch),(pl,ph) = BINS[i]
    rl,rh = F(65,100)*(pl-P0),F(65,100)*(ph-P0)
    fl,fh = bounds(F(32,100)-F(8,10)*(ch-C0)-rh,F(32,100)-F(8,10)*(cl-C0)-rl)
    return *bounds(ml,mh),*bounds(rl,rh),fl,fh


def up(n,d):
    return -((-n)//d)


def advance(state,vmin,vmax,force):
    # v and force represented as scaled and centesimal integers respectively.
    result = {}
    for i,(a,b) in state.items():
        _,_,rl,rh,fl,fh = terms(i)
        lo = (6200*i*H+38*(100*(fl+a)+force*vmin))//10000-EPS
        hi = up(6200*(i+1)*H+38*(100*(fh+b)+force*vmax),10000)+EPS
        al = (848*a+152*rl)//1000-EPS
        ah = up(848*b+152*rh,1000)+EPS
        for k in range(lo//H,hi//H+1):
            u,v = result.get(k,(al,ah))
            result[k] = min(u,al),max(v,ah)
    return result


def ranges(state):
    rows = [(4*i*H-terms(i)[1],4*(i+1)*H-terms(i)[0],terms(i)[0],terms(i)[1]) for i in state]
    return dict(x_lo=min(r[0] for r in rows)//4,x_hi=up(max(r[1] for r in rows),4),
                m_lo=min(r[2] for r in rows),m_hi=max(r[3] for r in rows))


def start():
    return {D//H:(0,0)}


def verify():
    state = start()
    weak = []
    for t in range(8):
        state = advance(state,-S,S,45)
        weak.append(ranges(state))
    if min(r["x_lo"] for r in weak)<=0:
        raise ValueError(weak)
    # A gets two drives in [-1,-.99]. B uses tanh(8*m_prev_A).
    # m_0=0 is prescribed. If m <= -.40, exp(-16*m)>199 by Taylor.
    if sum(F(32,5)**k/factorial(k) for k in range(9))<=199:
        raise ValueError("tanh inequality")
    a = start()
    b = advance(start(),0,0,90)
    source,receiver = [],[ranges(b)]
    for _ in range(2):
        a = advance(a,-S,-99*S//100,90)
        source.append(ranges(a))
        if source[-1]["m_hi"]> -40*S//100:
            raise ValueError(source)
        b = advance(b,-S,-99*S//100,90)
        receiver.append(ranges(b))
    silent = start()
    mute = []
    for _ in range(3):
        silent = advance(silent,0,0,90)
        mute.append(ranges(silent))
    if max(source[-1]["x_hi"],receiver[-1]["x_hi"])>=0 or min(r["x_lo"] for r in mute)<=0:
        raise ValueError([source,receiver,mute])
    return dict(denominator=S,error_numerator=EPS,weak=weak,strong_source=source,
                strong_receiver=receiver,silent=mute)


if __name__=="__main__":
    print(json.dumps(verify(),indent=2))
