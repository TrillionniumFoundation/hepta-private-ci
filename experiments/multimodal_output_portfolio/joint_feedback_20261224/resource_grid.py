"""Compile two-date portfolio tables to nonanticipative adjacent-grid policies."""
from itertools import product
import numpy as np

C=np.array([4,8,8,16],np.int64)
# Diameter in the loss norm. Audio energy can exceed one.
DIAMETER=np.array([1.,1.,np.log10(2501.)/3,1.])
SHIFT=np.array(list(product((0,1),repeat=4)),np.int64)
METHODS=('floor','late','joint')


def require(condition,message):
    if not condition:
        raise ValueError(message)


def neighbors(real):
    lo=np.floor(real).astype(np.int64)
    return (lo+SHIFT)[(lo+SHIFT<=np.ceil(real)).all(1)]


def splits(x):
    return {8:(1,1),16:(2,1),24:(2,2)}[len(x)]


def admissible(a,b,cap,unit):
    v=a+b
    return (v<=unit).all(axis=-1)&(v@C<=cap*unit)


def bounds(ra,rb,a,b,price,unit):
    # Frozen coefficients only, without access to labels.
    e=np.abs(a-ra)+np.abs(b-rb)
    h=2*DIAMETER**2*e
    return (h.sum(axis=-1)/8+h.max(axis=-1)/2+price*np.abs(((a-ra)+(b-rb))@C)/256.)/unit


def compile_table(x,cap,price,bits):
    require(bits in range(1,25) and cap in (8,16,32) and 0<=price<=1,'grid')
    require(x.ndim==1 and np.isfinite(x).all() and x.min()>=0 and x.max()<=1,'intensity')
    n,m=splits(x)
    unit=1<<bits
    r=x.reshape(-1,4)*unit
    output={k:np.empty_like(r,dtype=np.int64) for k in METHODS}
    limits={k:0. for k in METHODS}
    nearest_bad=0
    for i,ra in enumerate(r[:n]):
        row=slice(n+i*m,n+(i+1)*m)
        right=r[row]
        left=neighbors(ra)
        floor=0.
        costs=np.zeros(len(left))
        options=[]
        for j,rb in enumerate(right):
            nearest_bad+=int(not admissible(np.rint(ra),np.rint(rb),cap,unit))
            b=neighbors(rb)
            valid=admissible(left[:,None],b[None,:],cap,unit)
            require(valid[0,0],'floor must fit')
            matrix=np.where(valid,bounds(ra,rb,left[:,None],b[None,:],price,unit),np.inf)
            floor=max(floor,float(matrix[0,0]))
            output['floor'][n+i*m+j]=b[0]
            index=matrix.argmin(1)
            costs=np.maximum(costs,matrix.min(1))
            options.append(b[index])
        output['floor'][i]=left[0]
        limits['floor']=max(limits['floor'],floor)
        for name,t in [('late',0),('joint',int(costs.argmin()))]:
            limits[name]=max(limits[name],float(costs[t]))
            output[name][i]=left[t]
            output[name][row]=[q[t] for q in options]
    require(limits['joint']<=limits['late']<=limits['floor'],'nested feasible sets')
    for k,matrix in output.items():
        require(np.all(admissible(np.repeat(matrix[:n],m,axis=0),matrix[n:],cap,unit))
                and np.max(abs(matrix-r))<1.0000001,'adjacency')
        output[k]=matrix.ravel()
    return output,limits,nearest_bad


def packets(x,cap):
    """Each record is a complete path of the table. No event assignments."""
    n,m=splits(x)
    z=x.reshape(-1,4)
    return [(cap,*map(int,z[i]),*map(int,z[n+i*m+j])) for i in range(n) for j in range(m)]
