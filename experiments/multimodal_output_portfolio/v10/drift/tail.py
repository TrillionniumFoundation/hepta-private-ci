"""Outward integer tests of the per-request MMD floor in the retained 196-atom family."""
from fractions import Fraction as F
from bounds import LEVEL,scales,exponential,quantized,D as BIG
from single import (np,sys,json,Path,fit,inference,NC,N,dataset,active,counts)
from capped import vertices,MODE,K,RESIDUES,A,B,C,D
from functools import lru_cache

M=1<<27 # integer scale for each kernel factor
T=1<<16 # denominator for each feasible evaluation point
L=1<<19 # exponent grid
Q=T*T*M


@lru_cache(maxsize=1)
def lookup():
    # Four bytes encode the fixed-point nonnegative exponent.
    db=np.empty((4,256,2),np.int64)
    for k in range(4):
        for i in range(256):
            lo,hi=exponential(F(i*(256**k),L))
            db[k,i]=[lo*M//BIG,-(-hi*M//BIG)]
    return db


def exp_factors(squared,fac):
    assert 0<=squared.min() and int(squared.max())*fac.numerator*L<1<<63
    num=squared*fac.numerator*L
    den=fac.denominator
    assert int(num.max())+den<1<<63
    floor=num//den
    ceil=(num+den-1)//den
    assert int(ceil.max())<1<<32
    db=lookup()
    low,high=M,M
    for k in range(4):
        low=low*db[k,(ceil>>(k*8))&255,0]//M
        high=(high*db[k,(floor>>(k*8))&255,1]+M-1)//M
    return low,high


def bounds(out,truth,w):
    lo,hi=M,M
    for j,(x,target) in enumerate(zip(out,truth,strict=True)):
        matrix=np.concatenate([x,target])
        b=quantized(matrix) if j else matrix.astype(np.int64)
        assert j or np.array_equal(matrix,b)
        # Integer dot products fit in 2^53. Every partial product and sum is exact.
        z=b.astype(float)
        gram=(z@z.T).astype(np.int64)
        ss=gram.diagonal()[:,None]+gram.diagonal()[None,:]-2*gram
        fac=F(1,4*b.shape[1])*(2 if j==0 else 1/w[j])
        lower,upper=exp_factors(ss,fac)
        lo=lo*lower//M
        hi=(hi*upper+M-1)//M
    size=len(out[0])
    assert lo.shape==hi.shape==(size+4,size+4)
    def kernel(a,b,add):
        cross=b[:size,size:].sum(1)
        return (16*a[:size,:size]+a[size:,size:].sum()-4*(cross[:,None]+cross[None,:])+add)//16
    lower=kernel(lo,hi,0)
    upper=kernel(hi,lo,15)
    assert np.all(lower<=upper) and np.max(upper-lower)<=80*M//L
    return lower,upper


def oracle(cost,kind):
    if kind=='capped':return (vertices(cost)*T).astype(np.int64)
    w=np.zeros(NC,np.int64)
    if kind=='uniform':
        for j in range(4):
            w[j*N+np.argmin(cost[j*N:(j+1)*N])]=T//4
    elif kind=='free':
        w[np.argmin(cost)]=T
    else:raise ValueError("unknown feasible set")
    return w


def floorpoint(p,kind):
    w=np.floor(p*T).astype(np.int64)
    if kind=='free':
        count=int(T-w.sum())
        assert 0<=count<=len(w)
        w[np.argsort(w-p*T)[:count]]+=1
    else:
        w[::N]+=T//4-w.reshape(4,N).sum(1)
        assert np.array_equal(A@w,T*B)
        if kind=='capped':assert np.max(C@w-T*D)<=0.
    assert min(w)>=0 and w.sum()==T
    return w


def envelope(lo,hi,initial,kind,project=floorpoint,optimize=oracle):
    # Dot products with integer mass T fit in int64:
    # every entry magnitude <=2M, so the tangent numerator is <=6*M*T*T.
    h=(lo+hi)/(2*M)
    x=initial/T
    upper=4*Q
    lower=0
    for i in range(2000 if kind=="free" else 300):
        u=project(x,kind)
        upper_here=int((u@hi)@u)
        z=lo@u
        v=optimize(z,kind)
        lower_here=2*int(z@v)-upper_here
        upper=min(upper,upper_here)
        lower=max(lower,lower_here)
        assert lower<=upper
        if kind!="free" and upper-lower<Q//1000:break
        if kind=="free":
            if upper-lower<Q//10000 and (F(lower,Q)>LEVEL or F(upper,Q)<=LEVEL):break
            grad=h@x
            hi_idx=int(np.argmax(np.where(x>0,grad,-np.inf)))
            lo_idx=int(np.argmin(grad))
            gap=grad[hi_idx]-grad[lo_idx]
            if gap<1.e-12:break
            curvature=h[hi_idx,hi_idx]+h[lo_idx,lo_idx]-2*h[hi_idx,lo_idx]
            step=min(float(x[hi_idx]),gap/max(1.e-18,curvature))
            x[hi_idx]-=step
            x[lo_idx]+=step
            continue
        if i>40 and not (F(lower,Q)<=LEVEL<F(upper,Q)):break
        d=v/T-x
        width=float(d@h@d)
        if width<=0:break
        g=min(1.,max(0.,float(-x@h@d)/width))
        if g<=1.e-12:break
        x=(1.-g)*x+g*(v/T)
    return F(lower,Q),F(upper,Q)


def profile(arr,actors):
    n=len(arr)
    def classify(z):
        return dict(n=len(z),impossible=sum(x>LEVEL for x,y in z),
                    feasible=sum(y<=LEVEL for x,y in z),undecided=sum(x<=LEVEL<y for x,y in z),
                    max_bound_width=float(max(y-x for x,y in z)))
    def means(ids):
        return [sum(arr[int(i)][j] for i in ids)/len(ids) for j in (0,1)]
    grouped=[means(np.flatnonzero(actors==a)) for a in np.unique(actors)]
    bounds=[sum(v[j] for v in grouped)/len(grouped) for j in (0,1)]
    return dict(requests=classify(arr),actors=classify(grouped),
                global_lower=str(bounds[0]),global_upper=str(bounds[1]),
                interval=[float(x) for x in bounds])


def run(data):
    tr=data[0]
    w=scales(tr[2])
    model=fit(tr)
    first=np.asarray(counts(16,active()),dtype=np.int64)
    output={}
    for key,bag in zip(("reference","two_phrases"),data[2:],strict=True):
        actors,x,y,_=bag
        report={k:[] for k in ('deployed','capped','uniform','free')}
        for i,row in enumerate(x):
            generated=[np.array(z) for z in zip(*(inference(model,row,j) for j in range(NC)))]
            lo,hi=bounds(generated,[g[i] for g in y],w)
            report['deployed'].append([F(int(first@h@first),Q) for h in (lo,hi)])
            for k in ('capped','uniform','free'):
                report[k].append(envelope(lo,hi,first,k))
        output[key]={k:profile(arr,actors) for k,arr in report.items()}
    return output


if __name__=="__main__":
    print(json.dumps(run(dataset(*map(Path,sys.argv[1:]))),allow_nan=False))
