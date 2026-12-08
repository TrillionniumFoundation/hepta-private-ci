"""Batched form of the existing conservative population discretization.

Batch members share physical/controller parameters, but have independent
activity, refractory ages, boundary coordinates and external forcing.
Parameter cotangents sum across the batch. The tridiagonal solver vectorizes
across batch and population axes; it never constructs a block-diagonal dense
coupling matrix. This implements the same numerical step as finite_volume.py.
"""
from dataclasses import dataclass

import numpy as np

from finite_volume import (ParameterTangent, StepCache, bernoulli_with_derivative,
                          boundary_from_coordinate, reset_source)


@dataclass
class BatchState:
    active: np.ndarray
    refractory: np.ndarray
    coordinate: np.ndarray

    @classmethod
    def zeros_like(cls,state):
        return cls(np.zeros_like(state.active),np.zeros_like(state.refractory),
                   np.zeros_like(state.coordinate))

    def mass(self):return self.active.sum(axis=-1)+self.refractory.sum(axis=-1)


def repeat_state(state,batch):
    if not isinstance(batch,int) or batch<1:raise ValueError('A positive batch size is required.')
    return BatchState(*(np.repeat(value[None,...],batch,axis=0)
                        for value in (state.active,state.refractory,state.coordinate)))


def tridiagonal_solve(lower,diagonal,upper,rhs,transpose=False):
    """Vectorized Thomas elimination for the nonsingular M-matrix systems."""
    if transpose:lower,upper=upper,lower
    count=diagonal.shape[-1]
    c=np.empty_like(upper);d=np.empty_like(rhs)
    pivot=diagonal[...,0]
    if np.any(pivot<=0) or not np.all(np.isfinite(pivot)):
        raise ArithmeticError('Nonpositive or nonfinite initial tridiagonal pivot.')
    c[...,0]=upper[...,0]/pivot;d[...,0]=rhs[...,0]/pivot
    for i in range(1,count):
        pivot=diagonal[...,i]-lower[...,i-1]*c[...,i-1]
        if np.any(pivot<=0) or not np.all(np.isfinite(pivot)):
            raise ArithmeticError('Tridiagonal elimination left the M-matrix arithmetic domain.')
        if i<count-1:c[...,i]=upper[...,i]/pivot
        d[...,i]=(rhs[...,i]-lower[...,i-1]*d[...,i-1])/pivot
    answer=np.empty_like(rhs);answer[...,-1]=d[...,-1]
    for i in range(count-2,-1,-1):answer[...,i]=d[...,i]-c[...,i]*answer[...,i+1]
    return answer


def _check(state,p,grid,forcing):
    batch=state.coordinate.shape[0]
    if state.coordinate.shape!=(batch,p.units) or state.active.shape!=(batch,p.units,grid.cells):
        raise ValueError('Batched activity/coordinate shapes must be [B,U,N]/[B,U].')
    if state.refractory.shape!=(batch,p.units,grid.delay_steps):
        raise ValueError('Batched refractory shape must be [B,U,M].')
    if forcing.shape!=(batch,p.units):raise ValueError('Forcing must have shape [B,U].')
    if not all(np.all(np.isfinite(x)) for x in (state.active,state.refractory,state.coordinate,forcing)):
        raise ValueError('State and forcing must be finite.')
    if np.any(state.active<0) or np.any(state.refractory<0):
        raise ValueError('Forward population masses must be nonnegative.')
    return batch


def step(state,p,grid,forcing):
    grid.validate();p.validate();forcing=np.asarray(forcing,dtype=float)
    batch=_check(state,p,grid,forcing)
    b,mobility=boundary_from_coordinate(state.coordinate,grid)
    old_exit=2*p.diffusion/((grid.upper-b)**2*grid.h**2)
    old_flux=old_exit*state.active[...,0]
    drive=p.baseline+old_flux@p.weights.T+b@p.boundary_weights.T+forcing-b
    coordinate=state.coordinate+grid.dt*drive/p.controller_time
    b_new,mobility_new=boundary_from_coordinate(coordinate,grid)
    b_mid=(b+b_new)/2;boundary_velocity=(b_new-b)/grid.dt
    Z=grid.upper-b_mid;kappa=p.diffusion/(Z*Z)
    faces=np.arange(1,grid.cells)*grid.h
    velocity=-(1-faces)*boundary_velocity[...,None]/Z[...,None]
    peclet=grid.h*velocity/kappa[...,None]
    bp,dbp=bernoulli_with_derivative(peclet);bm,dbm=bernoulli_with_derivative(-peclet)
    right=kappa[...,None]*bm/grid.h**2;left=kappa[...,None]*bp/grid.h**2
    exit_rate=2*kappa/grid.h**2
    source,source_b=reset_source(b_mid.reshape(-1),grid)
    source=source.reshape(batch,p.units,grid.cells);source_b=source_b.reshape(source.shape)
    rhs=state.active+state.refractory[...,-1,None]*source
    diagonal=np.ones_like(state.active)
    diagonal[...,:-1]+=grid.dt*right;diagonal[...,1:]+=grid.dt*left
    diagonal[...,0]+=grid.dt*exit_rate
    lower=-grid.dt*right;upper=-grid.dt*left
    active=tridiagonal_solve(lower,diagonal,upper,rhs)
    emitted=grid.dt*exit_rate*active[...,0]
    refractory=np.empty_like(state.refractory)
    refractory[...,1:]=state.refractory[...,:-1];refractory[...,0]=emitted
    new=BatchState(active,refractory,coordinate)
    if np.any(active<0) or np.any(emitted<0) or not np.all(np.isfinite(active)):
        raise ArithmeticError('Positive batched step failed without clipping.')
    cache=StepCache(state,new,forcing,b,b_new,mobility,mobility_new,old_flux,old_exit,
        drive,b_mid,boundary_velocity,Z,kappa,velocity,peclet,bp,bm,dbp,dbm,right,left,
        exit_rate,source,source_b,lower,diagonal,upper,emitted)
    return new,emitted,cache


