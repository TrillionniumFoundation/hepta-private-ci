"""Keep integer input order and output trace explicit at the foreign boundary."""
from struct import Struct
from settings import np, check
from series_oracle import oracle

VEC = Struct("<16Q")
OUT = Struct("<82Q")


def array16(x):
    check(type(x) is np.ndarray and x.ndim==2 and x.shape[1]==16)
    check(x.dtype in (np.dtype("<u4"),np.dtype("<u8")))
    return x.astype("<u8",order="C",copy=True)


def batch(fn,weights,likelihoods,verify=True):
    w,l = array16(weights),array16(likelihoods)
    check(len(w)==len(l)>0)
    out = np.empty((len(w),82),"<u8")
    a,b,c = w.ctypes.data,l.ctypes.data,out.ctypes.data
    for i in range(len(w)):
        pos, dst = i*VEC.size, i*OUT.size
        check(fn(a+pos,VEC.size,b+pos,VEC.size,c+dst,OUT.size)==0,"native rejection")
        if verify:
            exact = oracle(VEC.unpack_from(w,pos),VEC.unpack_from(l,pos))
            observed = OUT.unpack_from(out,dst)
            if exact!=observed:
                raise ValueError(("trace mismatch",i,exact,observed))
    return out
