"""Strengthen attention, and evaluate the two same-contract loss operators on GPU."""
from solution import contract,pair,PANELS
import cuda_hx
from scipy.interpolate import CubicHermiteSpline

base_tables=tables
tags=("A","B","leak","rope","wide","alibi")

def extra_tables():
    out={}
    grid=np.arange(5121)/1024
    for key in ("A","B"):
        h,q=contract(**PANELS[key])
        y,p,dy,dp=pair(h,q,grid)
        curve=CubicHermiteSpline(grid,np.stack((y,p),1),np.stack((dy,dp),1))
        c=torch.as_tensor(curve.c.transpose(1,0,2).copy(),device="cuda",dtype=torch.float32)
        out[key]=(c,tuple(map(float,curve(.32))))
    out["leak"]=(base_tables()[1],(float(flow.C0),float(flow.P0)))
    return out

def rotate(t,f):
    pairs=t.unflatten(-1,(-1,2))
    a,b=pairs.unbind(-1)
    c,s=f
    return torch.stack((a*c-b*s,a*s+b*c),-1).flatten(-2)

OriginalMixer=Mixer
class NewMixer(OriginalMixer):
    def __init__(self,tag,tbl):
        if tag in ("A","B","leak"):
            t,(flow.C0,flow.P0)=tbl[tag]
            super().__init__(tag,(t,t))
            return
        nn.Module.__init__(self)
        self.tag=tag
        self.norm=nn.LayerNorm(D)
        self.ff=nn.Sequential(nn.LayerNorm(D),nn.Linear(D,D*2),nn.GELU(),nn.Linear(D*2,D))
        self.nh=4 if tag=="wide" else 3
        self.qkv=nn.Linear(D,self.nh*32*3,bias=False)
        self.out=nn.Linear(self.nh*32,D,bias=False)
        pos=torch.arange(T,dtype=torch.float32)
        if tag=="alibi":
            dist=pos[None,:]-pos[:,None]
            bias=torch.tensor([1.,.25,.0625])[:,None,None]*dist
            self.register_buffer("bias",bias.masked_fill(dist>0,-torch.inf))
        else:
            omega=10000.**(-torch.arange(16)/16)
            angle=pos[:,None]*omega
            self.register_buffer("cs",torch.cos(angle))
            self.register_buffer("sn",torch.sin(angle))
    def forward(self,x):
        if self.tag in ("A","B","leak"):
            return super().forward(x)
        z=self.norm(x)
        q,k,v=(a.reshape(len(z),z.size(1),self.nh,32).transpose(1,2)
               for a in self.qkv(z).chunk(3,-1))
        if self.tag=="alibi":
            y=F.scaled_dot_product_attention(q,k,v,attn_mask=self.bias)
        else:
            f=(self.cs,self.sn)
            y=F.scaled_dot_product_attention(rotate(q,f),rotate(k,f),v,is_causal=True)
        x=x+self.out(y.transpose(1,2).reshape(len(z),z.size(1),self.nh*32))
        return x+self.ff(x)

Mixer=NewMixer
tables=extra_tables
