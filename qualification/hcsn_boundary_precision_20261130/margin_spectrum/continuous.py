"""Independent ordinary-autograd check of the continuous multilinear operating region."""
import hashlib
import json
from itertools import product
from pathlib import Path

import numpy as np
import torch

from conditioning import kernel
from spectrum import HERE, CUBE, compile_readout


def run():
    torch.set_num_threads(1)
    sender=json.loads((HERE/"conditioning.json").read_text())
    table=json.loads((HERE/"tables.json").read_text())
    quote=(np.array(table["full"])-table["center"])/table["scale"]
    lo,hi=np.array(sender["low"]),np.array(sender["high"])
    bank=kernel(quote,lo,hi,np.float64)
    weight,bias,_=compile_readout(bank,np.eye(64))
    cast=lambda x: torch.as_tensor(x,dtype=torch.float64)
    bits=cast(list(product(range(2),repeat=6)))
    def bernstein(u):
        return torch.where(bits.bool(),u[:,None,:],1-u[:,None,:]).prod(-1)
    def physical(u):
        flips=torch.where(bits[None].bool(),1-u[:,None],u[:,None])
        p=cast(lo)+(cast(hi)-cast(lo))*flips
        def triples(q):
            return torch.where(bits[:8,3:].bool(),q[:,:,None,:],1-q[:,:,None,:]).prod(-1)
        return (((triples(p[:,:,:3])@cast(quote).view(8,8))*triples(p[:,:,3:])).sum(-1)@cast(weight)+cast(bias))
    generator=torch.Generator().manual_seed(38117)
    u=torch.rand((512,6),dtype=torch.float64,generator=generator,requires_grad=True)
    g=torch.randn(512,64,dtype=torch.float64,generator=generator)
    reference=bernstein(u);out=physical(u)
    grad1=torch.autograd.grad((out*g).sum(),u)[0]
    grad2=torch.autograd.grad((reference*g).sum(),u)[0]
    # Tensor-product 3-node Gauss-Legendre integrates both the basis and its square exactly.
    x,w=np.polynomial.legendre.leggauss(3)
    cubature=cast(list(product((x+1)/2,repeat=6)))
    ww=cast([np.prod(row) for row in product(w/2,repeat=6)])
    coef=physical(cubature)
    m1=(ww[:,None]*coef).sum(0);m2=(ww[:,None]*coef.square()).sum(0)
    result={"interior_points":512,"directed_losses":512,"max_all_logit_error":float((out-reference).abs().max().detach()),
        "max_all_input_vjp_error":float((grad1-grad2).abs().max()),"cubature_points":len(ww),
        "integral_edit":float(m1[0]),"integral_square":float(m2[0]),
        "max_integral_error_all_vertices":float(abs(m1-1/64).max()),
        "max_sq_integral_error_all_vertices":float(abs(m2-1/729).max()),
        "cpu":True,"torch":str(torch.__version__)}
    if result["max_all_input_vjp_error"]>1e-8 or result["max_sq_integral_error_all_vertices"]>1e-9:raise RuntimeError(result)
    (HERE/"continuous.json").write_text(json.dumps(result,indent=2)+"\n")


if __name__=="__main__":
    run()
