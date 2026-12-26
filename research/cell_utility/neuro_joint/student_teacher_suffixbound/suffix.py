"""Finite all-state suffix bound for the original integer table under average constraints."""
from fractions import Fraction as Q
from hashlib import sha256
import json
from pathlib import Path

from ..student_teacher_bellman import pair as p
from ..student_teacher_round import audit as old

HERE=Path(__file__).parent
check,t,np,a,S=p.check,p.t,p.np,p.a,p.S
D=10**18
BASE=Q(1025,1024)


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def seed():
    prev="../student_teacher_round/"
    check(sha256((HERE/(prev+"polish.json")).read_bytes()).hexdigest()==read(prev+"rechecked")["source"])
    chosen=read(prev+"polish")["chosen"]["model"]
    check(chosen["step"]==1024)
    return chosen


def kernel(moves,grouped,upper):
    lo=min(moves)
    hi=max(moves)
    check(lo<0<hi)
    den=1025**(-lo)*1024**hi
    values=[1025**(z-lo)*1024**(hi-z) for z in moves]
    bias=[-((-2*a.E*S*D*max(values))//(den*m)) for m in upper]
    rows=[]
    ceil=[]
    for i,weights in enumerate(grouped):
        terms=[w*v for w,v in zip(weights,values,strict=True)]
        total=sum(weights)*den
        mul=upper[int(i>=8)]
        scale=total*mul
        bound=Q(sum(terms),total)+2*a.E*Q(max(values)-min(values),den)
        ceil.append(-((-D*bound)//1))
        rows.append([-((-S*D*v)//scale) for v in terms])
        check(sum(rows[-1])<=S+len(moves))
    check(upper==[max(ceil[:8]),max(ceil[8:])])
    data=np.asarray(moves,dtype=np.int32),np.ascontiguousarray(np.array(rows,np.uint64).T)
    return data,bias


def decay(lo,span,upper):
    # At x=-k*lo+i, normalize the all-success bound by s^x and k moment factors.
    ratio=BASE**lo*D/min(upper)
    check(0<ratio<1)
    rate=-((-ratio*S)//1)
    values=[S]
    for j in range(span):
        values.append(-((-values[-1]*1024)//1025))
    return rate,np.array(values[1:],dtype=np.uint64)


def outer(rate,previous):
    return -((-rate*previous)//S)


def right(edge,decay):
    # Multiplication is performed in Python integers before conversion to uint64.
    return np.array([-((-edge*v)//S) for v in decay.tolist()],dtype=np.uint64)


def initialize(rows,model,side):
    check(side in (75,95))
    values=model["score"]
    moves,grouped=a.group(rows,values if side==75 else [-v for v in values])
    lo,hi=min(moves),max(moves)
    top=model["upper" if side==75 else "inverse"]
    check((top[0]<top[1])==(side==75))
    laws,bias=kernel(moves,grouped,top)
    rate,fall=decay(lo,hi-lo,top)
    cap=Q((100-side)*top[0]+side*top[1],D*100)
    check(0<cap<1)
    info=dict(side=side,lo=lo,hi=hi,upper=top,cap=str(cap),bias=bias,rate=rate)
    return dict(info=info,laws=laws,fall=fall,edge=S,step=0,state=np.array([S],dtype=np.uint64))


def advance(row,fn):
    info=row["info"]
    k=row["step"]+1
    lo,hi=info["lo"],info["hi"]
    span=hi-lo
    check(len(row["state"])==(k-1)*span+1)
    source=np.concatenate((np.zeros(span,dtype=np.uint64),row["state"],right(row["edge"],row["fall"])))
    no,yes=fn(True,row["laws"],source)
    # Output x in [-k*hi,-k*lo] uses only source x in [-(k-1)*hi-span,-(k-1)*lo+span].
    sl=slice(-lo,-lo+k*span+1)
    a0,a1=info["bias"]
    value=np.minimum(S,np.maximum(no[sl]+a0,yes[sl]+a1))
    check(len(value)==k*span+1)
    row.update(step=k,state=value,edge=outer(info["rate"],row["edge"]))


def summarize(row):
    current=row["state"]
    edge=-((-row["edge"]*1024)//1025)
    idx=int(np.argmax(current))
    peak=int(current[idx])
    k=row["step"]
    return dict(k=k,edge=edge,peak=peak,arg=idx-k*row["info"]["hi"],consistent=max(peak,edge),
                states=len(current),digest=sha256(current.astype("<u8").tobytes()).hexdigest())
