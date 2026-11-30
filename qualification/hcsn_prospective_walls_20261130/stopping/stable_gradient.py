"""Check backpropagation through stable wall-response differences against a separate forward."""
import json
import numpy as np
import torch
from ordinary_label_write import response
from stable_label_write import stable_response
from transition_timing import Layer


def main():
    layer = Layer()
    p = torch.tensor(np.eye(4)+layer.q/layer.gamma,dtype=torch.float64)
    base = p.log()
    gen = torch.Generator().manual_seed(7621)
    cost = torch.randn((4,4),generator=gen,dtype=torch.float64)
    shift = torch.randn((4,4),generator=gen,dtype=torch.float64)
    rows=[]
    for ampl in (0.,1e-8,.015):
        theta = (ampl*shift).requires_grad_(True)
        loss = (stable_response(layer,theta,p)*cost).sum()
        grad, = torch.autograd.grad(loss,theta)
        def original(z):
            return float(((response(layer,base+z)-response(layer,base))*cost).sum())
        step = 2e-5
        directions = torch.eye(16,dtype=torch.float64).reshape(16,4,4)
        centered = torch.tensor([(original(theta.detach()+d*step)-original(theta.detach()-d*step))/(2*step)
                                 for d in directions],dtype=torch.float64).reshape(4,4)
        rows.append(dict(amplitude=ampl,
                         maximum_coordinate_gradient_error=float((centered-grad).abs().max()),
                         maximum_gauge_gradient=float(grad.sum(-1).abs().max()),
                         maximum_physical_gradient=float(grad.abs().max())))
    if any(row["maximum_coordinate_gradient_error"]>1e-7 or row["maximum_gauge_gradient"]>1e-10
           for row in rows):
        raise ArithmeticError("gradient check failed")
    print(json.dumps(rows,indent=2))


if __name__=="__main__":
    torch.set_num_threads(1)
    main()
