"""23-bit streaming cursor. Begin at zero. Bind to the frozen fast cell stream."""
from pathlib import Path
import json,hashlib
PIN='b74ecbf2e7fe7c311c7234626659c2d486f198661477230851030bb0b21ae793'
TAG=1<<22
def load():
    record=json.loads(Path(__file__).with_name('r5_weights.json').read_bytes())
    raw=bytes.fromhex(record['u8_hex'])
    if len(raw)!=6664 or hashlib.sha256(raw).hexdigest()!=record['sha256'] or record['sha256']!=PIN:
        raise ValueError('weight identity')
    return raw
def validate(state):
    if type(state)is not int or not 0<=state<1<<23:
        raise ValueError('trusted unsigned 23-bit cursor required')
def feed(state,sign):
    validate(state)
    if type(sign)is not int or sign not in (-1,1):raise ValueError('integer sign')
    p=(sign+1)//2
    if state&TAG:
        j=state&31
        if j<16:
            return update(state,j,p)
        if j!=16:raise ValueError('middle')
        return 65|(((state>>5)&63)<<8)|(p<<14)
    t=state&255
    c=(state>>8)&63
    if t<48:
        d=(state>>14)&31
        d=min(27,d+int(t>0 and p!=(state>>19)))
        c+=p
        if t==47:
            k=d-c*(48-c)//24
            group=int(k>=-1)+int(k>=1)+int(k>=3)
            return TAG|(c<<5)|(group<<11)
        return (t+1)|(c<<8)|(d<<14)|(p<<19)
    if t<65 or t>=128:raise ValueError('end')
    q=state>>14 if t%16 else 0
    return (t+1)|(c<<8)|((q+p)<<14)
def update(state,j,p):
    q=(state>>13)&31
    z=(state>>18)&15
    return TAG|(state&0x1fe0)|(j+1)|((q+p)<<13)|(((z*2+p)&15)<<18)
def act(state,prior,w):
    validate(state)
    if type(prior)is not int or prior not in (-1,1) or type(w)is not bytes or len(w)!=6664:
        raise ValueError('frozen integer vote and raw byte weights required')
    if state&TAG:
        c=(state>>5)&63
        d=(state>>11)&3
        q=(state>>13)&31
        z=(state>>18)&15
        if state&31!=16 or c>48 or not z.bit_count()<=q<=12+z.bit_count():
            raise ValueError('middle endpoint')
        if prior<0:c,q,z=48-c,16-q,15-z
        reverse=(w[((4*c+d)*17+q)*2+(z>>3)]>>(z&7))&1
    else:
        c=(state>>8)&63
        q=state>>14
        if state&255 not in(96,128) or c>48 or q>16:raise ValueError('late endpoint')
        if prior<0:c,q=48-c,16-q
        reverse=c<=20 and q<=8
    return -prior if reverse else prior
