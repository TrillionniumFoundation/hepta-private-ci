"""Range controls for five-coordinate local messages. Trusted model and boundaries."""
import numpy as np

from ...model import check
from ..tree import decode,encode


LEXICAL = 1.000001
HALF_TINY = 2.**-150
U32 = 2.**-24


def contract(x):
    check(x.ndim==2 and x.shape[1]==320 and np.isfinite(x).all() and
          np.isin(x[:,:64],(0.,1.)).all() and
          np.all(np.linalg.norm(x[:,64:].astype(float),axis=1)<=LEXICAL),"input")


def bounds(w):
    check(w.shape==(320,5) and w.dtype==np.float64 and np.isfinite(w).all(),"weight")
    blocks = w.reshape(40,8,5).transpose(1,0,2)
    bits = blocks[:,:8]
    high = np.maximum(np.maximum(bits,0.).sum(axis=1),-np.minimum(bits,0.).sum(axis=1))
    lexical = np.linalg.norm(blocks[:,8:],axis=1)
    # Generous outward slack for the fixed float32 weights promoted to float64.
    top = np.maximum((1+1e-12)*(high+LEXICAL*lexical),2.**-30)
    check(np.isfinite(top).all() and top.max()<2**30,"unsupported model")
    block = np.exp2(np.ceil(np.log2(top.max(axis=1))))
    check(np.all(top<=block[:,None]),"power of two")
    return top,block


def escape_encode(values,hi):
    check(np.isfinite(values).all() and np.all(np.abs(values)<2**30),"escape value")
    flag = np.abs(values)>hi
    codes = np.rint(np.clip(values/(hi/127),-127,127)).astype(np.int8)
    codes[flag] = -128
    extra = values[flag].astype("<f4").tobytes()
    if not extra:
        return codes.tobytes()
    # Insert four bytes per flagged coordinate after that row's header.
    start = np.arange(len(codes))*5+4*np.r_[0,flag.sum(axis=1).cumsum()[:-1]]
    lengths = len(codes)*5+len(extra)
    raw = np.empty(lengths,dtype=np.uint8)
    is_header = np.zeros(lengths,dtype=bool)
    is_header[(start[:,None]+np.arange(5)).ravel()] = True
    raw[is_header] = codes.view(np.uint8).ravel()
    raw[~is_header] = np.frombuffer(extra,dtype=np.uint8)
    return raw.tobytes()


def escape_decode(raw,hi,n,top):
    check(n>0 and 5*n<=len(raw)<=25*n,"size")
    header = np.empty((n,5),dtype=np.int8)
    extra = bytearray()
    offset = 0
    for i in range(n):
        group = raw[offset:offset+5]
        check(len(group)==5,"header")
        header[i] = np.frombuffer(group,np.int8)
        offset += 5
        count = group.count(128)*4
        if count:
            extra.extend(raw[offset:offset+count])
            offset += count
    check(offset==len(raw),"trailer")
    mask = header==-128
    out = header*(hi/127)
    out[mask] = np.frombuffer(extra,dtype="<f4")
    # An escaped value may round onto its threshold.
    mag = np.abs(out)
    check(np.isfinite(out).all() and np.all(~mask|((mag>=hi*(1-U32)-HALF_TINY)&
          (mag<=top*(1+U32)+HALF_TINY))),"escaped float")
    return out


def share_encode(values,scale):
    peak = np.abs(values).max(axis=1)
    check(np.all(peak<=scale),"shift range")
    mantissa,exponent = np.frexp(peak)
    ceiling = exponent-(mantissa==.5)
    shift = np.where(peak==0,31,np.minimum(31,int(np.log2(scale))-ceiling)).astype(np.int64)
    step = np.ldexp(scale,-shift)/63.
    check(np.all((shift>=0)&(shift<=31)),"shift")
    q = np.rint(values/step[:,None]).astype(np.int64)
    check(np.all(abs(q)<=63),"overflow")
    packed = shift.copy()
    for j in range(5):
        packed |= (q[:,j]&127)<<(5+7*j)
    return ((packed[:,None]>>(8*np.arange(5)))&255).astype(np.uint8).tobytes()


def share_decode(raw,scale,n):
    check(n>0 and len(raw)==5*n,"size")
    frame = np.frombuffer(raw,np.uint8).reshape(n,5)
    packed = frame@(1<<(8*np.arange(5)))
    shift = packed&31
    code = (packed[:,None]>>(5+7*np.arange(5)))&127
    check(np.all(code!=64),"reserved")
    signed = (code+64)%128-64
    check(np.all((shift==31)|(np.abs(signed).max(axis=1)>=32)),"noncanonical exponent")
    half = np.ldexp(scale,-shift)[:,None]/126.
    return signed*(2*half),half


def encode_decode(x,top,block,hi,mode):
    check(x.ndim==2 and x.shape[1]==5 and np.all(np.abs(x)<=top),"local bounds")
    n = len(x)
    if mode=="escape":
        raw = escape_encode(x,hi)
        y = escape_decode(raw,hi,n,top)
        tolerance = np.where(np.abs(x)>hi,np.abs(x)*U32+HALF_TINY,hi/254.)
        worst = np.maximum(top*U32+HALF_TINY,hi/254.)
        width = 5+4*(np.abs(x)>hi).sum(axis=1)
    elif mode=="coordinate":
        code = np.rint(x/(top/127)).astype(np.int32)
        raw = encode(code,8)
        y = decode(raw,8,n)*(top/127)
        worst = tolerance = top/254.
        width = np.full(n,5)
    else:
        check(mode=="shared","mode")
        raw = share_encode(x,block)
        y,tolerance = share_decode(raw,block,n)
        worst = np.full(5,block/126.)
        width = np.full(n,5)
    check(len(raw)==int(width.sum()) and np.all(np.abs(y-x)<=tolerance+1e-12),"decode")
    return y,width,tolerance,worst
