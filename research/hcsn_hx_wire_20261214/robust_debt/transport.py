"""Serialize only the indices of physical boundary levels, MSB first.

T, H and a fixed level table are shared as part of the model. No residual
or input-dependent side channel is sent. Bytes here exclude packet framing.
"""
from models import arc, np
from stress import codec


def packet(barrier,levels,feedback=0.):
    bits = (len(levels)-1).bit_length()
    if not (1<=bits<=8 and 2**bits==len(levels)):
        raise ValueError("provide a power-of-two codebook of at most 256 levels")
    idx = codec(barrier,levels,feedback,codes=True)
    shifts = np.arange(bits-1,-1,-1,dtype=np.uint8)
    data = (idx[...,None]>>shifts)&1
    return np.packbits(data.reshape(len(data),-1),axis=1,bitorder="big")


def receive(data,levels,t,h):
    bits = (len(levels)-1).bit_length()
    if not (1<=bits<=8 and 2**bits==len(levels) and t>=1 and h>=1):
        raise ValueError("invalid receiver layout")
    total = t*h*bits
    if data.dtype!=np.uint8 or data.ndim!=2 or data.shape[1]!=(total+7)//8:
        raise ValueError("packet size")
    seq = np.unpackbits(data,axis=1,count=total,bitorder="big")
    shifts = np.arange(bits-1,-1,-1,dtype=np.uint8)
    idx = np.sum(seq.reshape(len(data),t,h,bits)<<shifts,axis=-1)
    return arc.B0+arc.DB*levels[idx]