def step_vjp(c,p,grid,state_cotangent,emitted_cotangent=None):
    bar_new=state_cotangent
    bar_emitted=(np.zeros_like(c.emitted) if emitted_cotangent is None
                 else np.asarray(emitted_cotangent,dtype=float).copy())
    bar_emitted+=bar_new.refractory[...,0]
    old_bar=BatchState.zeros_like(c.old)
    old_bar.refractory[...,:-1]+=bar_new.refractory[...,1:]
    parameter_bar=ParameterTangent.zeros(p)
    active_bar=bar_new.active.copy();active_bar[...,0]+=grid.dt*c.exit_rate*bar_emitted
    adjoint=tridiagonal_solve(c.lower,c.diagonal,c.upper,active_bar,transpose=True)
    old_bar.active+=adjoint
    old_bar.refractory[...,-1]+=(adjoint*c.source).sum(axis=-1)
    source_bar=c.old.refractory[...,-1,None]*adjoint
    b_mid_bar=(source_bar*c.source_boundary_derivative).sum(axis=-1)
    right_bar=grid.dt*(adjoint[...,1:]-adjoint[...,:-1])*c.new.active[...,:-1]
    left_bar=grid.dt*(adjoint[...,:-1]-adjoint[...,1:])*c.new.active[...,1:]
    exit_bar=grid.dt*c.new.active[...,0]*(bar_emitted-adjoint[...,0])
    kappa_bar=((right_bar*c.bm+left_bar*c.bp).sum(axis=-1)+2*exit_bar)/grid.h**2
    peclet_bar=c.diffusivity[...,None]*(-right_bar*c.dbm+left_bar*c.dbp)/grid.h**2
    velocity_bar=grid.h*peclet_bar/c.diffusivity[...,None]
    kappa_bar-=(grid.h*peclet_bar*c.velocity_faces/c.diffusivity[...,None]**2).sum(axis=-1)
    faces=np.arange(1,grid.cells)*grid.h;factor=-(1-faces)
    velocity_boundary_bar=(velocity_bar*factor/c.gap_mid[...,None]).sum(axis=-1)
    b_mid_bar+=(velocity_bar*factor*c.boundary_velocity[...,None]/c.gap_mid[...,None]**2).sum(axis=-1)
    parameter_bar.diffusion+=(kappa_bar/c.gap_mid**2).sum(axis=0)
    b_mid_bar+=2*p.diffusion*kappa_bar/c.gap_mid**3
    b_old_bar=.5*b_mid_bar-velocity_boundary_bar/grid.dt
    b_new_bar=.5*b_mid_bar+velocity_boundary_bar/grid.dt
    coordinate_bar=bar_new.coordinate+c.mobility_new*b_new_bar
    old_bar.coordinate+=coordinate_bar
    drive_bar=grid.dt*coordinate_bar/p.controller_time
    parameter_bar.controller_time-= (grid.dt*c.drive*coordinate_bar/p.controller_time**2).sum(axis=0)
    parameter_bar.baseline+=drive_bar.sum(axis=0)
    parameter_bar.weights+=drive_bar.T@c.flux_old
    parameter_bar.boundary_weights+=drive_bar.T@c.boundary_old
    old_flux_bar=drive_bar@p.weights
    b_old_bar+=drive_bar@p.boundary_weights-drive_bar
    old_bar.active[...,0]+=c.exit_old*old_flux_bar
    old_exit_bar=c.old.active[...,0]*old_flux_bar
    Z_old=grid.upper-c.boundary_old
    parameter_bar.diffusion+=(2*old_exit_bar/(grid.h**2*Z_old**2)).sum(axis=0)
    b_old_bar+=4*p.diffusion*old_exit_bar/(grid.h**2*Z_old**3)
    old_bar.coordinate+=c.mobility_old*b_old_bar
    return old_bar,parameter_bar,drive_bar


def rollout(state,p,grid,forcing,retain_tape=False):
    forcing=np.asarray(forcing,dtype=float)
    if forcing.ndim!=3 or forcing.shape[1:]!=state.coordinate.shape or len(forcing)<1:
        raise ValueError('A nonempty forcing sequence of shape [T,B,U] is required.')
    tape=[];emissions=np.empty_like(forcing);current=state
    for i in range(len(forcing)):
        current,emissions[i],cache=step(current,p,grid,forcing[i])
        if retain_tape:tape.append(cache)
    return current,emissions,tape


def rollout_vjp(tape,p,grid,final_cotangent,emission_cotangents=None,intermediate_cotangents=None):
    if not tape:raise ValueError('A retained batch forward tape is required.')
    parameter_bar=ParameterTangent.zeros(p)
    forcing_bar=np.empty((len(tape),*tape[0].forcing.shape));current=final_cotangent
    for i in range(len(tape)-1,-1,-1):
        if intermediate_cotangents is not None and intermediate_cotangents[i] is not None:
            local=intermediate_cotangents[i]
            current=BatchState(current.active+local.active,current.refractory+local.refractory,
                               current.coordinate+local.coordinate)
        emitted_bar=None if emission_cotangents is None else emission_cotangents[i]
        current,increment,forcing_bar[i]=step_vjp(tape[i],p,grid,current,emitted_bar)
        parameter_bar.add_(increment)
    return current,parameter_bar,forcing_bar
