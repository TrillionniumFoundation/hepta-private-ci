"""Interval proof of distinct reachable histories with *exactly* equal visible summaries."""
import argparse
import os
import json
import flint
from flint import arb as A, arb_mat as M

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--bits',type=int,default=384)
    bits=parser.parse_args().bits
else:
    bits=int(os.environ.get('HCSN_ARB_BITS','384'))
flint.ctx.prec=bits
# Pricing constants are initialized at the requested precision.
from analytic_prices import Prices, MU, VAR

N, DT, TARGET = 12, A('.25'), A('.30')
HIST = [A(x) for x in ('-.41','.35','-.48','.55','-.25')]
P = len(HIST)

def dot(x,y):
    return sum((a*b for a,b in zip(x,y,strict=True)),A(0))

def bfun(z):
    # All drift-distance products along the chosen path are bounded away from zero.
    assert not z.contains(0)
    if os.environ.get("HCSN_ARB_FLUX")=="reference":
        if abs(z)<A(".01"):
            return (1-z/2+z**2/12-z**4/720+z**6/30240,
                    -A(1)/2+z/6-z**3/180+z**5/5040)
        assert abs(z)>A(".01")
    em=z.expm1()
    return z/em, (em-z*z.exp())/(em**2)

def transition(drift,x):
    zero = A(0)
    faces = [zero]+[(a+b)/2 for a,b in zip(x[:-1],x[1:])]+[x[-1]+(x[-1]-x[-2])/2]
    diff=VAR/2; dim=N+1
    q=M(dim,dim); dq=M(dim,dim)
    for i in range(1,dim):
        vol=faces[i]-faces[i-1]
        for j in (i-1,i+1):
            if j>=dim:
                continue
            destination=zero if j==0 else x[j-1]
            dx=abs(destination-x[i-1])
            sign=1 if j<i else -1
            b,bp=bfun(sign*drift*dx/diff)
            rate=diff*b/(vol*dx); deriv=sign*bp/vol
            q[i,j]=rate; q[i,i]-=rate
            dq[i,j]=deriv; dq[i,i]-=deriv
    block=M(2*dim,2*dim)
    for i in range(dim):
        for j in range(dim):
            block[i,j]=block[i+dim,j+dim]=q[i,j]*DT
            block[i,j+dim]=dq[i,j]*DT
    e=block.exp()
    return (M([[e[i,j] for j in range(dim)] for i in range(1,dim)]),
            M([[e[i,j+dim] for j in range(dim)] for i in range(1,dim)]))

def path(controls, coordinates):
    count=len(coordinates)
    zero=A(0); one=A(1)
    grid=[A('.015')+i*(A('1.30')-A('.015'))/(N-1) for i in range(N)]
    reset=[zero]*N
    hi=next(i for i,x in enumerate(grid) if x>TARGET)
    reset[hi]=(TARGET-grid[hi-1])/(grid[hi]-grid[hi-1]); reset[hi-1]=1-reset[hi]
    base=Prices(A('61.68'))
    low,high=[Prices(A('61.68')*k) for k in (A('.72'),A('1.28'))]
    wg=(high.wall-low.wall)/(2*base.wall)
    tables_lo=[low.quotes(x) for x in grid]; tables_hi=[high.quotes(x) for x in grid]
    quote=M([[(l[j]+h[j])/2 for j in range(2)] for l,h in zip(tables_lo,tables_hi)])
    slope=M([[(h[j]-l[j])/2 for j in range(2)] for l,h in zip(tables_lo,tables_hi)])
    gain=(one+A('-1.5').exp()).log()
    z=M([[zero]+reset]); dz=M(count,N+1)
    e=M([reset])*quote; de=M(count,2)
    prev=zero; dprev=[zero]*count
    for t,s in enumerate(controls+[zero,zero]):
        ds=[A(int(k==t)) for k in coordinates]
        mark=(1+wg*s).log(); dm=[wg*d/(1+wg*s) for d in ds]
        p=M([[z[0,i+1] for i in range(N)]])
        dp=M([[dz[k,i+1] for i in range(N)] for k in range(count)])
        live=sum(p.entries()); center=dot(p.entries(),grid)/live
        assert live>0 and e[0,0]>0 and e[0,1]>0
        dc=[dot([dp[k,i] for i in range(N)],[v-center for v in grid])/live for k in range(count)]
        h0,h1=(v.tanh() for v in (e[0,0]/20,e[0,1]/20))
        drift=MU-A('.7')*s+gain*(h0*(TARGET-center)-h1)+(prev-mark)/DT
        dmu=[-A('.7')*ds[k]+gain*((1-h0**2)*de[k,0]*(TARGET-center)/20-h0*dc[k]
                   -(1-h1**2)*de[k,1]/20)+(dprev[k]-dm[k])/DT for k in range(count)]
        tr,frechet=transition(drift,grid)
        nz=p*tr; ndz=dp*tr+M([[v] for v in dmu])*(p*frechet)
        for i,w in enumerate(reset):
            nz[0,i+1]+=z[0,0]*w
            for k in range(count):
                ndz[k,i+1]+=dz[k,0]*w
        z,dz=nz,ndz
        p=M([[z[0,i+1] for i in range(N)]])
        dp=M([[dz[k,i+1] for i in range(N)] for k in range(count)])
        qt=quote+slope*s
        e=p*qt; de=dp*qt+M([[v] for v in ds])*(p*slope)
        if t==len(controls):
            live=sum(p.entries()); center=dot(p.entries(),grid)/live
            dc=[dot([dp[k,i] for i in range(N)],[v-center for v in grid])/live for k in range(count)]
            rows=[[dz[k,0] for k in range(count)],dc,[de[k,0] for k in range(count)],[de[k,1] for k in range(count)]]
            summary=[z[0,0],center,e[0,0],e[0,1]]
        prev,dprev=mark,dm
    rows.append([dz[k,0] for k in range(count)])
    return summary,z[0,0],rows

def run():
    summary,fire,rows=path(HIST,list(range(P)))
    determinant=M(rows).det()
    assert determinant<A('-0.00000088') and determinant>A('-0.00000089')
    return {'arithmetic':'Arb enclosing real balls','python_flint':flint.__version__,
            'precision_bits':bits,'history_controls':[v.str(10) for v in HIST],
            'summary':[v.str(22) for v in summary],'next_firing':fire.str(22),
            'determinant':determinant.str(30),'jacobian':[[v.str(25) for v in row] for row in rows]}
if __name__=='__main__':
    print(json.dumps(run(),indent=2))
