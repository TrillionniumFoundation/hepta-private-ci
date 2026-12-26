"""Lossless structural signs, lexical words and canonical support bits."""
import numpy as np

from ..model import check


NEGATIVE_ZERO = np.uint32(0x80000000)
ONE = np.uint32(0x3f800000)


def encode(x):
    check(x.dtype==np.dtype("<f4") and x.ndim==2 and x.shape[1] in (40,320)
          and 1<=len(x)<=512 and np.isfinite(x).all(),"finite input")
    split = x.shape[1]//5
    words = x.view("<u4")
    bits,lexical = words[:,:split],words[:,split:]
    ones,signs = bits==ONE,bits==NEGATIVE_ZERO
    check(np.all(ones|signs|(bits==0)),"structural")
    mask = lexical!=0
    flags = np.concatenate((ones,signs,mask),axis=1)
    header = np.packbits(flags,axis=1,bitorder="little")
    return header.tobytes()+lexical[mask].astype("<u4",copy=False).tobytes()


def decode(raw,n,width):
    check(1<=n<=512 and width in (40,320),"shape")
    split = width//5
    size = n*6*split//8
    check(size<=len(raw)<=size+4*n*(width-split),"size")
    flags = np.unpackbits(np.frombuffer(raw,np.uint8,count=size).reshape(n,-1),
                          bitorder="little",axis=1).astype(bool)
    ones,signs,mask = flags[:,:split],flags[:,split:2*split],flags[:,2*split:]
    check(not np.any(ones&signs) and len(raw)==size+4*int(mask.sum()),"header")
    payload = np.frombuffer(raw,"<u4",offset=size)
    check(np.all(payload!=0) and np.isfinite(payload.view("<f4")).all(),"lexical")
    out = np.zeros((n,width),dtype="<u4")
    out[:,:split] = ones*ONE | signs*NEGATIVE_ZERO
    out[:,split:][mask] = payload
    return out.view("<f4")
