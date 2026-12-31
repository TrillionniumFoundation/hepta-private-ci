"""Route solely by the five output bits. HIA is the only action interpreter."""
from numbers import Integral
import numpy as np


def packet(v):
    x=np.asarray(v)
    if x.shape!=(16,)or x.dtype.kind not in 'iuf'or not np.isfinite(x).all()or np.any(x==0):
        return 0
    return int.from_bytes(np.packbits(x>0,bitorder='big').tobytes(),'big')


def pack_table(table):
    a=np.asarray(table)
    if a.shape!=(512,16):raise ValueError('wrong width')
    return tuple(map(packet,a))


def run(engine,events,port):
    """port(address) -> packed word. No dictionaries, labels or row-address semantics here."""
    state=0
    stream=[]
    for j,e in enumerate(events):
        if j>=10 or type(e)is bool or not isinstance(e,Integral)or not 0<=e<=15:return None
        q=port(16*state+int(e))
        if type(q)is not int or not 0<=q<65536:return None
        stream.append(q)
        state=q>>11
    return engine.run(stream)


def infer(engine,events,controller):
    """controller(address) -> array of 16 finite nonzero signed logits."""
    return run(engine,events,lambda x:packet(controller(x)))


def batch(engine,rows,table):
    bits=pack_table(table)
    return [run(engine,x,bits.__getitem__)for x in rows]
