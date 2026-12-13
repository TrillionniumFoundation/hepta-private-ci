"""T4 rank-only qualification on a synthetic crossing grid. No data input."""
import math,json,traceback
from pathlib import Path
import torch
b,D,K0=124.78092455642847,157.1181169481838,22.082536520544306
T=math.exp(-.309375)
L,d=23.088991992716107,3.073292719238651
s=.75/(d/4*7.105173036860523)
t=.75/(d/4*2.899531681072154)
def values(c):
    e=torch.exp(1.5*c)
    rho=1-T*e
    z=(b*torch.expm1(2.5*c)+2*D*torch.expm1(3.5*c))/1.5
    k=K0+(-2.5*b*torch.expm1(c)-3.5*D*torch.expm1(2*c))/1.5+T*z
    kc=-rho*(2.5*b*torch.exp(c)+7*D*torch.exp(2*c))/1.5
    return k,z,e/rho,kc,rho
def test(dtype):
    def fill(x):return torch.tensor(x,dtype=dtype,device='cuda')
    u,w=1/16,7/16
    def tau(c):
        _,z,n,_,_=values(c)
        return -u*s*z+w*t*n
    grid=torch.linspace(0,1,4097,device='cuda',dtype=dtype)
    c=torch.full_like(grid,-.01)
    for i in range(6):
        k,_,_,kc,_=values(c)
        c=c-(k-L-d*grid)/kc
    bank=tau(c)
    # Perturb a pair of adjusted scores about their crossing. Both scores
    # get the same additive shift, which a static readout cannot detect.
    hi,hj=math.exp(-1.5*.03),math.exp(-1.5*.13)
    diff=hi-hj
    offsets=torch.linspace(-6.,6.,257,device='cuda',dtype=dtype)[None,:]
    slope=torch.linspace(float(bank[0])-.01,float(bank[-1])+.01,521,device='cuda',dtype=dtype)[:,None]
    Ai=hi*slope+offsets
    Aj=hj*slope+offsets
    def physical(A,h):
        c=torch.full_like(A,-.01)
        for i in range(8):
            k,z,n,kc,rho=values(c)
            v=torch.sigmoid(A+h*(u*s*z-w*t*n))
            dc=h*(-u*s*n*kc-w*t*n*1.5/rho)
            c=c-(k-L-d*v)/(kc-d*v*(1-v)*dc)
        v=torch.sigmoid(A-h*tau(c))
        return v,float((values(c)[0]-L-d*v).abs().max())
    p,r=physical(Ai,hi)
    q,sr=physical(Aj,hj)
    zstar=(hi*Aj-hj*Ai)/diff
    index=torch.sigmoid(zstar)*4096
    i=torch.clamp(index.long(),0,4095)
    delta=Ai-Aj-diff*(bank[i]+(index-i)*(bank[i+1]-bank[i]))
    ambiguous=delta.abs()<(1e-9 if dtype==torch.float64 else 2e-5)
    wrong=(delta>0)!=(p>q)
    return dict(dtype=str(dtype),pairs=p.numel(),uncertain=int(ambiguous.sum()),
                unguarded_mismatch=int(wrong.sum()),outside_guard_mismatch=int((wrong&~ambiguous).sum()),
                middle_mismatch=int((((Ai-Aj)>diff*bank[2048])!=(p>q)).sum()),
                reversal_rows=int(((p[:,0]>q[:,0])!=(p[:,-1]>q[:,-1])).sum()),
                cost_residual=max(r,sr),finite=bool(torch.isfinite(p+q+delta).all()))
ans=dict(schema='hcsn.geometry.rank.cuda.v1',passed=False)
try:
    ans['device']=torch.cuda.get_device_name(0)
    ans['torch']=str(torch.__version__)
    ans['rows']=[test(torch.float64),test(torch.float32)]
    z=ans['rows'][0]
    ans['passed']=bool(z['finite'] and z['cost_residual']<1e-10 and z['outside_guard_mismatch']==0 and z['reversal_rows']>0)
except Exception:
    ans['error']=traceback.format_exc()
Path('rank_result.json').write_text(json.dumps(ans,allow_nan=False)+'\n')
print(json.dumps(ans,allow_nan=False))
