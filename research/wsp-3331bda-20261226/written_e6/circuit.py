"""Fixed 13-parameter ReLU readout for the public E6 delivery stream."""
from __future__ import annotations
from hashlib import sha256
from pathlib import Path
import json
import math
import sys

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent/'schedule_e6'/'online.py'
if sha256(SOURCE.read_bytes()).hexdigest() != 'ac04bebfc4b97a3e1ad559782e2e2eec2f52c02e92815c4c297111b70385a458':
    raise RuntimeError('unexpected predecessor stream')
sys.path.insert(0,str(SOURCE.parent))
import online
if Path(online.__file__).resolve() != SOURCE:
    raise RuntimeError('wrong stream implementation')

PRICES = (.01,.01*1.5,.05,.05*1.5,.12,.12*1.5)
CODES = dict(zip(PRICES,(2,3,10,15,24,36),strict=True))
PRICE = {p:i/64 for p,i in CODES.items()}


def write():
    """10 shared input weights, hidden bias, output scale and output bias."""
    return (1.,-1.,1.,1.,1.,1.,1.,1.,1.,1.,0.,1.,-1/128)


def save(weights):
    if len(weights) != 13 or any(type(v) not in (float,int) or not math.isfinite(v)
                                 or abs(v)>1024 for v in weights):
        raise ValueError('invalid parameter tuple')
    return json.dumps(list(map(float,weights)),allow_nan=False,separators=(',',':')).encode()


def load(blob):
    w = json.loads(blob)
    if type(w) is not list or save(w) != blob:
        raise ValueError('invalid serialized readout')
    return tuple(w)


def encode(left,right,d0,d1,a,b,healthy,idle,budget,delivery):
    if (type(left) is not float or type(right) is not float or left not in PRICE
            or right not in PRICE or type(d0) is not int or d0 not in (1,2)
            or type(d1) is not int or d1 not in (1,2) or type(a) is not int
            or a not in range(6) or type(b) is not int or b not in range(6)
            or type(healthy) is not bool or type(idle) is not bool
            or type(delivery) is not bool or type(budget) is not int or not 0<=budget<=3):
        raise ValueError('outside finite E6 readout domain')
    return (PRICE[left],PRICE[right],d0-2,1-d1,(a==2)-1,(b==1)-1,
            (a==1)-1,(b==2)-1,healthy-1,idle-1,(budget>0)-1,delivery-1)


def score(weights, x):
    """Two mirrored ReLU units. All methods use exactly this arithmetic."""
    w0,w1,w2,w3,w4,w5,w6,w7,w8,w9,c,u,v = weights
    p,q,d,e,a,b,r,s,f,g,h,j = x
    shared = c+w2*d+w3*e+w6*f+w7*g+w8*h+w9*j
    first = shared+w0*p+w1*q+w4*a+w5*b
    second = shared+w0*q+w1*p+w4*r+w5*s
    return u*(max(0.,first)+max(0.,second))+v


def eligible(left,right,d0,d1,a,b,healthy,idle,budget,delivery):
    return (d0==2 and d1==1 and (a,b) in ((1,2),(2,1))
            and healthy and idle and budget>0 and delivery)


def reference(left,right,d0,d1,a,b,healthy,idle,budget,delivery):
    if not eligible(left,right,d0,d1,a,b,healthy,idle,budget,delivery):
        return False
    return left>right if a==2 else right>left


def decide(weights, args):
    inputs = encode(*args)
    return reference(*args) if weights is None else score(weights,inputs)>0


def stream(public, weights, *, audit=None):
    """Replay the immutable E6 owner. Apply the auxiliary readout after block emission.

    None selects the hard-coded comparator. Never pass uncertified weights to
    a serving process. Raw failing candidates here are for isolated audit only.
    """
    if weights is not None and type(weights) is not tuple:
        raise ValueError('immutable weights required')
    prices,delays = tuple(public['read_price']),tuple(public['read_delay'])
    if (any(type(x) is not float or x not in PRICE for x in prices)
            or any(type(x) is not int or x not in (1,2) for x in delays)):
        raise ValueError('unknown price or delay')
    if any(type(public[k]) is not float or not 0<=public[k]<=1
           for k in ('latency_price','repair_price')):
        raise ValueError('outside fee bounds')
    upstream = online.original.stream(public)
    tick,healthy,budget = 0,True,3
    try:
        block,due = next(upstream)
        while due is not None:
            if tick+len(block)!=due or budget<1 or block.count(2)!=1:
                raise ValueError('unexpected upstream block')
            if len(block)>=2:
                i = due-2
                a,b = block[-2:]
                prefix = block[:-2]
                args = (prices[i],prices[i+1],delays[i],delays[i+1],a,b,
                        healthy or 3 in prefix,2 not in prefix,budget,True)
                swap = decide(weights,args)
                if audit is not None:
                    audit.append((args,swap))
                if swap and eligible(*args):
                    block = prefix+(b,a)
            reply = yield block,due
            tick = due
            budget -= 1
            block,due = upstream.send(reply)
            healthy = 'failure' not in reply
        yield block,None
    finally:
        upstream.close()
