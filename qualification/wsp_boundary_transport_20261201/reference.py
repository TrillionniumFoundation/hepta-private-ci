"""Independent exact arithmetic and source-basis transport reconstruction."""
from fractions import Fraction as F
import ctypes
import math
import struct


def source_qvi_parameters(raw):
    # Independently repeat the source's F32 transforms and 56-step F64 bracket.
    def f32(x):
        return struct.unpack('<f', struct.pack('<f', x))[0]
    tanhf = ctypes.CDLL(None).tanhf
    tanhf.argtypes = [ctypes.c_float]
    tanhf.restype = ctypes.c_float
    drive, raw_cost, absolute = raw
    drive, raw_cost = f32(drive), f32(raw_cost)
    mu = f32(f32(-.2)+f32(f32(.15)*tanhf(drive)))
    shifted = f32(raw_cost+f32(f32(.15)*drive))
    cost = f32(f32(.15)+f32(f32(.02)*tanhf(shifted)))
    sigma, rho = .55, .3
    root = math.sqrt(mu*mu+2.*rho*sigma*sigma)
    k = (mu+root)/(sigma*sigma) if mu >= 0 else 2.*rho/(root-mu)
    slope = .8/rho
    intercept = .8*mu/(rho*rho)-.25/rho
    amplitude = slope/k
    eta = math.exp(-3.*math.log1p(rho*.2/3.))
    def residual(boundary):
        return slope*boundary+intercept+amplitude+cost-eta*(slope*absolute+intercept+amplitude*math.exp(-k*(absolute-boundary)))
    low, high = absolute-8., absolute-1e-4
    assert residual(low) < 0 < residual(high)
    for _ in range(56):
        mid = (low+high)/2.
        if residual(mid) < 0:
            low = mid
        else:
            high = mid
    return [mu, (low+high)/2., cost, absolute]

def exact_solve(matrix,r):
    n=len(r);a=[[F(matrix[i*n+j]) for j in range(n)]+[F(r[i])] for i in range(n)]
    for k in range(n):
        pivot=next(i for i in range(k,n) if a[i][k]);a[k],a[pivot]=a[pivot],a[k]
        div=a[k][k];a[k]=[v/div for v in a[k]]
        for i in range(n):
            if i!=k and a[i][k]:
                factor=a[i][k];a[i]=[v-factor*u for v,u in zip(a[i],a[k])]
    return [row[-1] for row in a]

def coefficients(p):
    mu,boundary,cost,absolute=p;h=2./6.;sigma=.55;rho=.3
    centers=[(i*h+(i+1)*h)/2 for i in range(6)]
    diffusion=sigma*sigma/(2*h*h)
    left=[max(-mu,0.)/h+diffusion]*6;right=[max(mu,0.)/h+diffusion]*6
    left[0]+=diffusion;right[5]+=diffusion
    g=[0.]*100
    for i in range(6):
        g[i*10+i]=-left[i]-right[i]
        if i:g[i*10+i-1]=left[i]
        if i<5:g[i*10+i+1]=right[i]
    g[55]+=right[5];g[6]=left[0]
    for i in range(6,9):g[i*10+i]=-15.
    g[67]=15.;g[78]=15.
    for j in range(6):g[80+j]=15.*min(1.,max(0.,1.-abs(absolute-boundary-centers[j])/h))
    reward=[0.]*10
    for i in range(6):reward[i]=.8*(boundary+centers[i])-.25
    reward[0]-=cost*left[0]
    return [(.3 if k//10==k%10 else 0.)+(-1.)*g[k] for k in range(100)],reward

class Reader:
    def __init__(self,b):self.b=b;self.at=0
    def take(self,n):
        x=self.b[self.at:self.at+n];assert len(x)==n;self.at+=n;return x
    def word(self):return struct.unpack('<I',self.take(4))[0]
    def nums(self,n):return list(struct.unpack('<'+'d'*n,self.take(8*n)))
    def bands(self,n):
        x=self.nums(n*2);return list(zip(x[::2],x[1::2]))
