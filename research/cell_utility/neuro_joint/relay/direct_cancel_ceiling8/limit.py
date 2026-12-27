"""Exact expected gross gains under fixed prior exposure."""
from fractions import Fraction as F
from functools import lru_cache
from ..direct_repeated.study import check


LAW = ("owner","pool","iid")
QUANT = 1<<18
BYTE = F(1,100000)
READ = F(1,10)


def pack(x):
    return [x.numerator,x.denominator]


@lru_cache(None)
def moments(totals,basis):
    n = sum(totals)
    check(min(totals)>=0 and n and sum(basis)==8,"positive stratum")
    variance = 1-F(sum(v*v for v in totals),n*n)
    gain = sum((F(v,n)-F(a,8))**2 for v,a in zip(totals,basis,strict=True))
    return gain,variance


@lru_cache(None)
def increment(totals,t):
    n = sum(totals)
    check(0<=t<n,"target unseen")
    if n<=1 or not t:
        return F(0)
    return F((n*n-sum(v*v for v in totals))*t,n*n*(n-1)*(n-t))


def capacity(h0,h1,local,remote):
    rest = h0+h1-local-remote
    check(min(h0,h1,local,remote)>=0 and rest>0,"sizes")
    return 1+min(h0,h1,rest,remote)


def interval(h0,h1,local,remote,own):
    check(0<=own<=h0 and 0<=local-own<=h1,"own")
    lo = max(0,remote-h1+local-own)
    hi = min(remote,h0-own)
    check(1<=hi-lo+1<=capacity(h0,h1,local,remote),"range")
    return lo,hi


def recover(h0,h1,local,remote,own,code):
    base = capacity(h0,h1,local,remote)
    check(0<=code<base,"residue")
    lo,hi = interval(h0,h1,local,remote,own)
    x = lo+(code-lo)%base
    check(x<=hi,"impossible")
    return x


def classify(x,eps):
    # An upper endpoint of zero is enough to reject a strict improvement.
    return "yes" if x>eps else "no" if x<=0 else "unresolved"


def tests(rows,calls,wire,deploy,total,paid):
    M = rows["n"]
    base,local,net = [rows[k] for k in ("fixed","local","sync")]
    tol = F(M,2*QUANT**2)
    fixed_fee = calls*READ
    extra = wire*BYTE
    check(base<=local<=net,"information nesting")
    def against_free(gross,cost):
        return classify(gross-cost,tol)
    margin = net-local-extra
    direction = ("yes" if margin>tol else "no" if margin<=-tol or net==local else "unresolved")
    out = dict(extra=direction)
    for name,G,W in (("local",local,0),("sync",net,extra)):
        bill = fixed_fee+W
        match = G-base-bill
        out[name] = dict(free=against_free(G,bill),reads_free=against_free(G,W),
                         with_census=against_free(G,bill+deploy*2000*READ),
                         over_informed="yes" if match>tol else "no" if match<=-tol else "unresolved")
        if not paid:
            out[name]["buy_all"] = against_free(G,total*READ+W)
    return out


def prices(values,calls,wire):
    # Strict thresholds in service units per status and per byte at fixed other price.
    check(calls>0 and wire>0,"positive fees")
    a,b,c = (F(*values[x]) for x in ("fixed","local","sync"))
    return dict(read_local=b/calls,read_sync=(c-wire*BYTE)/calls,
                byte_sync=(c-calls*READ)/wire,byte_increment=(c-b)/wire,
                read_sync_over_fixed=(c-a-wire*BYTE)/calls)
