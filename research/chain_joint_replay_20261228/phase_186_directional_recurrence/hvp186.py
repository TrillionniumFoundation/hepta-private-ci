"""Public synthetic check of a quadratic functional of a two-state affine recurrence."""
from fractions import Fraction as F
from pathlib import Path
from hashlib import sha256
import json,platform
def need(v):
    if not v:raise ArithmeticError("finite derivative check")
def enc(v):return json.dumps(v,sort_keys=True,separators=(',',':')).encode()
def sha(v):return sha256(enc(v)).hexdigest()
def dataset(t):
    x=[F((i*19+7)%23-11,32) for i in range(5*t+2)]
    for i in range(t):
        x[5*i]+=F(5,8)
        x[5*i+3]+=F(1,2)
    d=[F((i*11+3)%13-6,32) for i in range(5*t+2)]
    return x,d
def add(a,b):return tuple(u+v for u,v in zip(a,b))
def mul(a,b):
    x,i,j,h=a
    y,k,l,z=b
    return x*y,i*y+x*k,j*y+x*l,h*y+i*l+j*k+x*z
def reference(x,d):
    # Coefficients of 1, e, t and e*t in Q[e,t]/(e^2,t^2).
    g=[];h=[];objective=None
    for axis in range(len(x)):
        u=[(a,int(i==axis),b,0)for i,(a,b)in enumerate(zip(x,d))]
        b,a=u[-2:]
        y=(0,0,0,0);z=y
        for i in range(0,len(x)-2,5):
            c,r,k,s,f=u[i:i+5]
            b,a=add(add(mul(c,b),mul(r,a)),k),add(mul(s,a),f)
            y=add(y,add(mul(a,a),mul(b,b)))
            z=add(z,add(a,b))
        v=add(y,mul(z,z))
        if objective is not None:need(v[0]==objective)
        objective=v[0]
        g.append(v[1]);h.append(v[3])
    return [objective]+g+h
def floating(torch,dtype,x,d,cut,detach):
    p=torch.tensor([float(z)for z in x],dtype=dtype,requires_grad=True)
    v=torch.tensor([float(z)for z in d],dtype=dtype)
    b,a=p[-2],p[-1]
    parts=[]
    for left,right in [(0,cut),(cut,(len(x)-2)//5)]:
        if detach and left>0:b,a=b.detach(),a.detach()
        values=[]
        for coeff in p[left*5:right*5].reshape(-1,5):
            u,w,z,r,s=coeff.unbind()
            b,a=u*b+w*a+z,r*a+s
            values.extend([b,a])
        if values:parts.append(torch.stack(values))
    y=torch.cat(parts)
    cost=y.square().sum()+y.sum().square()
    grad,=torch.autograd.grad(cost,p,create_graph=True)
    hvp,=torch.autograd.grad(grad@v,p)
    return [float(cost.detach())]+grad.detach().tolist()+hvp.detach().tolist()
def main():
    try:import torch
    except ModuleNotFoundError:torch=None
    data=dict(profile='public-quadratic-recurrence-v1',python=platform.python_version(),
         torch=None if torch is None else str(torch.__version__),device='cpu',records=[],training_steps=0)
    if torch is not None:torch.set_num_threads(1)
    for n in [1,3,8,17]:
        x,d=dataset(n)
        ref=reference(x,d)
        row=dict(steps=n,axes=len(x),integer_ratios=[[v.numerator,v.denominator] for v in ref],tests=[])
        if torch is not None:
            for dtype,tol in [(torch.float32,4e-5),(torch.float64,2e-12)]:
                for split in range(n):
                    out=floating(torch,dtype,x,d,split,False)
                    err=[float(abs(F.from_float(z)-r))for z,r in zip(out,ref)]
                    need(len(out)==len(ref) and max(err)<=tol)
                    m=len(x)
                    row['tests'].append([str(dtype),split,err[0],max(err[1:1+m]),max(err[1+m:]),sha(out)])
                if n>1:
                    out=floating(torch,dtype,x,d,n//2,True)
                    need(abs(out[0]-float(ref[0]))<=tol and any(abs(o-float(r))>tol for o,r in zip(out[1:],ref[1:])))
        data['records'].append(row)
    data['exact_sha']=sha([r['integer_ratios']for r in data['records']])
    raw=enc(data)
    with Path('hvp186.json').open('xb')as f:f.write(raw)
    print('result',len(raw),sha256(raw).hexdigest(),data['exact_sha'],data['torch'])
if __name__=='__main__':main()
