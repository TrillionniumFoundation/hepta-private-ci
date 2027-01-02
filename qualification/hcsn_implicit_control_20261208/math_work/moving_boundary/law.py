"""Positive finite volumes for one declared moving-wall Brownian reset law.

The active coordinate is y = x - b(t), so the drift is mu - db/dt.
An elapsed-age queue implements a strictly positive deterministic refractory
delay. A right-boundary escape ledger makes numerical truncation explicit.
This is a first-order approximation, not a second physical generator.
"""
from dataclasses import dataclass
import math

import numpy as np


@dataclass(frozen=True)
class Contract:
    drift: float = -.4
    volatility: float = .6
    reset_level: float = .8
    delay: float = .5

    def __post_init__(self):
        if not np.isfinite([self.drift,self.volatility,self.reset_level,self.delay]).all():
            raise ValueError('Finite coefficients required')
        if self.volatility<=0 or self.delay<=0:
            raise ValueError('Strictly positive diffusion and refractory delay required')


class Law:
    def __init__(self,contract,wall,wall_velocity,*,length,spacing,age_cells):
        self.contract=contract
        self.wall=wall
        self.wall_velocity=wall_velocity
        if not np.isfinite([length,spacing]).all() or min(length,spacing)<=0:
            raise ValueError('Positive finite grid scales required')
        if not isinstance(age_cells,int) or age_cells<1:
            raise ValueError('Positive integer age-cell count required')
        cells=round(length/spacing)
        if cells<2 or abs(cells*spacing-length)>1e-12*max(1,length):
            raise ValueError('Length must be an integer number of spatial cells')
        self.length=float(length)
        self.dx=float(spacing)
        self.dt=contract.delay/age_cells
        self.y=(np.arange(cells)+.5)*self.dx
        self.age=(np.arange(age_cells)+.5)*self.dt
        self.active=np.zeros(cells)
        self.refractory=np.zeros(age_cells)
        self.escaped=0.
        self.event_count=0.
        self.blocked_release_count=0.
        self.time=0.

    def inject(self,mass,margin,target=None):
        """Positive cell-centre interpolation; no silent projection from y<=0."""
        if target is None:target=self.active
        if not np.isfinite([mass,margin]).all() or mass<0 or margin<=0 or margin>=self.length:
            raise ValueError('Injection needs finite nonnegative mass and an interior margin')
        coordinate=margin/self.dx-.5
        if coordinate<=0:
            target[0]+=mass
        elif coordinate>=len(target)-1:
            target[-1]+=mass
        else:
            left=int(math.floor(coordinate))
            right_weight=coordinate-left
            target[left]+=mass*(1-right_weight)
            target[left+1]+=mass*right_weight

    def initialize_active_atom(self,physical_state):
        if np.any(self.active) or np.any(self.refractory) or self.escaped:
            raise ValueError('Initialize only an empty law')
        self.inject(1.,float(physical_state)-float(self.wall(0.)))

    def rates(self,time,*,omit_wall_velocity=False):
        v=self.contract.drift-(0. if omit_wall_velocity else float(self.wall_velocity(time)))
        if not np.isfinite(v):raise ValueError('Finite wall derivative required')
        diffusion=.5*self.contract.volatility**2/self.dx**2
        right=diffusion+max(v,0)/self.dx
        left=diffusion+max(-v,0)/self.dx
        absorb_left=2*diffusion+max(-v,0)/self.dx
        absorb_right=2*diffusion+max(v,0)/self.dx
        maximum=max(right+left,right+absorb_left,left+absorb_right)
        if self.dt*maximum>1+1e-14:
            raise ValueError('Positivity CFL violated; refine time/age grid')
        return right,left,absorb_left,absorb_right

    def derivative(self,time=None,*,omit_wall_velocity=False):
        """Conservative semidiscrete generator at the current probability law."""
        if time is None:time=self.time
        right,left,al,ar=self.rates(time,omit_wall_velocity=omit_wall_velocity)
        m=self.active
        change=np.zeros_like(m)
        flow=right*m[:-1]-left*m[1:]
        change[:-1]-=flow
        change[1:]+=flow
        hit=al*m[0]
        escape=ar*m[-1]
        change[0]-=hit
        change[-1]-=escape
        release=self.refractory[-1]/self.dt
        gap=self.contract.reset_level-float(self.wall(time))
        blocked=release if gap<=0 else 0.
        if gap>0:self.inject(release,gap,target=change)
        age_change=-self.refractory/self.dt
        age_change[1:]+=self.refractory[:-1]/self.dt
        age_change[0]+=hit+blocked
        return {'active':change,'refractory':age_change,'escape':escape,
                'hit':hit,'events':hit+blocked,'release':release,
                'blocked_release':blocked,'margin':gap}

    def step(self,*,omit_wall_velocity=False):
        midpoint=self.time+.5*self.dt
        derivative=self.derivative(midpoint,omit_wall_velocity=omit_wall_velocity)
        # Full forward Euler has nonnegative Markov coefficients under the CFL;
        # age transport uses Courant number exactly one. No clipping is applied.
        self.active+=self.dt*derivative['active']
        self.refractory+=self.dt*derivative['refractory']
        self.escaped+=self.dt*derivative['escape']
        self.event_count+=self.dt*derivative['events']
        self.blocked_release_count+=self.dt*derivative['blocked_release']
        self.time+=self.dt
        if (not np.isfinite(self.active).all() or not np.isfinite(self.refractory).all()
                or self.active.min()<-2e-16 or self.refractory.min()<-2e-16):
            raise ArithmeticError('Finite-volume positivity/finite-domain failure')
        return derivative

    def advance(self,end_time,*,omit_wall_velocity=False):
        steps=round((end_time-self.time)/self.dt)
        if steps<0 or abs(self.time+steps*self.dt-end_time)>1e-10*max(1,end_time):
            raise ValueError('Requested time must align with the age/time grid')
        maximum_mass_error=0.
        minimum_mass=0.
        for _ in range(steps):
            self.step(omit_wall_velocity=omit_wall_velocity)
            maximum_mass_error=max(maximum_mass_error,abs(self.active.sum()+self.refractory.sum()+self.escaped-1))
            minimum_mass=min(minimum_mass,float(self.active.min()),float(self.refractory.min()))
        return {'time':self.time,'active_mass':float(self.active.sum()),
                'refractory_mass':float(self.refractory.sum()),'escaped_mass':self.escaped,
                'expected_cumulative_events':self.event_count,
                'expected_blocked_release_events':self.blocked_release_count,
                'maximum_mass_error':maximum_mass_error,'minimum_cell_mass':minimum_mass,
                'dt':self.dt,'dx':self.dx,'active_cells':len(self.active),'age_cells':len(self.age)}


def age_cells_for_cfl(contract,spacing,maximum_wall_speed,*,cfl=.8,multiple=10):
    """A priori sufficient CFL for both half-cell absorbing endpoints."""
    maximum=1.5*contract.volatility**2/spacing**2+(abs(contract.drift)+maximum_wall_speed)/spacing
    count=math.ceil(contract.delay*maximum/cfl)
    return multiple*math.ceil(max(1,count)/multiple)
