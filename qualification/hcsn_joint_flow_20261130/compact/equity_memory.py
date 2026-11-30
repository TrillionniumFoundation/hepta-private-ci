"""Compactly supported edits of a frozen normalized image tower."""
import sys
from pathlib import Path
import numpy as np
import torch
from torch import nn
from scipy.integrate import solve_ivp
from scipy.interpolate import CubicHermiteSpline
from scipy.special import ndtr

PEAK = 0.4
FINANCE = Path(__file__).resolve().parents[2] / 'hcsn_boundary_precision_20261130/finance_basis'


def equity_table():
    sys.path.insert(0,str(FINANCE))
    from finite_maturity import cell
    r, d, sigma, alpha, principal, coupon, tax, q = .08,.02,.23,.6,61.68,6.39,.27,.09
    wall = cell()['B']
    mu = r-d-sigma**2/2
    h = np.sqrt(mu**2+2*q*sigma**2)
    def hit(x, v):
        return np.exp((v-mu)*x/sigma**2)*ndtr((-v-x)/sigma) + np.exp((-v-mu)*x/sigma**2)*ndtr((v-x)/sigma)
    def flow(x):
        debt = coupon/q + np.exp(-q)*(principal-coupon/q)*(1-hit(x,mu)) + (alpha*wall-coupon/q)*hit(x,h)
        return d*wall*np.exp(x)-(1-tax)*coupon+debt-principal
    def rhs(x, vals):
        E, slope=vals
        return [slope, 2*(r*E-mu*slope-flow(x))/sigma**2]
    grid = np.linspace(0,PEAK,257)
    sol = solve_ivp(rhs,[0,PEAK],[0.,0.],method='DOP853',rtol=2e-13,atol=2e-14,t_eval=grid)
    assert sol.success
    y,dy=sol.y/sol.y[0,-1]
    spline=CubicHermiteSpline(grid,y,dy)
    points=(np.arange(13)+.5)*PEAK/13
    reference=np.array([cell(V=wall*np.exp(x))['E']/cell(V=wall*np.exp(PEAK))['E'] for x in points])
    max_err=np.max(np.abs(spline(points)-reference))
    assert max_err < 2e-9 and y[0]==dy[0]==0
    return spline.c.T.copy(),float(max_err)


class LocalEquityReadout(nn.Module):
    def __init__(self,parent,center,radius,residual,coefficients,kind):
        super().__init__()
        self.parent=parent
        self.register_buffer('center',center)
        self.register_buffer('radius',radius)
        self.register_buffer('residual',residual)
        self.register_buffer('coef',coefficients)
        self.kind=kind

    def gates(self,key):
        dist2=(key[:,None,:]-self.center[None,:,:]).square().sum(-1)
        fraction=(1-dist2/self.radius.square()).clamp(0,1)
        if self.kind=='square':
            return fraction.square()
        x=fraction*PEAK
        i=(fraction*len(self.coef)).long().clamp(max=len(self.coef)-1)
        dx=x-i*(PEAK/len(self.coef))
        a,b,c,d=self.coef[i].unbind(-1)
        return (((a*dx+b)*dx+c)*dx+d).clamp(0,1)

    def forward(self,key):
        return self.parent(key)+self.gates(key)@self.residual


def install_data(train,center,raw_target,directions):
    dist=torch.cdist(center,train,compute_mode='donot_use_mm_for_euclid_dist').amin(1)
    within=torch.cdist(center,center,compute_mode='donot_use_mm_for_euclid_dist')
    within.fill_diagonal_(float('inf'))
    radius=torch.minimum(.95*dist,.49*within.amin(1))
    if not bool((radius>0).all()):
        raise ValueError('duplicate requests or protected training keys')
    residual=raw_target.norm(dim=1,keepdim=True)*directions-raw_target
    return radius,residual
