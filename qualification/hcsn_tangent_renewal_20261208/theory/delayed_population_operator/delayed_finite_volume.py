"""Positive transmission delay around the frozen conservative population core.

The transmission history is a state, not a finite-moment population closure.
All physical parameters except grid geometry/delays have analytic JVP/VJP.
No inherited source is modified. Internal instantaneous coupling is identically
zero; physical W acts exclusively on the oldest transmission-history slot.
"""
from dataclasses import dataclass
from pathlib import Path
import sys

import numpy as np

_REFERENCE_DIRECTORY = Path(__file__).resolve().parent.parent / 'population_operator'
if str(_REFERENCE_DIRECTORY) not in sys.path:
    sys.path.insert(0, str(_REFERENCE_DIRECTORY))
import finite_volume as fv

Parameters = fv.Parameters
ParameterTangent = fv.ParameterTangent


@dataclass(frozen=True)
class Grid:
    population: fv.Grid
    transmission_steps: int = 7

    def validate(self):
        self.population.validate()
        if (type(self.transmission_steps) is not int
                or self.transmission_steps < 1):
            raise ValueError('A positive fixed integer transmission delay is required.')

    @property
    def transmission_delay(self):
        return self.transmission_steps * self.population.dt


@dataclass
class State:
    active: np.ndarray
    refractory: np.ndarray
    coordinate: np.ndarray
    flux_history: np.ndarray

    def __post_init__(self):
        self.active = np.asarray(self.active, dtype=float)
        self.refractory = np.asarray(self.refractory, dtype=float)
        self.coordinate = np.asarray(self.coordinate, dtype=float)
        self.flux_history = np.asarray(self.flux_history, dtype=float)

    def population(self):
        return fv.State(self.active, self.refractory, self.coordinate)

    def mass(self):
        return self.population().mass()

    def copy(self):
        return State(self.active.copy(), self.refractory.copy(),
                     self.coordinate.copy(), self.flux_history.copy())

    @classmethod
    def zeros_like(cls, other):
        return cls(np.zeros_like(other.active), np.zeros_like(other.refractory),
                   np.zeros_like(other.coordinate), np.zeros_like(other.flux_history))


@dataclass
class StepCache:
    old: State
    new: State
    core: fv.StepCache
    parameters: Parameters
    internal_parameters: Parameters
    forcing: np.ndarray
    delayed_flux: np.ndarray


def _parameters_copy(p, zero_weights=False):
    return Parameters(p.diffusion.copy(), p.controller_time.copy(), p.baseline.copy(),
                      np.zeros_like(p.weights) if zero_weights else p.weights.copy(),
                      p.boundary_weights.copy())


def _prepare(state, p, grid, forcing):
    grid.validate()
    p.validate()
    fv._check_state(state.population(), p, grid.population)
    if state.flux_history.shape != (p.units, grid.transmission_steps):
        raise ValueError('Transmission history must have shape (units,K), newest first.')
    if (not np.all(np.isfinite(state.flux_history))
            or np.any(state.flux_history < 0)):
        raise ValueError('Forward delayed flux history must be finite and nonnegative.')
    forcing = np.zeros(p.units) if forcing is None else np.asarray(forcing, dtype=float)
    if forcing.shape != (p.units,) or not np.all(np.isfinite(forcing)):
        raise ValueError('One finite forcing value per population is required.')
    physical = _parameters_copy(p)
    internal = _parameters_copy(p, zero_weights=True)
    delayed = state.flux_history[:, -1].copy()
    effective = forcing + physical.weights @ delayed
    if not np.all(np.isfinite(effective)):
        raise ArithmeticError('Delayed effective forcing exceeded the arithmetic domain.')
    return physical, internal, forcing.copy(), delayed, effective


def _history_shift(history, newest):
    result = np.empty_like(history)
    result[:, 1:] = history[:, :-1]
    result[:, 0] = newest
    return result


def step(state, p, grid, forcing=None):
    """Advance density, refractory age, guarded boundary and transmission history.

    At t_n, history[:,j] represents J(t_n-(j+1)dt). Thus slot K-1 supplies
    J(t_n-Kdt); the newly calculated old-state flux enters slot 0 at t_(n+1).
    The inherited emitted mass E_n is deliberately distinct from dt*J(t_n).
    """
    physical, internal, forcing, delayed, effective = _prepare(state, p, grid, forcing)
    core_new, emitted, cache = fv.step(state.population(), internal,
                                       grid.population, effective)
    history = _history_shift(state.flux_history, cache.flux_old)
    new = State(core_new.active, core_new.refractory, core_new.coordinate, history)
    return new, emitted, StepCache(state, new, cache, physical, internal,
                                   forcing, delayed)


