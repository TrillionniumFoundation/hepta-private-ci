"""Byte-plane reconstruction with unsigned modular arithmetic."""
import zlib
def vector(np,old,rows):
    result=bytearray()
    for a,(k,body) in zip(old,rows,strict=True):
        b=zlib.decompress(body) if k else body
        if k>=2:
            w=np.frombuffer(b,dtype=np.uint8).reshape(4,-1).T.copy().view('<u4').reshape(-1)
            if k>=3:
                base=np.frombuffer(a,dtype='<u4')
                op=np.bitwise_xor if k==3 else np.add
                op(w,base,out=w)
            b=w.tobytes()
        result.extend(b)
    return bytes(result)
