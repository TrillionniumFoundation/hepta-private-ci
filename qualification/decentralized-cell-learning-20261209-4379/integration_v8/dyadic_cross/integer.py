"""Eight-column SUM ridge, exact dyadic moments, Bareiss and a posteriori routing bounds."""
from math import gcd,isqrt,nextafter,inf,isfinite
import struct,hashlib,json
import numpy as np

def encode(rows):
    ratios=[[float(x).as_integer_ratio() for x in row] for row in rows]
    D=max(d for row in ratios for _,d in row)
    return [[p*(D//d) for p,d in row] for row in ratios],D
def exact_vector(w):
    a,b=encode([w])
    return a[0],b
def nearest(value,a,d):
    # Both endpoint ties go to the even binary64 significand.
    assert isfinite(value)
    b,c=value.as_integer_ratio()
    cmp=a*c-b*d
    if cmp==0:return
    other=nextafter(value,inf if cmp>0 else -inf)
    f,g=other.as_integer_ratio()
    distance=abs(a*g-d*f)*c-abs(cmp)*g
    assert distance>0 or (distance==0 and (struct.pack('>d',value)[-1]&1)==0)
def ceil_norm(row):
    a=sum(t*t for t in row)
    k=isqrt(a)
    return k+(k*k<a)
def upper_ratio(a,d):
    u=a/d
    b,c=u.as_integer_ratio()
    return nextafter(u,inf) if b*d<a*c else u

def moments(features,y,n):
    assert features.shape==(264,7) and y.shape==(264,) and n in (200,264)
    rows,D=encode([[*x,1.,t] for x,t in zip(features,y,strict=True)])
    cols=list(zip(*rows[:n],strict=True))
    K=[[0]*9 for _ in range(8)]
    for i in range(8):
        for j in (*range(i+1),8):
            v=sum(a*b for a,b in zip(cols[i],cols[j],strict=True))
            K[i][j]=v
            if j!=8:K[j][i]=v
    assert K[7][7]==n*D*D
    return K,D,rows
def wire(K,D):
    out=[]
    for i,j in [(i,j) for i in range(8) for j in range(i+1)]+[(i,8) for i in range(8)]:
        x=K[i][j];g=gcd(x,D*D)
        out.append([str(x//g),(D*D//g).bit_length()-1])
    return hashlib.sha256(json.dumps(out,separators=(',',':')).encode()).hexdigest()
def geometry(K,D,rows,n):
    sums=[x//D for x in K[7][:7]]
    assert all(a*D==b for a,b in zip(sums,K[7][:7],strict=True))
    m=max(n*D,ceil_norm(sums),max(ceil_norm([n*a-b for a,b in zip(row[:7],sums,strict=True)]) for row in rows))
    l1=max(sum(map(abs,x[:8])) for x in rows)
    return n,sums,m,l1
def system(K,D,reg):
    p,q=reg.as_integer_ratio()
    assert p>=0 and (D*D)%q==0
    M=[row.copy() for row in K]
    shift=p*((D*D)//q)
    for i in range(7):M[i][i]+=shift
    return M

def bareiss(M):
    # SPD requires positive leading principal minors. No pivoting, no modular reconstruction.
    B=[r.copy() for r in M];prev=1
    for k in range(7):
        pivot=B[k][k]
        if pivot<=0:raise ValueError('positive definiteness not established')
        for i in range(k+1,8):
            x=B[i][k]
            for j in range(k+1,9):
                B[i][j],rem=divmod(pivot*B[i][j]-x*B[k][j],prev)
                if rem:raise ArithmeticError('non-exact elimination')
            B[i][k]=0
        prev=pivot
    d=B[-1][-2]
    if d<=0:raise ValueError('singular or indefinite')
    out=[0]*8
    for i in range(7,-1,-1):
        p=d*B[i][8]-sum(B[i][j]*out[j] for j in range(i+1,8))
        out[i],r=divmod(p,B[i][i])
        if r:raise ArithmeticError('non-exact back substitution')
    w=np.array([v/d for v in out],dtype=np.float64)
    if not np.isfinite(w).all():raise ArithmeticError('coefficient overflow')
    return w,out,d
def check_solution(M,ret):
    w,out,d=ret
    for r in M:assert sum(a*b for a,b in zip(r[:8],out,strict=True))==d*r[8]
    for a,x in zip(out,w,strict=True):nearest(float(x),a,d)
def rounded(K,D,reg):
    d=D*D
    m=np.array([[v/d for v in row] for row in K],dtype=np.float64)
    m.flat[0:63:10]+=reg
    return m[:,:8].copy(),m[:,8].copy()
def solve64(A,b):
    return np.linalg.solve(A,b)
def residual(M,D,w):
    p,q=exact_vector(w)
    f=D*D*q
    r=[sum(a*b for a,b in zip(row[:8],p,strict=True))-q*row[8] for row in M]
    return r,f,p,q
def refine(A,w,res):
    r,f,_,_=res
    return w-np.linalg.solve(A,np.array([a/f for a in r],dtype=np.float64))
def predict(features,w):
    a=features[:,0]*w[0]
    for k in range(1,7):a=a+features[:,k]*w[k]
    return a+w[7]
def eval_budget(D,p,q,l1):
    return D*q+l1*max(map(abs,p)),D*q*(1<<49)
def check_predict(rows,D,w,pred,geom):
    p,q=exact_vector(w);l1=geom[-1]
    a,d=eval_budget(D,p,q,l1)
    for row,v in zip(rows,pred,strict=True):
        x=sum(s*t for s,t in zip(row[:8],p,strict=True))
        m,n=float(v).as_integer_ratio()
        assert abs(m*q*D-n*x)*d<=a*q*D*n
def bound64(res,D,geom,reg):
    # Absolute coefficient and prediction error against the exact measured-feature minimizer.
    p,q=reg.as_integer_ratio()
    if p<=0:return None
    n,sums,m,l1=geom
    r,f,v,g=res
    u=ceil_norm([n*D*x-h*r[7] for x,h in zip(r[:7],sums,strict=True)])
    a=abs(r[7])*n*D*D*p+m*u*q
    b=n*n*D*D*f*p
    c,d=eval_budget(D,v,g,l1)
    return upper_ratio(a*d+b*c,b*d)
def bound_exact(answer,D,geom):
    w,num,den=answer;p,q=exact_vector(w)
    l1=geom[-1]
    a=l1*max(abs(a*den-b*q) for a,b in zip(p,num,strict=True))
    b=D*den*q
    c,d=eval_budget(D,p,q,l1)
    return upper_ratio(a*d+b*c,b*d)
def sufficient(upstream,bound,k):
    if bound is None or upstream>=1:return False
    u,v=float(upstream).as_integer_ratio()
    p,q=float(bound).as_integer_ratio()
    # (u0+r)/(1-u0) <= 10^-k.
    return (u*q+p*v)*(10**k)<=(v-u)*q
def choose(K,D,geom,reg,upstream,k,cache=None):
    if not sufficient(upstream,0.,k):return 'upstream',None
    M=system(K,D,reg)
    if reg>0:
        A,b=rounded(K,D,reg)
        try:
            w=solve64(A,b)
            res=residual(M,D,w)
            if sufficient(upstream,bound64(res,D,geom,reg),k):return 'float',w
            w=refine(A,w,res)
            if sufficient(upstream,bound64(residual(M,D,w),D,geom,reg),k):return 'refine',w
        except (np.linalg.LinAlgError,ArithmeticError,ValueError):pass
    answer=bareiss(M)
    if sufficient(upstream,bound_exact(answer,D,geom),k):return 'integer',answer[0]
    if cache is not None:cache.append(answer)
    return 'uncertified',None

def watch_once(rows,D,w,answer,pred=None):
    # Compute actual scaled errors versus the exact solution of the measured-feature design.
    num,den=answer[1:]
    p,q=exact_vector(w)
    best=(0,1)
    def update(a,b,c,d):
        nonlocal best
        y=abs(a*d-c*b)
        t=b*d+max(abs(a)*d,abs(c)*b)
        if y*best[1]>best[0]*t:best=(y,t)
    for a,c in zip(p,num,strict=True):update(a,q,c,den)
    if pred is not None:
        for row,value in zip(rows,pred,strict=True):
            a,b=float(value).as_integer_ratio()
            c=sum(x*t for x,t in zip(row[:8],num,strict=True))
            update(a,b,c,D*den)
    return upper_ratio(*best)
def dot_once(rows,D,w):
    p,q=exact_vector(w)
    den=q*D
    return np.array([sum(a*b for a,b in zip(r[:8],p,strict=True))/den for r in rows])
def verify_dot(rows,D,w,pred):
    p,q=exact_vector(w)
    for r,x in zip(rows,pred,strict=True):
        n=sum(a*b for a,b in zip(r[:8],p,strict=True))
        nearest(float(x),n,q*D)
def ultimate(K,D,geom,rows,features,reg,upstream,k):
    cache=[]
    name,w=choose(K,D,geom,reg,upstream,k,cache)
    if name!='uncertified':
        return name,None if w is None else predict(features,w)
    # This diagnostic branch intentionally retains the original arithmetic order for the cheaper prediction.
    ans,=cache
    w=ans[0]
    pred=predict(features,w)
    if sufficient(upstream,watch_once(rows,D,w,ans,pred),k):return 'checked',pred
    pred=dot_once(rows,D,w)
    if sufficient(upstream,watch_once(rows,D,w,ans,pred),k):return 'dot',pred
    return 'uncertified',None
