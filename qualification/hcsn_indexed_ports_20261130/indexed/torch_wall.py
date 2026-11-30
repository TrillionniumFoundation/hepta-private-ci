"""Gauss–Legendre filter for an observed stochastic wall. Torch tensors keep autograd history."""
from dataclasses import dataclass
import math

import numpy as np
import torch


@dataclass
class FilterTrace:
    firing: torch.Tensor
    alive_after: torch.Tensor
    refractory_after: torch.Tensor
    escaped: torch.Tensor
    quadrature_residual: torch.Tensor
    nodes: torch.Tensor
    final_grid_mass: torch.Tensor
    final_reset_atom: torch.Tensor


def filter_wall(log_wall, initial_margin, *, dt, sigma, index_vol, corr, rate,
                payout, growth, reset_margin=None, upper=2.75, nodes=96):
    """Filter intervals of a (batch,time) log-wall path for the indexed contract.

    Initial/reset margins and coefficients are scalars. A hit with reset_margin
    supplied is held to the end of the *next* full interval, and then returned
    at that margin above the contemporaneous wall. Otherwise absorption is permanent.
    Upper-tail escaped mass is not renormalized into the grid. alive_after
    includes a point mass that will become active at the next interval's start.
    """
    if log_wall.ndim!=2 or log_wall.shape[1]<2 or log_wall.dtype not in (torch.float64,torch.float32):
        raise ValueError("Expected an FP32/FP64 tensor shaped (batch, at least two times)")
    def scalar(v):
        out=torch.as_tensor(v,dtype=log_wall.dtype,device=log_wall.device)
        if out.ndim!=0 or not torch.isfinite(out):
            raise ValueError("Expected a finite scalar coefficient")
        return out
    dt,sigma,index_vol,corr,rate,payout,growth=map(scalar,(dt,sigma,index_vol,corr,rate,payout,growth))
    initial_margin=scalar(initial_margin)
    if reset_margin is not None:
        reset_margin=scalar(reset_margin)
    if (nodes<2 or not math.isfinite(upper) or upper<=0 or dt<=0 or sigma<=0 or index_vol<=0
        or abs(corr)>=1 or initial_margin<=0 or (reset_margin is not None and reset_margin<=0)
        or not torch.isfinite(log_wall).all()):
        raise ValueError("Invalid margin, wall, dynamics or integration grid")
    grid,weights=np.polynomial.legendre.leggauss(nodes)
    grid=torch.as_tensor((1+grid)*upper/2,dtype=log_wall.dtype,device=log_wall.device)
    weights=torch.as_tensor(weights*upper/2,dtype=log_wall.dtype,device=log_wall.device)
    batch=log_wall.shape[0]
    grid_mass=log_wall.new_zeros(batch,nodes)
    point_mass,hold_mass=log_wall.new_ones(batch),log_wall.new_zeros(batch)
    sd=sigma*(1-corr.square()).sqrt()*dt.sqrt()
    common=corr*sigma-index_vol
    variance=sigma.square()+index_vol.square()-2*corr*sigma*index_vol
    drift=rate-payout-growth+(index_vol.square()-sigma.square())/2
    scaled_increments=(log_wall.diff(dim=1)-(growth-index_vol.square()/2)*dt)/index_vol
    fluxes,alive,holds,escaped,errors=[],[],[],[],[]
    for frame in range(log_wall.shape[1]-1):
        atom=initial_margin if frame==0 or reset_margin is None else reset_margin
        x=torch.cat([grid,atom.reshape(1)])[None,:]
        source_mass=torch.cat([grid_mass,point_mass[:,None]],dim=1)
        mean=x+drift*dt+common*scaled_increments[:,frame,None]
        k=2*x/(variance*dt)
        log_weight=-k*mean+.5*(k*sd).square()
        reflected=(log_weight+torch.special.log_ndtr((mean-k*sd.square())/sd)).exp()
        hit=torch.special.ndtr(-mean/sd)+reflected
        tail=(torch.special.ndtr((mean-upper)/sd)
              -(log_weight+torch.special.log_ndtr((mean-upper-k*sd.square())/sd)).exp())
        diff=(grid-mean[:,:,None])/sd
        density=(-.5*diff.square()).exp()/(math.sqrt(2*math.pi)*sd)
        survival=-torch.expm1(-k[:,:,None]*grid)
        grid_mass=(source_mass[:,:,None]*density*survival*weights).sum(dim=1)
        flux=(source_mass*hit).sum(dim=1)
        lost=(source_mass*tail).sum(dim=1)
        residual=source_mass.sum(dim=1)-grid_mass.sum(dim=1)-flux-lost
        if reset_margin is None:
            hold_mass=hold_mass+flux
            point_mass=torch.zeros_like(point_mass)
        else:
            point_mass,hold_mass=hold_mass,flux
        fluxes.append(flux)
        alive.append(grid_mass.sum(dim=1)+point_mass)
        holds.append(hold_mass)
        escaped.append(lost)
        errors.append(residual)
    traces=[torch.stack(seq,dim=1) for seq in [fluxes,alive,holds,escaped,errors]]
    return FilterTrace(*traces,grid,grid_mass,point_mass)
