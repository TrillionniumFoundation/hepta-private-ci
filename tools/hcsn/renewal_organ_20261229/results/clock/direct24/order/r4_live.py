"""Causal decision after the original fast HCSN vote. No law, label or oracle inputs.
The caller owns a trusted 23-bit cursor and binds it atomically to the old stream.
"""
from pathlib import Path
import hashlib,json

def load(path=None):
    obj=json.loads((Path(path)if path is not None else Path(__file__).with_name('r4_weights.json')).read_bytes())
    b=bytes.fromhex(obj['u8_hex'])
    if len(b)!=1666 or hashlib.sha256(b).hexdigest()!=obj['raw_sha256']:
        raise ValueError('weight integrity')
    return b

def feed(state,sign):
    if type(state)is not int or not (0<=state<1<<23) or type(sign)is not int or sign not in (-1,1):
        raise ValueError('unsigned 23-bit state and integer +/-1 required')
    t=state&255
    if t>=128:raise ValueError('ended')
    c=(state>>8)&63
    p=(1+sign)//2
    if t<48:
        d=(state>>14)&31
        d=min(25,d+int(t>0 and p!=((state>>19)&1)))
        c+=p
        if t==47:
            return 48|(c<<8)|(int(24*d>c*(48-c))<<14)
        return (t+1)|(c<<8)|(d<<14)|(p<<19)
    bit=(state>>14)&1
    q=0 if t%16==0 else ((state>>15)&31)
    z=((state>>20)*2+p)&7
    return (t+1)|(c<<8)|(bit<<14)|((q+p)<<15)|(z<<20)

def act(state,prior,weights):
    if type(state)is not int or not (0<=state<1<<23) or type(prior)is not int or prior not in (-1,1):
        raise ValueError('cursor or prior')
    n=state&255
    if n not in (64,96,128)or type(weights)is not bytes or len(weights)!=1666:
        raise ValueError('horizon or weights')
    c=(state>>8)&63;bit=(state>>14)&1;q=(state>>15)&31;z=(state>>20)&7
    if c>48 or q>16 or not (z.bit_count()<=q<=13+z.bit_count()):
        raise ValueError('terminal context')
    if prior<0:c,q,z=48-c,16-q,7-z
    if n==64:rev=(weights[(2*c+bit)*17+q]>>z)&1
    else:rev=c<=20 and q<=8
    return -prior if rev else prior
