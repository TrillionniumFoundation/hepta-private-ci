"""Analytic reverse/forward-mode boundary-port derivatives, including exact ties."""
import json
from pathlib import Path
import torch


def one_sided_linear(x, positive):
    a=positive(torch.asinh(x))
    equity=4*torch.sinh(a/2).square()
    return equity/2-torch.expm1(-a)


def linear_forward(x, positive):
    return one_sided_linear(x,positive)-one_sided_linear(-x,positive)


def quadratic_forward(x,positive):
    a=2*torch.asinh(x/2)
    return 4*(torch.sinh(positive(a)/2).square()+torch.sinh(positive(-a)/2).square())


def clamp(x):
    return torch.clamp_min(x,0)


class LinearBoundary(torch.autograd.Function):
    generate_vmap_rule=True

    @staticmethod
    def forward(x):
        return linear_forward(x,clamp)

    @staticmethod
    def setup_context(ctx,inputs,output):
        x,=inputs
        ctx.save_for_backward(x)
        ctx.save_for_forward(x)

    @staticmethod
    def jvp(ctx,dx):
        x,=ctx.saved_tensors
        return dx*(1+0*x)

    @staticmethod
    def backward(ctx,cotangent):
        x,=ctx.saved_tensors
        return cotangent*(1+0*x)


class QuadraticBoundary(torch.autograd.Function):
    generate_vmap_rule=True

    @staticmethod
    def forward(x):
        return quadratic_forward(x,clamp)

    @staticmethod
    def setup_context(ctx,inputs,output):
        x,=inputs
        ctx.save_for_backward(x)
        ctx.save_for_forward(x)

    @staticmethod
    def jvp(ctx,dx):
        x,=ctx.saved_tensors
        return 2*x*dx

    @staticmethod
    def backward(ctx,cotangent):
        x,=ctx.saved_tensors
        return 2*x*cotangent


def audit(device,dtype):
    x=torch.tensor([-2.,-.1,-1e-7,0.,1e-7,.1,2.],dtype=dtype,device=device)
    dx=torch.tensor([2.,-1.,3.,1.,-2.,.5,1.],dtype=dtype,device=device)
    g=torch.tensor([.1,2.,-1.,1.,3.,.75,-2.],dtype=dtype,device=device)
    out={}
    for degree,fn in [(1,LinearBoundary.apply),(2,QuadraticBoundary.apply)]:
        value,jvp=torch.func.jvp(fn,(x,),(dx,))
        _,pull=torch.func.vjp(fn,x)
        vjp=pull(g)[0]
        # Scalarize by the cotangent to check Hessian-vector products with
        # independent forward-over-reverse and reverse-over-reverse paths.
        scalar=lambda t:(fn(t)*g).sum()
        _,hvp=torch.func.jvp(torch.func.grad(scalar),(x,),(dx,))
        xx=x.clone().requires_grad_()
        grad=torch.autograd.grad(scalar(xx),xx,create_graph=True)[0]
        hvp_rev=torch.autograd.grad((grad*dx).sum(),xx)[0]
        derivative=torch.ones_like(x) if degree==1 else 2*x
        expected_h=torch.zeros_like(x) if degree==1 else 2*g*dx
        def err(a,b):
            return float((a-b).abs().max().detach().cpu())
        errors=dict(value=err(value,x**degree),jvp=err(jvp,derivative*dx),
                    vjp=err(vjp,derivative*g),hvp_forward_reverse=err(hvp,expected_h),
                    hvp_reverse_reverse=err(hvp_rev,expected_h))
        tol=2e-6 if dtype==torch.float32 else 2e-14
        assert max(errors.values())<tol, errors
        out[str(degree)]={"errors":errors,"tie":{"value":float(value[3]),"jvp":float(jvp[3]),
              "vjp":float(vjp[3]),"hvp":float(hvp[3]),"hvp_reverse":float(hvp_rev[3])}}
    bad={}
    for name,positive in [("clamp",clamp),("relu",torch.relu)]:
        z=torch.zeros((),dtype=dtype,device=device,requires_grad=True)
        j=torch.autograd.grad(linear_forward(z,positive),z)[0]
        d=torch.autograd.grad(quadratic_forward(z,positive),z,create_graph=True)[0]
        h=torch.autograd.grad(d,z)[0]
        bad[name]={"linear_gradient_at_zero":float(j),"quadratic_second_at_zero":float(h)}
    return {"corrected":out,"naive":bad}


def main():
    results={"torch":torch.__version__,"devices":{}}
    devices=["cpu"]+(["cuda"] if torch.cuda.is_available() else [])
    for device in devices:
        results["devices"][device]={str(t):audit(device,t) for t in (torch.float32,torch.float64)}
        if device=="cuda":
            results["accelerator"]=torch.cuda.get_device_name(0)
    p=Path("derivative_results.json")
    p.write_text(json.dumps(results,indent=2,allow_nan=False)+"\n")
    print(json.dumps(results),flush=True)


if __name__=="__main__":
    main()
