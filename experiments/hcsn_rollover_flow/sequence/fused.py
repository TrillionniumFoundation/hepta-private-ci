"""Causal dual-contact mixer and its discrete adjoint. CUDA FP32."""
import numpy as np
import torch
import triton
import triton.language as tl
from flow.kernel import LOOK, terms


@triton.jit
def _mix(X,Y,Table,DY,DX,H0,T:tl.constexpr,N:tl.constexpr,MODE:tl.constexpr,
         BWD:tl.constexpr,B:tl.constexpr):
    i=tl.program_id(0)*B+tl.arange(0,B)
    s=tl.full([B],0.,tl.float32)
    h=tl.full([B],0.,tl.float32)+H0
    ds=tl.full([B],0.,tl.float32)
    dh=tl.full([B],0.,tl.float32)
    for j in range(0,T):
        if BWD:
            t=T-1-j
            s=tl.load(Y+(t-1)*N+i,mask=t>0,other=0.)
        else:
            t=j
        idx=t*N+i
        u=tl.load(X+idx)
        if MODE==0 or MODE==3 or MODE==4:
            z=(s+0.1+8.)*256.
            k0=tl.maximum(0,tl.minimum(4095,tl.floor(z).to(tl.int32)))
            w=z-k0
            o=Table+8*k0
            a=tl.load(o)
            b=tl.load(o+1)
            c=tl.load(o+2)
            d=tl.load(o+3)
            e=tl.load(o+4)
            f=tl.load(o+5)
            g=tl.load(o+6)
            l=tl.load(o+7)
            k=a+w*(b+w*(c+w*d))
            r=1.5*(e+w*(f+w*(g+w*l)))
            dk=256.*(b+w*(2.*c+3.*w*d))
            dr=384.*(f+w*(2.*g+3.*w*l))
            if MODE==3:
                k=1.
                dk=0.
            if MODE==4:
                r=0.
                dr=0.
            if BWD:
                total=ds+tl.load(DY+idx)
                tl.store(DX+idx,0.45*total)
                ds=(1.-0.45*(k+s*dk+dr))*total+0.054*dr*dh
                dh=0.45*total+0.946*dh
            else:
                ns=s+0.45*(-k*s-r+h+u)
                s=tl.where((z>=0.) & (z<4096.),ns,float('nan'))
                h=h+0.054*(r-h)
                tl.store(Y+idx,s)
        elif MODE==1:
            if BWD:
                total=ds+tl.load(DY+idx)
                tl.store(DX+idx,0.45*total)
                ds=0.55*total
            else:
                s=0.55*s+0.45*u
                tl.store(Y+idx,s)
        else:
            if BWD:
                v=tl.load(Y+idx)
                q=tl.sigmoid(6.*(v-.3))
                slope=6.*q*(1.-q)
                total=ds+(tl.load(DY+idx)-.3*ds)*slope
                tl.store(DX+idx,total)
                ds=.8*total
            else:
                v=.8*s+u
                tl.store(Y+idx,v)
                s=v-.3*(v>.3).to(tl.float32)


class Recurrent(torch.autograd.Function):
    @staticmethod
    def forward(ctx,x,table,h0,kind):
        assert x.is_contiguous() and x.dtype==torch.float32 and x.ndim==3
        t,b,d=x.shape
        n=b*d
        assert n%64==0
        y=torch.empty_like(x)
        _mix[(n//64,)](x,y,table,x,y,h0,t,n,kind,False,64,num_warps=2)
        ctx.save_for_backward(x,y,table)
        ctx.kind,ctx.h0=kind,h0
        return (y>.3).float() if kind==2 else y

    @staticmethod
    def backward(ctx,dy):
        x,y,table=ctx.saved_tensors
        t,b,d=x.shape
        n=b*d
        dx=torch.empty_like(x)
        _mix[(n//64,)](x,y,table,dy.contiguous(),dx,ctx.h0,t,n,ctx.kind,True,64,num_warps=2)
        return dx,None,None,None


def init_table():
    return torch.as_tensor(LOOK,dtype=torch.float32,device='cuda'),float(terms(np.zeros(1),'hx',1.5)[1][0])


def verify_operator(table,h0):
    x=(.2*torch.randn(53,2,64,device='cuda')).requires_grad_()
    weight=torch.randn_like(x)
    errors=[]
    for m in range(5):
        init=0. if m==4 else h0
        fast=Recurrent.apply(x,table,init,m)
        dx=torch.autograd.grad(fast,x,weight)[0]
        s=torch.zeros_like(x[0])
        h=s+init
        ys=[]
        for u in x.unbind(0):
            if m==1:
                s=.55*s+.45*u
                y=s
            elif m==2:
                v=.8*s+u
                q=torch.sigmoid(6.*(v-.3))
                y=(v>.3).float()+(q-q.detach())
                s=v-.3*y
            else:
                z=(s+.1+8)*256
                i=z.long()
                a,b,c,d,e,f,g,l=table[i].unbind(-1)
                w=z-i
                k=a+w*(b+w*(c+d*w)) if m!=3 else 1.
                r=1.5*(e+w*(f+w*(g+l*w))) if m!=4 else 0.
                s,h=s+.45*(-k*s-r+h+u),h+.054*(r-h)
                y=s
            ys.append(y)
        ref=torch.stack(ys)
        grad=torch.autograd.grad(ref,x,weight)[0]
        err=[float((fast-ref).abs().max().detach()),float((dx-grad).norm()/grad.norm())]
        errors.append(err)
        assert max(err)<.0001,errors
    return errors