def _check_tangent(state, tangent, p, dp, forcing_tangent):
    for name in ('active', 'refractory', 'coordinate', 'flux_history'):
        value = getattr(tangent, name)
        if value.shape != getattr(state, name).shape or not np.all(np.isfinite(value)):
            raise ValueError('State tangent shapes and entries must be valid.')
    for name in ('diffusion', 'controller_time', 'baseline', 'weights', 'boundary_weights'):
        value = getattr(dp, name)
        if value.shape != getattr(p, name).shape or not np.all(np.isfinite(value)):
            raise ValueError('Parameter tangent shapes and entries must be valid.')
    if forcing_tangent.shape != (p.units,) or not np.all(np.isfinite(forcing_tangent)):
        raise ValueError('Forcing tangent has incorrect shape or nonfinite values.')


def step_jvp(state, tangent, p, parameter_tangent, grid,
             forcing=None, forcing_tangent=None):
    physical, internal, forcing, delayed, effective = _prepare(state, p, grid, forcing)
    du = np.zeros(p.units) if forcing_tangent is None else np.asarray(forcing_tangent)
    _check_tangent(state, tangent, p, parameter_tangent, du)
    dp = parameter_tangent
    internal_tangent = ParameterTangent(dp.diffusion, dp.controller_time, dp.baseline,
                                       np.zeros_like(dp.weights), dp.boundary_weights)
    effective_tangent = (du + dp.weights @ delayed
                         + physical.weights @ tangent.flux_history[:, -1])
    core_new, emitted, core_direction, emitted_direction, core_cache = fv.step_jvp(
        state.population(), tangent.population(), internal, internal_tangent,
        grid.population, effective, effective_tangent)
    gap = grid.population.upper-core_cache.boundary_old
    db = core_cache.mobility_old*tangent.coordinate
    old_exit_direction = 2/grid.population.h**2*(
        dp.diffusion/gap**2 + 2*physical.diffusion*db/gap**3)
    old_flux_direction = (core_cache.exit_old*tangent.active[:, 0]
                          + old_exit_direction*state.active[:, 0])
    new = State(core_new.active, core_new.refractory, core_new.coordinate,
                _history_shift(state.flux_history, core_cache.flux_old))
    direction = State(core_direction.active, core_direction.refractory,
                      core_direction.coordinate,
                      _history_shift(tangent.flux_history, old_flux_direction))
    cache = StepCache(state, new, core_cache, physical, internal, forcing, delayed)
    return new, emitted, direction, emitted_direction, cache


def step_vjp(cache, grid, cotangent, emitted_cotangent=None):
    """Full adjoint, including history creation from old density, D and q.

    The reference core's derivative with respect to its fictitious zero W is
    discarded: that internal coefficient is a constant in this composition.
    The physical W adjoint is obtained from effective_forcing=f+W@history_last.
    This is exact differentiation of a parameter map, not a stopped gradient.
    """
    p = cache.parameters
    core_bar, parameter_bar, forcing_bar = fv.step_vjp(
        cache.core, cache.internal_parameters, grid.population,
        cotangent.population(), emitted_cotangent)
    parameter_bar.weights = np.outer(forcing_bar, cache.delayed_flux)
    history_bar = np.zeros_like(cache.old.flux_history)
    history_bar[:, :-1] += cotangent.flux_history[:, 1:]
    history_bar[:, -1] += p.weights.T @ forcing_bar
    flux_bar = cotangent.flux_history[:, 0]
    gap = grid.population.upper-cache.core.boundary_old
    core_bar.active[:, 0] += cache.core.exit_old*flux_bar
    coefficient_bar = cache.old.active[:, 0]*flux_bar
    parameter_bar.diffusion += 2*coefficient_bar/(grid.population.h**2*gap**2)
    core_bar.coordinate += (cache.core.mobility_old*4*p.diffusion*coefficient_bar
                            /(grid.population.h**2*gap**3))
    old_bar = State(core_bar.active, core_bar.refractory, core_bar.coordinate, history_bar)
    return old_bar, parameter_bar, forcing_bar


def _forcing_sequence(steps, units, forcing):
    if type(steps) is not int or steps < 1:
        raise ValueError('A positive integer rollout length is required.')
    sequence = np.zeros((steps, units)) if forcing is None else np.asarray(forcing)
    if sequence.shape != (steps, units) or not np.all(np.isfinite(sequence)):
        raise ValueError('Forcing sequence must be finite with shape (steps,units).')
    return sequence


