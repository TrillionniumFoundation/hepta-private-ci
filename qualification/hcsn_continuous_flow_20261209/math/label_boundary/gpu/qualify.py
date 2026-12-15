"""Code-only GPU qualification. No external inputs or uploaded data."""
import json, time, math, traceback
from pathlib import Path
import torch
# Frozen financial constants from the original deterministic cell for the
# negative-drift family (r=3/32, delta=5/64, sigma=.25, recovery=.1).
b,A,D,K0=124.78092455642847,292.67810563519737,157.1181169481838,22.082536520544306
g,e=1.5,2.
a,tau,r=.2,.1,.09375
T=math.exp(-r*tau-g*a)
L,d=23.088991992716107,3.073292719238651
sE=.75/(d/4*7.105173036860523)
sN=.75/(d/4*2.899531681072154)
terms=((1.,-b*(1+g)/g),(e,-D*(e+g)/g),(1+g,T*b/g),(e+g,T*e*D/g))
def cost(c):
    return K0+sum(k*torch.expm1(p*c) for p,k in terms)
def fields(c,f,h):
    z=(b*torch.expm1((1+g)*c)+e*D*torch.expm1((e+g)*c))/g
    n=torch.exp(g*c)/(1.-T*torch.exp(g*c))
    return sE*(f+h*z),-sN*h*n
def integrals(c,f,h):
    base=-.004
    # integrate E(x)+exp(-gx)*[-A+sum of powers], anchored at K_low.
    # k_i terms give K'(c). All multipliers below are fixed scalar constants.
    out=f*((cost(c)-L)/d)
    rem=0.
    for p,k in terms:
        group=0.
        for i,q in ((0.,-A),(1+g,b/g),(e+g,e*D/g)):
            group=group+q*math.exp((i+p)*base)*torch.expm1((i+p)*(c-base))/(i+p)
        rem=rem+k*p*group
    ce,cn=fields(c,f,h)
    ce0,_=fields(torch.full_like(c,base),f,h)
    return sE*(out+h*rem/d),sN*(ce-ce0)/(d*sE)
def eq(z,u,w,f,h):
    c=torch.full_like(z,-.01)
    for _ in range(8):
        E,N=fields(c,f,h)
        p=torch.sigmoid(z+u*E+w*N)
        rho=1-T*torch.exp(g*c)
        Q=(1+g)*b*torch.exp(c)+e*(e+g)*D*torch.exp(e*c)
        kc=-rho*Q/g
        Ec=sE*(N/sN)*kc
        Nc=N*g/rho
        c=c-(cost(c)-L-d*p)/(kc-d*p*(1-p)*(u*Ec+w*Nc))
    E,N=fields(c,f,h)
    zf=z+u*E+w*N
    v=torch.sigmoid(zf)
    return c,v,zf
def loss(z,u,w,f,h,y):
    c,v,zf=eq(z,u,w,f,h)
    y_c=torch.where(y>0,torch.full_like(y,-.016),torch.full_like(y,-.004))
    i,j=integrals(c,f,h);iy,jy=integrals(y_c,f,h)
    dz,du,dw=v-y,i-iy,j-jy
    value=z*dz+u*du+w*dw+torch.nn.functional.softplus(zf)-v*zf
    return value,(dz,du,dw),c,v
def run(dtype):
    kw=dict(device='cuda',dtype=dtype)
    index=torch.arange(648,device='cuda')
    f=torch.tensor([.6140416188454034,4.120084408338455,10.251248512052777],**kw)[index%3]
    h=torch.exp(-g*torch.tensor([.03,.08,.13],**kw)[index%3])
    z=torch.linspace(-5.,5.,648,**kw)
    u=torch.tensor([.0625,.25,.4375,.0625,.875,.20],**kw)[(index//3)%6]
    w=torch.tensor([.0625,.25,.4375,.875,.0625,.5],**kw)[(index//3)%6]
    y=((index//18)%2).to(dtype)
    for p in [z,u,w]: p.requires_grad_(True)
    torch.cuda.synchronize();start=time.perf_counter()
    obj,explicit,c,v=loss(z,u,w,f,h,y)
    ad=torch.autograd.grad(obj.sum(),(z,u,w))
    torch.cuda.synchronize();elapsed=time.perf_counter()-start
    row=dict(dtype=str(dtype),rows=len(y),wall_with_autograd=elapsed)
    with torch.no_grad():
        row['grad_abs']=[float((aa-bb).abs().max()) for aa,bb in zip(explicit,ad)]
        row['cost_abs']=float((cost(c)-L-d*v).abs().max())
        row['objective_min']=float(obj.min())
        row['range']=[float(c.min()),float(c.max())]
        row['finite']=all(bool(torch.isfinite(x).all()) for x in [obj,c,v,*explicit,*ad])
        row['sample']=[[float(q[j]) for q in (z,u,w,y,obj,c,v,*explicit,*ad)] for j in [0,160,323,477,647]]
        if dtype==torch.float64:
            step=1e-5
            fd=[]
            for j in range(3):
                left,right=[q.detach().clone() for q in (z,u,w)],[q.detach().clone() for q in (z,u,w)]
                left[j]-=step;right[j]+=step
                num=(loss(*right,f,h,y)[0]-loss(*left,f,h,y)[0])/(2*step)
                fd.append(float((num-explicit[j]).abs().max()))
            row['fd_abs']=fd
            row['passed']=row['finite'] and row['cost_abs']<5e-11 and max(row['grad_abs'])<1e-9 and max(fd)<3e-7 and row['objective_min']>=-1e-10
        else:
            row['diagnostic_only']=True
    return row
result=dict(schema='hcsn.gpu.envelope.negative-drift.v1',torch_version=str(torch.__version__),cuda_available=torch.cuda.is_available(),qualification_device='cuda',rows=[])
try:
    if not result['cuda_available']:raise RuntimeError('CUDA required for this protocol')
    result['device']=torch.cuda.get_device_name(0)
    for dtype in [torch.float64,torch.float32]:
        result['rows'].append(run(dtype))
    result['passed']=result['rows'][0]['passed']
except Exception as exc:
    result.update(passed=False,exception=str(exc),trace=traceback.format_exc())
Path('qualification_result.json').write_text(json.dumps(result,allow_nan=False)+'\n')
print(json.dumps(dict(passed=result['passed'],count=len(result['rows']))))
