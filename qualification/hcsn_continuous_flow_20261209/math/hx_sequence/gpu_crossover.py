"""Use one exact F32 stimulus tensor for comparing each implementation to F64."""
def crossover():
    dtype=torch.float32
    def tau(c):
        _,z,n,_,_=values(c)
        return -s*z/16+7*t*n/16
    def bank(dtype):
        g=torch.linspace(0,1,4097,device='cuda',dtype=dtype)
        c=torch.full_like(g,-.01)
        for i in range(6):
            k,_,_,kc,_=values(c)
            c=c-(k-L-d*g)/kc
        return tau(c)
    fast=bank(dtype)
    exact=bank(torch.float64)
    hi,hj=math.exp(-1.5*.03),math.exp(-1.5*.13)
    diff=hi-hj
    offsets=torch.linspace(-6.,6.,257,device='cuda',dtype=dtype)[None,:]
    slope=torch.linspace(float(fast[0])-.01,float(fast[-1])+.01,521,device='cuda',dtype=dtype)[:,None]
    Ai=hi*slope+offsets
    Aj=hj*slope+offsets
    def rank(A,B,tab):
        z=(hi*B-hj*A)/diff
        x=torch.sigmoid(z)*4096
        j=torch.clamp(x.long(),0,4095)
        return A-B-diff*(tab[j]+(x-j)*(tab[j+1]-tab[j]))
    def newton(A,h):
        c=torch.full_like(A,-.01)
        for i in range(8):
            k,z,n,kc,rho=values(c)
            v=torch.sigmoid(A+h*(s*z/16-7*t*n/16))
            dc=h*(-s*n*kc/16-7*t*n*1.5/(16*rho))
            c=c-(k-L-d*v)/(kc-d*v*(1-v)*dc)
        return torch.sigmoid(A-h*tau(c))
    def bisect(A,h):
        c1=torch.full_like(A,-.016)
        c2=torch.full_like(A,-.004)
        for _ in range(52):
            m=(c1+c2)/2
            side=(values(m)[0]-L)>d*torch.sigmoid(A-h*tau(m))
            c1=torch.where(side,m,c1)
            c2=torch.where(side,c2,m)
        c=(c1+c2)/2
        return torch.sigmoid(A-h*tau(c))
    d32=rank(Ai,Aj,fast)
    d64=rank(Ai.double(),Aj.double(),exact)
    b32=newton(Ai,hi)-newton(Aj,hj)
    b64=newton(Ai.double(),hi)-newton(Aj.double(),hj)
    truth=bisect(Ai.double(),hi)-bisect(Aj.double(),hj)
    guard=d32.abs()<2e-5
    residual64=d64.abs()<=1e-9
    corrected=torch.where(guard,torch.where(residual64,b64,d64),d32.double())
    def err(scores,eligible):
        return int((((scores>0)!=(truth>0)) & eligible).sum())
    discrepancies=(d32>0)!=(b32>0)
    out=dict(n=Ai.numel(),gpu=torch.cuda.get_device_name(),min_gap=float(truth.abs().min()),
          original=int(discrepancies.sum()),original_outside=int((discrepancies&~guard).sum()),
          eligible_guard=int(guard.sum()),full_double_fallback=int((guard&residual64).sum()),
          error={name:[err(x,True),err(x,~guard)] for name,x in [('newton32',b32),
                 ('compare32',d32),('newton64',b64),('compare64',d64),('guarded',corrected)]},
          finite=all(bool(torch.isfinite(x).all()) for x in [d32,d64,b32,b64,truth,corrected]))
    out['passed']=out['finite'] and out['min_gap']>1e-13 and out['error']['guarded'][0]==0 and out['error']['newton64'][0]==0
    return out
