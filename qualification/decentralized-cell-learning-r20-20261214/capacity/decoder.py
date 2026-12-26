"""No fitted tables. Needs NumPy and a public basis of shape (32,32)."""
import math
import numpy as np

def heads(edited_rows,basis,bits=14):
    if bits not in (14,16):raise ValueError('protocol')
    w=np.asarray(edited_rows,dtype=float)
    u=np.asarray(basis,dtype=float)
    if w.shape!=(15,32) or u.shape!=(32,32):raise ValueError('shape')
    x=u.T@(w[:-1]-w[-1]).T*1024
    op=np.rint(2*x[:22]).astype(np.int64)
    m=2**(bits-1)
    vals=np.rint(m*x[22:]).astype(np.int64)+m
    if np.any(vals<0) or np.any(vals>=2*m):raise ValueError('range')
    payload=sum(int(a)<<(j*bits) for j,a in enumerate(vals.ravel()))
    tag=payload&65535
    payload>>=16
    if tag==1:
        out=[2*((payload>>i)&1)-1 for i in range(1539)]
        payload>>=1539
    elif tag in (3,4):
        centers=[]
        for _ in range(24):
            v=payload&65535
            centers.append(v-65536 if v>=32768 else v)
            payload>>=16
        codebook=np.array(centers[::-1]).reshape(8,3)
        idx=[]
        for _ in range(513):
            idx.append(payload&7)
            payload>>=3
        out=codebook[idx[::-1]]
    elif tag in (2,5):
        if tag==2:
            count,n=524,1539
            signs=payload&((1<<count)-1)
            payload>>=count
        else:
            count,n=39,512
            vals=[]
            for _ in range(40):
                for length in ([13]*3 if bits==14 else [17,16,16]):
                    v=payload%(1<<length)
                    vals.append(v-(1<<length) if v>=1<<(length-1) else v)
                    payload>>=length
        if payload>=math.comb(n,count):raise ValueError('rank')
        idx=[]
        i=n-1
        for j in range(count,0,-1):
            while math.comb(i,j)>payload:i-=1
            payload-=math.comb(i,j)
            idx.append(i)
            i-=1
        out=np.zeros(1539,dtype=np.int64)
        if tag==2:
            out[idx[::-1]]=[2*((signs>>j)&1)-1 for j in range(count)]
        else:
            out.reshape(513,3)[[512]+idx[::-1]]=np.array(vals[::-1]).reshape(40,3)
    else:raise ValueError('tag')
    if payload:raise ValueError('padding')
    return op,np.asarray(out,dtype=np.int64).reshape(513,3)
