"""Independent integer and rational replay of the finite spectral bank."""
from fractions import Fraction as F
from itertools import product
from common import ht,np,output

T=.27
L=65536
Q=1<<24
UNIT=F(1,1<<53)


def lift(a):return F.from_float(float(a))


def round_even(y):
    i,t=divmod(y.numerator,y.denominator)
    return i+int(2*t>y.denominator or 2*t==y.denominator and i%2)


def units(y):return min(2*y,1)*L


def margin(y):
    x=units(y)
    return abs(x-(x//1)-F(1,2))


def scalar(path,gain,scale):
    b=0
    for value in path:
        term=b*(scale-gain)+(scale//2)*value*gain
        b=term//scale if scale==Q else round_even(F(term,scale))
    return b


def exact(path,g):
    return sum((F(c,2)*g*(1-g)**k for k,c in enumerate(reversed(path))),F(0))


def ledger(g,bits,steps):
    s=1<<bits
    u=F(round_even(s*g),s)
    eps=F(1 if bits==24 else 1, s if bits==24 else 2*s) if 0<u<1 else F(0)
    bound=F(0)
    for _ in range(steps):
        bound=min(F(1),(1-u)*bound+abs(g-u)+eps)
    return bound


def replay(n,weights,gains):
    paths=list(product(range(3),repeat=n))
    memo={}
    def one(word,k,j):
        # Cache repeated prefixes by value and column. Reference has no HIA calls.
        key=word,k,j
        if key not in memo:
            s=1<<k
            memo[key]=scalar(word,round_even(s*gains[j]),s)
        return memo[key]
    bank={name:ht.ThetaMemory(backend=name) for name in ('hia','hia48','f64','q24')}
    weighted={bits:sum(w*ledger(g,bits,n) for w,g in zip(weights,gains)) for bits in (24,48)}
    guard=2*len(weights)*UNIT/(1-2*len(weights)*UNIT)*sum(weights)
    exact_sums=[sum(w*exact(p,g) for w,g in zip(weights,gains)) for p in paths]
    counters={bits:0 for bits in (24,48)}
    maxmode={24:F(0),48:F(0)}
    ticks=[]
    for i in range(1,n+1):
        drive=np.array([p[i-1]/2 for p in paths])
        measures={k:b.step(drive,dt=T) for k,b in bank.items()}
        assert np.array_equal(bank['q24']._state,bank['hia']._state)
        for bits,key in ((24,'hia'),(48,'hia48')):
            states=bank[key]._state
            for row,path in enumerate(paths):
                p=path[:i]
                for j,value in enumerate(states[row]):
                    val=one(p,bits,j)
                    assert val==int(value)
                    counters[bits]+=1
    mistakes=[]
    for row,(path,ref) in enumerate(zip(paths,exact_sums)):
        stamp=dict(path=path,exact_units=float(units(ref)),exact_q16=round_even(units(ref)))
        for bits,key in ((24,'hia'),(48,'hia48')):
            z=bank[key]._state[row].tolist()
            fixed=sum(F(x,1<<bits)*w for x,w in zip(z,weights))
            maxmode[bits]=max(maxmode[bits],max(abs(F(x,1<<bits)-exact(path,g)) for x,g in zip(z,gains)))
            assert abs(fixed-ref)<=weighted[bits]
            measured=lift(measures[key][row])
            assert abs(measured-fixed)<=guard
            assert margin(fixed)>2*L*guard
            q=round_even(units(fixed))
            assert q==round_even(units(measured))==int(np.rint(min(2*float(measured),1)*L))
            stamp[key]=dict(units=float(units(fixed)),q16=q,err=float(abs(fixed-ref)),
                boundary_margin=float(margin(fixed)))
            if q!=stamp['exact_q16']:mistakes.append(dict(path=path,backend=key))
        stamp['f64_q16']=int(np.rint(min(2*float(measures['f64'][row]),1)*L))
        assert stamp['f64_q16']==stamp['exact_q16']
        ticks.append(stamp)
    return dict(steps=n,paths=len(paths),mismatches=mistakes,calls={
        k:b.native_calls for k,b in bank.items() if k.startswith('hia')},checked=counters,
        bounds={k:float(v) for k,v in weighted.items()},dot_bound=float(guard),
        max_mode_abs={k:float(v) for k,v in maxmode.items()},
        max_weighted_abs={k:max(t[k]['err'] for t in ticks) for k in ('hia','hia48')},
        min_margin={k:min(t[k]['boundary_margin'] for t in ticks) for k in ('hia','hia48')},
        rows=ticks if n==3 else [t for t in ticks if t['hia']['q16']!=t['exact_q16']])


def run():
    raw=ht.ThetaMemory(backend='f64')
    g=-np.expm1(-raw.rates*T)
    gains=list(map(lift,g))
    weights=list(map(lift,raw.weights))
    assert all(w>0 for w in weights) and all(0<v<=1 for v in gains)
    H=[sum(w*v*(1-v)**k for w,v in zip(weights,gains)) for k in range(5)]
    assert all(x>y for x,y in zip(H,H[1:]))
    checks={n:replay(n,weights,gains) for n in range(1,6)}
    assert not any(checks[n]['mismatches'] for n in range(1,5))
    assert checks[5]['mismatches']==[dict(path=(1,0,1,1,0),backend='hia')]
    return dict(modes=len(weights),weight_sum_error=float(abs(sum(weights)-1)),
        gain_ticks=[round_even(x*Q) for x in gains],lag=[float(x) for x in H],
        mode_weights=[float(x).hex() for x in weights],mode_gains=[float(x).hex() for x in gains],
        lengths=checks)


if __name__=='__main__':output(run)
