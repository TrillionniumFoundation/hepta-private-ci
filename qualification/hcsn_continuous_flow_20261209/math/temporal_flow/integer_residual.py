"""A posteriori residual bounds via exact products of packed integers."""
import numpy as np


def multiply(x,y):
    """First n coefficients of signed integer convolution."""
    n=len(x)
    if not n==len(y):raise ValueError('length')
    a,b=max(map(abs,x)),max(map(abs,y))
    if not a*b:return [0]*n
    width=((4*n*a*b).bit_length()+7)//8
    def pack(X,T):
        return int.from_bytes(b''.join((v+T).to_bytes(width,'little') for v in X),'little')
    prod=(pack(x,a)*pack(y,b)).to_bytes(2*n*width,'little')
    out=[]
    sx=sy=0
    for i in range(n):
        start=i*width
        c=int.from_bytes(prod[start:start+width],'little')
        sx+=x[i]
        sy+=y[i]
        out.append(c-b*sx-a*sy-(i+1)*a*b)
    return out


def check(model,bits=96):
    """Bound error to the exact solve of already computed coefficients."""
    F=1<<bits
    def q(x):
        if not np.isfinite(x).all():raise ValueError('nonfinite input')
        return [round(float(v)*F) for v in x]
    a,b,x,f=map(q,[model.a,model.inv,model.J,model.f[:,0]])
    n=len(a)
    na,nb,nx=[sum(map(abs,col)) for col in [a,b,x]]
    u=multiply(a,b)
    u[0]-=F*F
    rho=sum(map(abs,u))+n*(na+nb)+n*n
    if rho>=F*F:
        return dict(passed=False,reason='inverse residual above 1')
    v=multiply(a,x)
    residual=max(abs(y-z*F) for y,z in zip(v,f))+na+nx+n+F
    numerator=(nb+n)*residual
    denominator=F*(F*F-rho)
    return dict(bits=bits,inverse_defect_bound=rho/(F*F),
          rate_residual_bound=residual/(F*F),solution_bound=numerator/denominator,
          numerator=str(numerator),denominator=str(denominator),
          passed=bool(numerator*10**8<denominator))

