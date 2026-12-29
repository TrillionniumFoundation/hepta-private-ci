"""Public synthetic scalar relaxation reference for fixed-point implementations."""
from decimal import Decimal as D, localcontext
import base64,hashlib,json,zlib

F=1<<102
S=1<<62
MAX=(1<<64)-1

def round_even(a,b):
    c,r=divmod(a,b)
    return c+int(r+r>b or (r+r==b and c%2==1))

def coef(rate,dt):
    if rate>(64*F)//dt:return 0
    z=round_even(rate*dt,1<<48)
    a=S
    for k in range(14,0,-1):
        a=S-round_even(a*z,k*S)
    for _ in range(8):a=round_even(a*a,S)
    return a

def inputs():
    for dt in (1,2,3,999,1000,1000000,86400000000,10**12,MAX):
        for power in range(128):
            for r in (2**power-1,2**power,2**power+1):
                if r:yield r,dt
        for k in range(65):
            r=k*F//dt
            for val in (r-1,r,r+1):
                if val>0:yield val,dt

def execute():
    with localcontext() as ctx:
        ctx.prec=80
        worst=D(0)
        pair=None
        digest=hashlib.sha256()
        data=hashlib.sha256()
        rows=positive=rounded=0
        for r,t in inputs():
            a=coef(r,t)
            x=D(r*t)/D(F)
            b=(-x).exp() if x<256 else D(0)
            err=abs(b-D(a)/S)
            if err>worst:worst,pair=err,[str(r),t]
            if not 0<=a<=S or err>D('1.1e-16'):raise ArithmeticError
            digest.update(f"{a}\n".encode())
            data.update(f"{r} {t}\n".encode())
            rows+=1
            positive+=int(x>0)
            rounded+=int(a==S)
        return dict(input_sha=data.hexdigest(),output_sha=digest.hexdigest(),
                    rows=rows,worst=str(worst),at=pair,positive=positive,unity=rounded)

if __name__=='__main__':
    x=json.dumps(execute(),sort_keys=True,separators=(',',':')).encode()
    with open('euler377.b64','xb') as f:
        f.write(base64.b64encode(zlib.compress(x,9)))