def rollout(state, p, grid, steps, forcing=None, retain_tape=False):
    sequence = _forcing_sequence(steps, p.units, forcing)
    emissions = np.empty((steps, p.units))
    tape = []
    current = state
    for n in range(steps):
        current, emissions[n], cache = step(current, p, grid, sequence[n])
        if retain_tape:
            tape.append(cache)
    return current, emissions, tape


def rollout_jvp(state, tangent, p, parameter_tangent, grid, steps,
                forcing=None, forcing_tangent=None):
    sequence = _forcing_sequence(steps, p.units, forcing)
    directions = _forcing_sequence(steps, p.units, forcing_tangent)
    emissions = np.empty((steps, p.units))
    emission_directions = np.empty_like(emissions)
    current, direction = state, tangent
    for n in range(steps):
        current, emissions[n], direction, emission_directions[n], _ = step_jvp(
            current, direction, p, parameter_tangent, grid, sequence[n], directions[n])
    return current, emissions, direction, emission_directions


def rollout_vjp(tape, grid, final_cotangent, emission_cotangents=None,
                intermediate_cotangents=None):
    """Reverse a retained rollout; intermediate bars refer to each post-step state."""
    if not tape:
        raise ValueError('A retained forward tape is required.')
    p = tape[0].parameters
    emissions = _forcing_sequence(len(tape), p.units, emission_cotangents)
    if intermediate_cotangents is not None and len(intermediate_cotangents) != len(tape):
        raise ValueError('One post-step cotangent is required per retained step.')
    current = final_cotangent
    parameter_bar = ParameterTangent.zeros(p)
    forcing_bar = np.empty((len(tape), p.units))
    for n in range(len(tape)-1, -1, -1):
        if intermediate_cotangents is not None:
            current = add_states(current, intermediate_cotangents[n])
        current, increment, forcing_bar[n] = step_vjp(tape[n], grid, current, emissions[n])
        parameter_bar.add_(increment)
    return current, parameter_bar, forcing_bar


def add_states(a, b, scale=1.):
    return State(a.active+scale*b.active, a.refractory+scale*b.refractory,
                 a.coordinate+scale*b.coordinate,
                 a.flux_history+scale*b.flux_history)


def dot_state(a, b):
    return fv.dot_state(a.population(), b.population()) + float(
        np.sum(a.flux_history*b.flux_history))


def continuum_stationary_state(boundaries, p, grid):
    """Exactly integrate the continuum fixed-boundary law into numerical masses.

    These cell integrals conserve continuum mass and have the correct initial
    endpoint flux when the first cell lies below reset. They are not an exact
    stationary law of the inherited Gaussian-source discretization.
    Geometry/initial-law derivatives are not supplied by this initialization.
    """
    grid.validate()
    p.validate()
    g = grid.population
    boundaries = np.asarray(boundaries, dtype=float)
    if boundaries.shape != (p.units,) or not np.all(np.isfinite(boundaries)):
        raise ValueError('One finite initial boundary is required per population.')
    coordinate = fv.coordinate_from_boundary(boundaries, g)
    Z = g.upper-boundaries
    reset_gap = g.reset-boundaries
    if np.any(Z*g.h > reset_gap):
        raise ValueError('Resolve the reset gap with the first cell for compatible flux.')
    mean_active = (Z**2-(g.upper-g.reset)**2)/(2*p.diffusion)
    rate = 1/(g.delay+mean_active)
    distances = Z[:, None]*np.linspace(0., 1., g.cells+1)[None, :]
    primitive = np.where(distances <= reset_gap[:, None], .5*distances**2,
                         reset_gap[:, None]*distances-.5*reset_gap[:, None]**2)
    active = rate[:, None]/p.diffusion[:, None]*np.diff(primitive, axis=1)
    refractory = np.repeat((rate*g.dt)[:, None], g.delay_steps, axis=1)
    history = np.repeat(rate[:, None], grid.transmission_steps, axis=1)
    state = State(active, refractory, coordinate, history)
    actual_flux = fv.instantaneous_flux(state.population(), p, g)
    if (not np.all(np.isfinite(active)) or np.any(active < 0)
            or not np.allclose(state.mass(), 1., rtol=0., atol=2e-13)
            or not np.allclose(actual_flux, rate, rtol=2e-13, atol=2e-13)):
        raise ArithmeticError('Continuum initial cell integration failed its mass/flux identities.')
    return state, {'rate': rate, 'mean_active': mean_active,
                   'initial_flux': actual_flux,
                   'controller_baseline': boundaries-p.weights@rate-p.boundary_weights@boundaries}
