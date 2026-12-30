"""Construct a two-bit splitter from the fixed observation and target tables."""
from fractions import Fraction as F
from pathlib import Path
import json, sys
Q=1<<24
def transpose(a):return list(map(list,zip(*a)))
def multiply(a,b):return [[sum(x*y for x,y in zip(row,col))for col in transpose(b)]for row in a]
def scaled(a):return [[F(x,Q)for x in row]for row in a]
def invert(m):
    n=len(m)
    a=[row+[F(i==j)for j in range(n)]for i,row in enumerate(m)]
    for k in range(n):
        i=max(range(k,n),key=lambda j:abs(a[j][k]))
        assert a[i][k]
        a[i],a[k]=a[k],a[i]
        t=a[k][k]
        a[k]=[x/t for x in a[k]]
        for i in range(n):
            if i==k:continue
            r=a[i][k]
            a[i]=[x-r*y for x,y in zip(a[i],a[k])]
    return [row[n:] for row in a]
def err(row):return max(map(abs,row))
def quantmax(a):return max(err(row) for row in a)
def q(z):return (2*z.numerator*Q+z.denominator)//(2*z.denominator)
def rq(a):return [[q(x)for x in r]for r in a]
def roundq(z):return (z+Q//2)//Q
def read(C,p):return [roundq(sum(x*y for x,y in zip(row,p)))for row in C]
def witness(M,target,columns):
    n=len(M[0]);k=len(M)
    ids=columns+[columns[0]+n]
    def signed(j,t):return t[j%n] if j<n else -t[j%n]
    A=[[signed(j,t) for t in M]+[F(1)]for j in range(2*n)]
    c=[signed(j,target)for j in range(2*n)]
    # Dual variables are positive and negative masses at the finite vertices.
    for trial in range(320):
        basis=[A[j]for j in ids];inv=invert(basis)
        x=inv[-1];assert min(x)>=0
        y=[sum(a*c[i]for a,i in zip(row,ids))for row in inv]
        score=lambda j:sum(a*b for a,b in zip(A[j],y))
        enter=max((c[j]-score(j),-j,j)for j in range(2*n) if j not in ids)
        enter=enter[-1]if enter[0]>0 else None
        if enter is None:
            assert all(x[j]>=0 for j in range(k+1))
            assert all(sum(x[i]*A[j][col] for i,j in enumerate(ids))==int(col==k) for col in range(k+1))
            assert y[-1]==sum(x[i]*c[j]for i,j in enumerate(ids))
            approx=multiply([y[:-1]],M)[0]
            residual=[a-b for a,b in zip(target,approx)]
            assert err(residual)==y[-1]
            return y[:-1],residual,y[-1],trial
        d=multiply([A[enter]],inv)[0]
        i=min((x[v]/d[v],j,v)for v,j in enumerate(ids)if d[v]>0)[-1]
        ids[i]=enter
    raise ValueError('iteration limit')

def vertices(C,lo,hi):
    out=[[(i,F(1))] for i,v in enumerate(C) if lo<=v<=hi]
    for h in (lo,hi):
        for i,x in enumerate(C):
            for j,y in enumerate(C):
                if x>=h or y<=h:continue
                a=F(y-h,y-x)
                out.append([(i,a),(j,1-a)])
    return out
def restrict(M,V):
    return [[sum(c*row[j]for j,c in point) for point in V]for row in M]
def independent_rows(M):
    a=[row[:] for row in M];columns=[]
    for k in range(len(a)):
        j=max(range(len(a[k])),key=lambda j:abs(a[k][j]))
        assert a[k][j]
        columns.append(j)
        for i in range(k+1,len(a)):
            t=a[i][j]/a[k][j]
            a[i]=[z-t*x for z,x in zip(a[i],a[k])]
    return columns
def solve(w):
    B=transpose(w['columns_B']);T=transpose(w['columns_T'])
    M=scaled(B);Y=scaled(T)
    _,r,rho,_=witness(M,Y[11],[28,2,15,20,9,32,23])
    C=[q(x/rho)for x in r]
    assert err(C)<=Q
    results=[]
    for sign in range(4):
        edges=[-Q,-3*Q//8,0,3*Q//8,Q]
        lo=edges[sign];hi=edges[sign+1]
        V=vertices(C,lo,hi)
        R=restrict(M,V);Z=restrict(Y,V)
        cols=independent_rows(R)
        dec=[];est=[]
        for i,t in enumerate(Z):
            if i<6:
                dec.append([Q*int(j==i+1) for j in range(7)])
                est.append(0.0)
            elif 12<=i<=14:
                dec.append(dec[i-3]);est.append(est[i-3])
            else:
                d,_,radius,_=witness(R,t,cols)
                dec.append([q(v)for v in d]);est.append(float(radius*Q))
        assert quantmax(dec)<2**31
        U=multiply(dec,B)
        delta=[[Q*a-b for a,b in zip(row,u)] for row,u in zip(T,U)]
        rb=restrict(delta,V)
        bounds=[int(F(err(row),Q)+F(sum(map(abs,d)),2*Q)+F(1))for row,d in zip(rb,dec)]
        assert Q*max(sum(map(abs,row))for row in dec)+Q//2<2**63
        results.append(dict(symbol=sign,lo=lo,hi=hi,vertices=len(V),coeff=dec,continuous_ticks=est,bounds=bounds))
    return dict(Q=Q,gate=C,branches=results,worst=max(max(r['bounds'])for r in results))

if __name__=='__main__':
    w=json.loads(Path(__file__).with_name('history_observation.json').read_bytes())['fit53']['quantized']
    z=solve(w)
    if len(sys.argv)>1:
        with Path(sys.argv[1]).open('x')as f:json.dump(z,f,separators=(',',':'));f.write('\n')
    print(json.dumps({'worst':z['worst'],'bounds':[b['bounds']for b in z['branches']]}))
