"""C2 reset deposition and centred positive volumes for one Brownian law.

This reference is limited to a uniform strictly positive reset gap, so no
blocked-release switch occurs in its declared compact domain. The physical
reset stays fixed; the moving-coordinate drift is mu-b_dot. It is separate
from the previously qualified upwind implementation.
"""
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Contract:
    drift: float = -.5
    volatility: float = .25
    reset_level: float = .2
    delay: float = .1

    def __post_init__(self):
        if not np.isfinite([self.drift,self.volatility,self.reset_level,self.delay]).all():
            raise ValueError('Finite coefficients required')
        if self.volatility<=0 or self.delay<=0:
            raise ValueError('Positive diffusion and refractory delay required')


def cubic_basis(coordinate):
    """Cardinal cubic B spline and its first two derivatives; globally C2."""
    u=np.asarray(coordinate,dtype=float)
    if not np.isfinite(u).all():raise ValueError('Finite spline coordinates required')
    a=np.abs(u)
    sign=np.sign(u)
    inside=a<1
    outer=(a>=1)&(a<2)
    value=np.where(inside,(4-6*a*a+3*a*a*a)/6,np.where(outer,(2-a)**3/6,0.))
    first=np.where(inside,sign*(-2*a+1.5*a*a),np.where(outer,-.5*sign*(2-a)**2,0.))
    second=np.where(inside,-2+3*a,np.where(outer,2-a,0.))
    return value,first,second


class Law:
    def __init__(self,contract,wall,wall_velocity,*,length=2.,spacing=.05,age_cells=8):
        if not np.isfinite([length,spacing]).all() or min(length,spacing)<=0:
            raise ValueError('Positive finite grid required')
        cells=round(length/spacing)
        if cells<8 or abs(cells*spacing-length)>1e-12 or not isinstance(age_cells,int) or age_cells<1:
            raise ValueError('Integer spatial and age grids required')
        self.contract=contract
        self.wall,self.wall_velocity=wall,wall_velocity
        self.length,self.dx=float(length),float(spacing)
        self.dt=contract.delay/age_cells
        self.y=(np.arange(cells)+.5)*self.dx
        self.age=(np.arange(age_cells)+.5)*self.dt
        self.active=np.zeros(cells)
        self.refractory=np.zeros(age_cells)
        self.time=0.
        self.escaped=0.
        self.event_count=0.

    def reset_weights(self,margin):
        if not np.isfinite(margin) or not 2*self.dx<margin<self.length-2*self.dx:
            raise ValueError('Four-point C2 deposit requires a strictly interior reset gap')
        value,first,second=cubic_basis((margin-self.y)/self.dx)
        return value,first/self.dx,second/self.dx**2

    def initialize_active_atom(self,physical_state):
        if np.any(self.active) or np.any(self.refractory) or self.escaped:
            raise ValueError('Initialize an empty law only')
        weights,_,_=self.reset_weights(float(physical_state)-float(self.wall(0.)))
        self.active=weights.copy()

    def rates(self,time):
        v=self.contract.drift-float(self.wall_velocity(time))
        diffusion=.5*self.contract.volatility**2/self.dx**2
        right=diffusion+v/(2*self.dx)
        left=diffusion-v/(2*self.dx)
        kill=2*diffusion
        if not np.isfinite([v,right,left]).all() or min(right,left)<0:
            raise ValueError('Centred positivity requires Peclet <= 2')
        cfl=self.dt*max(right+left,right+kill,left+kill)
        if cfl>1+1e-14:raise ValueError('Centred finite-volume positivity CFL violated')
        return right,left,kill,cfl

    def derivative(self,time=None):
        if time is None:time=self.time
        right,left,kill,cfl=self.rates(time)
        m=self.active
        change=np.zeros_like(m)
        flux=right*m[:-1]-left*m[1:]
        change[:-1]-=flux
        change[1:]+=flux
        hit,escape=kill*m[0],kill*m[-1]
        change[0]-=hit
        change[-1]-=escape
        release=self.refractory[-1]/self.dt
        gap=self.contract.reset_level-float(self.wall(time))
        weights,_,_=self.reset_weights(gap)
        change+=release*weights
        age_change=-self.refractory/self.dt
        age_change[1:]+=self.refractory[:-1]/self.dt
        age_change[0]+=hit
        return {'active':change,'refractory':age_change,'events':hit,
                'release':release,'escape':escape,'margin':gap,'cfl':cfl}

    def step(self):
        change=self.derivative(self.time+.5*self.dt)
        self.active+=self.dt*change['active']
        self.refractory+=self.dt*change['refractory']
        self.escaped+=self.dt*change['escape']
        self.event_count+=self.dt*change['events']
        self.time+=self.dt
        if not np.isfinite(self.active).all() or not np.isfinite(self.refractory).all() or min(self.active.min(),self.refractory.min())<-2e-16:
            raise ArithmeticError('Positive finite-domain failure; no clipping allowed')
        return change

    def advance(self,end_time):
        steps=round((end_time-self.time)/self.dt)
        if steps<0 or abs(self.time+steps*self.dt-end_time)>1e-10:
            raise ValueError('Requested time must align with the fixed age/time grid')
        max_error=0.
        min_mass=0.
        max_cfl=0.
        for _ in range(steps):
            change=self.step()
            max_error=max(max_error,abs(self.active.sum()+self.refractory.sum()+self.escaped-1))
            min_mass=min(min_mass,float(self.active.min()),float(self.refractory.min()))
            max_cfl=max(max_cfl,change['cfl'])
        return {'time':self.time,'dx':self.dx,'dt':self.dt,'age_cells':len(self.age),
                'active_mass':float(self.active.sum()),'refractory_mass':float(self.refractory.sum()),
                'escaped_mass':float(self.escaped),'expected_cumulative_events':float(self.event_count),
                'maximum_mass_error':float(max_error),'minimum_cell_mass':min_mass,
                'maximum_cfl':float(max_cfl)}
