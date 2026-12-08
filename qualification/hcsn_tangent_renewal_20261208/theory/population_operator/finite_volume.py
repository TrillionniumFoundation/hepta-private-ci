"""Conservative differentiable finite-volume population dynamics.

This discretizes the guarded zero-drift moving-boundary population model.
It is not the analytic financial operator or an exact transient resolvent.
Delay bins and the time step are fixed discretization choices, not trainable
parameters.  No mass renormalization or negative-state clipping is performed.
"""
from dataclasses import dataclass
import math

import numpy as np
from scipy.linalg import solve_banded
from scipy.special import expit


@dataclass(frozen=True)
class Grid:
    cells: int = 64
    delay_steps: int = 351
    dt: float = .005
    upper: float = 1.
    reset: float = .9
    lower_guard: float = -2.
    upper_guard: float = .8
    source_width_cells: float = 1.5

    def validate(self):
        if not isinstance(self.cells, int) or self.cells < 4:
            raise ValueError("At least four activity cells are required.")
        if not isinstance(self.delay_steps, int) or self.delay_steps < 1:
            raise ValueError("A positive integer number of refractory bins is required.")
        numeric = [self.dt, self.upper, self.reset, self.lower_guard,
                   self.upper_guard, self.source_width_cells]
        if not np.all(np.isfinite(numeric)):
            raise ValueError("Grid parameters must be finite.")
        if self.dt <= 0 or self.source_width_cells <= 0:
            raise ValueError("Time step and source width must be positive.")
        if not self.lower_guard < self.upper_guard < self.reset < self.upper:
            raise ValueError("Require lower_guard < upper_guard < reset < upper.")

    @property
    def delay(self):
        return self.delay_steps * self.dt

    @property
    def h(self):
        return 1. / self.cells

    @property
    def span(self):
        return self.upper_guard - self.lower_guard


@dataclass
class Parameters:
    diffusion: np.ndarray
    controller_time: np.ndarray
    baseline: np.ndarray
    weights: np.ndarray
    boundary_weights: np.ndarray | None = None

    def __post_init__(self):
        self.diffusion = np.asarray(self.diffusion, dtype=float)
        self.controller_time = np.asarray(self.controller_time, dtype=float)
        self.baseline = np.asarray(self.baseline, dtype=float)
        self.weights = np.asarray(self.weights, dtype=float)
        self.boundary_weights = (np.zeros_like(self.weights) if self.boundary_weights is None
                                 else np.asarray(self.boundary_weights, dtype=float))

    @property
    def units(self):
        return len(self.baseline)

    def validate(self):
        size = self.units
        if size < 1:
            raise ValueError("At least one population is required.")
        if any(np.shape(v) != (size,) for v in
               (self.diffusion, self.controller_time, self.baseline)):
            raise ValueError("Per-unit parameter shapes differ.")
        if (np.shape(self.weights) != (size, size)
                or np.shape(self.boundary_weights) != (size, size)):
            raise ValueError("weights[i,j] sends source j flux to receiver i.")
        if not all(np.all(np.isfinite(v)) for v in
                   (self.diffusion, self.controller_time, self.baseline,
                    self.weights, self.boundary_weights)):
            raise ValueError("Model parameters must be finite.")
        if np.any(self.diffusion <= 0) or np.any(self.controller_time <= 0):
            raise ValueError("Diffusion and controller times must be positive.")


@dataclass
class ParameterTangent:
    diffusion: np.ndarray
    controller_time: np.ndarray
    baseline: np.ndarray
    weights: np.ndarray
    boundary_weights: np.ndarray | None = None

    def __post_init__(self):
        self.diffusion = np.asarray(self.diffusion, dtype=float)
        self.controller_time = np.asarray(self.controller_time, dtype=float)
        self.baseline = np.asarray(self.baseline, dtype=float)
        self.weights = np.asarray(self.weights, dtype=float)
        self.boundary_weights = (np.zeros_like(self.weights) if self.boundary_weights is None
                                 else np.asarray(self.boundary_weights, dtype=float))

    @classmethod
    def zeros(cls, p):
        return cls(np.zeros_like(p.diffusion), np.zeros_like(p.controller_time),
                   np.zeros_like(p.baseline), np.zeros_like(p.weights),
                   np.zeros_like(p.boundary_weights))

    def add_(self, other):
        self.diffusion += other.diffusion
        self.controller_time += other.controller_time
        self.baseline += other.baseline
        self.weights += other.weights
        self.boundary_weights += other.boundary_weights
        return self


@dataclass
class State:
    active: np.ndarray
    refractory: np.ndarray
    coordinate: np.ndarray

    def __post_init__(self):
        self.active = np.asarray(self.active, dtype=float)
        self.refractory = np.asarray(self.refractory, dtype=float)
        self.coordinate = np.asarray(self.coordinate, dtype=float)

    @classmethod
    def zeros_like(cls, state):
        return cls(np.zeros_like(state.active), np.zeros_like(state.refractory),
                   np.zeros_like(state.coordinate))

    def mass(self):
        return self.active.sum(axis=1) + self.refractory.sum(axis=1)


@dataclass
class StepCache:
    old: State
    new: State
    forcing: np.ndarray
    boundary_old: np.ndarray
    boundary_new: np.ndarray
    mobility_old: np.ndarray
    mobility_new: np.ndarray
    flux_old: np.ndarray
    exit_old: np.ndarray
    drive: np.ndarray
    boundary_mid: np.ndarray
    boundary_velocity: np.ndarray
    gap_mid: np.ndarray
    diffusivity: np.ndarray
    velocity_faces: np.ndarray
    peclet: np.ndarray
    bp: np.ndarray
    bm: np.ndarray
    dbp: np.ndarray
    dbm: np.ndarray
    rate_right: np.ndarray
    rate_left: np.ndarray
    exit_rate: np.ndarray
    source: np.ndarray
    source_boundary_derivative: np.ndarray
    lower: np.ndarray
    diagonal: np.ndarray
    upper: np.ndarray
    emitted: np.ndarray


def boundary_from_coordinate(coordinate, grid):
    probability = expit(coordinate)
    boundary = grid.lower_guard + grid.span * probability
    mobility = grid.span * probability * (1 - probability)
    if not np.all(np.isfinite(boundary)) or np.any(mobility <= 0):
        raise ArithmeticError("Boundary coordinate left the representable open guard.")
    if np.any(boundary <= grid.lower_guard) or np.any(boundary >= grid.upper_guard):
        raise ArithmeticError("Floating-point boundary reached a guard endpoint.")
    return boundary, mobility


def coordinate_from_boundary(boundary, grid):
    boundary = np.asarray(boundary, dtype=float)
    if np.any(boundary <= grid.lower_guard) or np.any(boundary >= grid.upper_guard):
        raise ValueError("Initial boundary must be strictly inside its guard.")
    return np.log((boundary - grid.lower_guard) / (grid.upper_guard - boundary))


def bernoulli_with_derivative(z):
    """B(z)=z/expm1(z), with a removable zero and stable large arguments."""
    z = np.asarray(z, dtype=float)
    if not np.all(np.isfinite(z)):
        raise ArithmeticError("Finite cell Peclet numbers are required.")
    value = np.empty_like(z)
    derivative = np.empty_like(z)
    small = np.abs(z) < 1e-3
    x = z[small]
    value[small] = 1 - x/2 + x*x/12 - x**4/720 + x**6/30240
    derivative[small] = -.5 + x/6 - x**3/180 + x**5/5040
    positive = z >= 50
    x = z[positive]
    e = np.exp(-x)
    value[positive] = x*e/(1-e)
    derivative[positive] = e*(1-e-x)/(1-e)**2
    negative = z <= -50
    x = -z[negative]
    e = np.exp(-x)
    positive_value = x*e/(1-e)
    positive_derivative = e*(1-e-x)/(1-e)**2
    value[negative] = positive_value + x
    derivative[negative] = -positive_derivative - 1
    ordinary = ~(small | positive | negative)
    x = z[ordinary]
    em = np.expm1(x)
    value[ordinary] = x/em
    derivative[ordinary] = (em - x*(em+1))/(em*em)
    if (not np.all(np.isfinite(value)) or not np.all(np.isfinite(derivative))
            or np.any(value < 0)):
        raise ArithmeticError("Bernoulli rates left their admitted arithmetic domain.")
    return value, derivative


def reset_source(boundary, grid):
    """Smooth positive unit-mass approximation to delta at fixed physical a.

    Its width is source_width_cells*h in reference coordinates and tends to
    zero under refinement.  This smoothing is part of the numerical scheme.
    """
    Z = grid.upper - boundary
    x_reset = (grid.reset - boundary) / Z
    centers = (np.arange(grid.cells) + .5) * grid.h
    width = grid.source_width_cells * grid.h
    displacement = centers[None, :] - x_reset[:, None]
    score = -.5 * (displacement / width)**2
    score -= score.max(axis=1, keepdims=True)
    source = np.exp(score)
    source /= source.sum(axis=1, keepdims=True)
    score_x = displacement / (width*width)
    source_x = source * (score_x - (source*score_x).sum(axis=1, keepdims=True))
    x_boundary = -(grid.upper-grid.reset) / (Z*Z)
    return source, source_x*x_boundary[:, None]


def _solve(lower, diagonal, upper, rhs, transpose=False):
    result = np.empty_like(rhs)
    for unit in range(len(diagonal)):
        ab = np.zeros((3, diagonal.shape[1]))
        if transpose:
            ab[0, 1:] = lower[unit]
            ab[2, :-1] = upper[unit]
        else:
            ab[0, 1:] = upper[unit]
            ab[2, :-1] = lower[unit]
        ab[1] = diagonal[unit]
        result[unit] = solve_banded((1, 1), ab, rhs[unit], check_finite=False)
    return result


def _generator_action(rate_right, rate_left, exit_rate, active):
    flux = rate_right*active[:, :-1] - rate_left*active[:, 1:]
    out = np.zeros_like(active)
    out[:, :-1] -= flux
    out[:, 1:] += flux
    out[:, 0] -= exit_rate*active[:, 0]
    return out


def _matrix(rate_right, rate_left, exit_rate, dt):
    units, faces = rate_right.shape
    diagonal = np.ones((units, faces+1))
    diagonal[:, :-1] += dt*rate_right
    diagonal[:, 1:] += dt*rate_left
    diagonal[:, 0] += dt*exit_rate
    return -dt*rate_right, diagonal, -dt*rate_left


def _check_state(state, p, grid):
    if np.shape(state.active) != (p.units, grid.cells):
        raise ValueError("Activity mass shape does not match the grid.")
    if np.shape(state.refractory) != (p.units, grid.delay_steps):
        raise ValueError("Refractory age mass shape does not match the grid.")
    if np.shape(state.coordinate) != (p.units,):
        raise ValueError("Boundary coordinate shape does not match the populations.")
    if not all(np.all(np.isfinite(v)) for v in
               (state.active, state.refractory, state.coordinate)):
        raise ValueError("State values must be finite.")
    if np.any(state.active < 0) or np.any(state.refractory < 0):
        raise ValueError("Forward activity and refractory masses must be nonnegative.")


def instantaneous_flux(state, p, grid):
    boundary, _ = boundary_from_coordinate(state.coordinate, grid)
    coefficient = 2*p.diffusion / ((grid.upper-boundary)**2 * grid.h**2)
    return coefficient*state.active[:, 0]


def step(state, p, grid, forcing=None):
    """One first-order guarded ALE/implicit-FV step, with its reverse tape."""
    grid.validate()
    p.validate()
    _check_state(state, p, grid)
    forcing = np.zeros(p.units) if forcing is None else np.asarray(forcing, dtype=float)
    if forcing.shape != (p.units,) or not np.all(np.isfinite(forcing)):
        raise ValueError("One finite external input per population is required.")
    b, mobility = boundary_from_coordinate(state.coordinate, grid)
    old_exit = 2*p.diffusion / ((grid.upper-b)**2 * grid.h**2)
    old_flux = old_exit*state.active[:, 0]
    drive = (p.baseline + p.weights @ old_flux + p.boundary_weights @ b
             + forcing - b)
    coordinate = state.coordinate + grid.dt*drive/p.controller_time
    b_new, mobility_new = boundary_from_coordinate(coordinate, grid)
    b_mid = (b+b_new)/2
    boundary_velocity = (b_new-b)/grid.dt
    Z = grid.upper-b_mid
    kappa = p.diffusion/(Z*Z)
    faces = np.arange(1, grid.cells)*grid.h
    velocity = -(1-faces)[None, :]*boundary_velocity[:, None]/Z[:, None]
    peclet = grid.h*velocity/kappa[:, None]
    bp, dbp = bernoulli_with_derivative(peclet)
    bm, dbm = bernoulli_with_derivative(-peclet)
    rate_right = kappa[:, None]*bm/grid.h**2
    rate_left = kappa[:, None]*bp/grid.h**2
    exit_rate = 2*kappa/grid.h**2
    source, source_b = reset_source(b_mid, grid)
    released = state.refractory[:, -1]
    rhs = state.active + released[:, None]*source
    lower, diagonal, upper = _matrix(rate_right, rate_left, exit_rate, grid.dt)
    active = _solve(lower, diagonal, upper, rhs)
    emitted = grid.dt*exit_rate*active[:, 0]
    refractory = np.empty_like(state.refractory)
    refractory[:, 1:] = state.refractory[:, :-1]
    refractory[:, 0] = emitted
    new = State(active, refractory, coordinate)
    if np.any(active < 0) or np.any(emitted < 0) or not np.all(np.isfinite(active)):
        raise ArithmeticError("Implicit positive step failed without clipping.")
    cache = StepCache(state, new, forcing, b, b_new, mobility, mobility_new,
                      old_flux, old_exit, drive, b_mid, boundary_velocity, Z,
                      kappa, velocity, peclet, bp, bm, dbp, dbm, rate_right,
                      rate_left, exit_rate, source, source_b, lower, diagonal,
                      upper, emitted)
    return new, emitted, cache


def step_jvp(state, state_tangent, p, parameter_tangent, grid,
             forcing=None, forcing_tangent=None):
    """Analytic directional derivative of the implemented numerical step."""
    new, emitted, c = step(state, p, grid, forcing)
    dp = parameter_tangent
    ds = state_tangent
    du = np.zeros(p.units) if forcing_tangent is None else forcing_tangent
    db = c.mobility_old*ds.coordinate
    Z_old = grid.upper-c.boundary_old
    dexit_old = 2/grid.h**2*(dp.diffusion/Z_old**2
                            + 2*p.diffusion*db/Z_old**3)
    dflux_old = dexit_old*state.active[:, 0] + c.exit_old*ds.active[:, 0]
    ddrive = (dp.baseline + dp.weights @ c.flux_old + p.weights @ dflux_old
              + dp.boundary_weights @ c.boundary_old + p.boundary_weights @ db
              + du - db)
    dq = (ds.coordinate + grid.dt*ddrive/p.controller_time
          - grid.dt*c.drive*dp.controller_time/p.controller_time**2)
    db_new = c.mobility_new*dq
    db_mid = (db+db_new)/2
    dvelocity_boundary = (db_new-db)/grid.dt
    dkappa = (dp.diffusion/c.gap_mid**2
              + 2*p.diffusion*db_mid/c.gap_mid**3)
    faces = np.arange(1, grid.cells)*grid.h
    dvelocity = -(1-faces)[None, :]*(
        dvelocity_boundary[:, None]/c.gap_mid[:, None]
        + c.boundary_velocity[:, None]*db_mid[:, None]/c.gap_mid[:, None]**2)
    dpeclet = grid.h*(dvelocity/c.diffusivity[:, None]
                     - c.velocity_faces*dkappa[:, None]/c.diffusivity[:, None]**2)
    dright = (dkappa[:, None]*c.bm
              - c.diffusivity[:, None]*c.dbm*dpeclet)/grid.h**2
    dleft = (dkappa[:, None]*c.bp
             + c.diffusivity[:, None]*c.dbp*dpeclet)/grid.h**2
    dexit = 2*dkappa/grid.h**2
    dsource = c.source_boundary_derivative*db_mid[:, None]
    drhs = (ds.active + ds.refractory[:, -1, None]*c.source
            + state.refractory[:, -1, None]*dsource)
    drhs += grid.dt*_generator_action(dright, dleft, dexit, new.active)
    dactive = _solve(c.lower, c.diagonal, c.upper, drhs)
    demitted = grid.dt*(dexit*new.active[:, 0] + c.exit_rate*dactive[:, 0])
    drefractory = np.empty_like(ds.refractory)
    drefractory[:, 1:] = ds.refractory[:, :-1]
    drefractory[:, 0] = demitted
    return new, emitted, State(dactive, drefractory, dq), demitted, c


def step_vjp(c, p, grid, state_cotangent, emitted_cotangent=None):
    """Reverse derivative using one transposed tridiagonal solve per unit."""
    bar_new = state_cotangent
    bar_emitted = (np.zeros(p.units) if emitted_cotangent is None
                   else np.asarray(emitted_cotangent, dtype=float).copy())
    bar_emitted += bar_new.refractory[:, 0]
    old_bar = State.zeros_like(c.old)
    old_bar.refractory[:, :-1] += bar_new.refractory[:, 1:]
    parameter_bar = ParameterTangent.zeros(p)
    active_bar = bar_new.active.copy()
    active_bar[:, 0] += grid.dt*c.exit_rate*bar_emitted
    adjoint = _solve(c.lower, c.diagonal, c.upper, active_bar, transpose=True)
    old_bar.active += adjoint
    old_bar.refractory[:, -1] += (adjoint*c.source).sum(axis=1)
    source_bar = c.old.refractory[:, -1, None]*adjoint
    b_mid_bar = (source_bar*c.source_boundary_derivative).sum(axis=1)
    right_bar = grid.dt*(adjoint[:, 1:]-adjoint[:, :-1])*c.new.active[:, :-1]
    left_bar = grid.dt*(adjoint[:, :-1]-adjoint[:, 1:])*c.new.active[:, 1:]
    exit_bar = grid.dt*c.new.active[:, 0]*(bar_emitted-adjoint[:, 0])
    kappa_bar = ((right_bar*c.bm+left_bar*c.bp).sum(axis=1)
                 + 2*exit_bar)/grid.h**2
    peclet_bar = c.diffusivity[:, None]*(
        -right_bar*c.dbm+left_bar*c.dbp)/grid.h**2
    velocity_bar = grid.h*peclet_bar/c.diffusivity[:, None]
    kappa_bar -= (grid.h*peclet_bar*c.velocity_faces
                   /c.diffusivity[:, None]**2).sum(axis=1)
    faces = np.arange(1, grid.cells)*grid.h
    factor = -(1-faces)[None, :]
    boundary_velocity_bar = (velocity_bar*factor/c.gap_mid[:, None]).sum(axis=1)
    b_mid_bar += (velocity_bar*factor*c.boundary_velocity[:, None]
                  /c.gap_mid[:, None]**2).sum(axis=1)
    parameter_bar.diffusion += kappa_bar/c.gap_mid**2
    b_mid_bar += 2*p.diffusion*kappa_bar/c.gap_mid**3
    b_old_bar = .5*b_mid_bar-boundary_velocity_bar/grid.dt
    b_new_bar = .5*b_mid_bar+boundary_velocity_bar/grid.dt
    coordinate_bar = bar_new.coordinate + c.mobility_new*b_new_bar
    old_bar.coordinate += coordinate_bar
    drive_bar = grid.dt*coordinate_bar/p.controller_time
    parameter_bar.controller_time -= (
        grid.dt*c.drive*coordinate_bar/p.controller_time**2)
    parameter_bar.baseline += drive_bar
    parameter_bar.weights += np.outer(drive_bar, c.flux_old)
    parameter_bar.boundary_weights += np.outer(drive_bar, c.boundary_old)
    old_flux_bar = p.weights.T @ drive_bar
    b_old_bar += p.boundary_weights.T @ drive_bar-drive_bar
    old_bar.active[:, 0] += c.exit_old*old_flux_bar
    old_exit_bar = c.old.active[:, 0]*old_flux_bar
    Z_old = grid.upper-c.boundary_old
    parameter_bar.diffusion += 2*old_exit_bar/(grid.h**2*Z_old**2)
    b_old_bar += 4*p.diffusion*old_exit_bar/(grid.h**2*Z_old**3)
    old_bar.coordinate += c.mobility_old*b_old_bar
    return old_bar, parameter_bar, drive_bar


def rollout(state, p, grid, steps, forcing=None, retain_tape=False):
    if not isinstance(steps, int) or steps < 1:
        raise ValueError("A positive fixed number of steps is required.")
    forcing = np.zeros((steps, p.units)) if forcing is None else np.asarray(forcing)
    if forcing.shape != (steps, p.units):
        raise ValueError("Input time series has incorrect shape.")
    tape = []
    emissions = np.empty((steps, p.units))
    current = state
    for n in range(steps):
        current, emissions[n], cache = step(current, p, grid, forcing[n])
        if retain_tape:
            tape.append(cache)
    return current, emissions, tape


def rollout_jvp(state, tangent, p, parameter_tangent, grid, steps,
                forcing=None, forcing_tangent=None):
    forcing = np.zeros((steps, p.units)) if forcing is None else np.asarray(forcing)
    forcing_tangent = (np.zeros_like(forcing) if forcing_tangent is None
                       else np.asarray(forcing_tangent))
    emissions = np.empty((steps, p.units))
    tangent_emissions = np.empty_like(emissions)
    current, direction = state, tangent
    for n in range(steps):
        current, emissions[n], direction, tangent_emissions[n], _ = step_jvp(
            current, direction, p, parameter_tangent, grid,
            forcing[n], forcing_tangent[n])
    return current, emissions, direction, tangent_emissions


def rollout_vjp(tape, p, grid, final_cotangent, emission_cotangents=None,
                intermediate_cotangents=None):
    if not tape:
        raise ValueError("A retained forward tape is required.")
    emission_cotangents = (np.zeros((len(tape), p.units)) if emission_cotangents is None
                           else np.asarray(emission_cotangents))
    parameter_bar = ParameterTangent.zeros(p)
    forcing_bar = np.empty((len(tape), p.units))
    current = final_cotangent
    for n in range(len(tape)-1, -1, -1):
        if intermediate_cotangents is not None:
            local = intermediate_cotangents[n]
            current = State(current.active+local.active,
                            current.refractory+local.refractory,
                            current.coordinate+local.coordinate)
        current, increment, forcing_bar[n] = step_vjp(
            tape[n], p, grid, current, emission_cotangents[n])
        parameter_bar.add_(increment)
    return current, parameter_bar, forcing_bar


def stationary_state(boundaries, p, grid):
    """Numerical stationary law at fixed boundaries, without adjusting parameters.

    The returned law is an exact fixed point of the activity/age discretization
    when the controller drive is zero.  The caller must set baseline=b-W@rate
    minus boundary_weights@b for a stationary coupled controller.
    Analytic PDE comparison is separate.
    """
    grid.validate()
    p.validate()
    boundaries = np.asarray(boundaries, dtype=float)
    if boundaries.shape != (p.units,):
        raise ValueError("One fixed boundary per population is required.")
    coordinate = coordinate_from_boundary(boundaries, grid)
    kappa = p.diffusion/(grid.upper-boundaries)**2
    rates = np.repeat((kappa/grid.h**2)[:, None], grid.cells-1, axis=1)
    exit_rate = 2*kappa/grid.h**2
    lower = -rates
    upper = -rates
    diagonal = np.zeros((p.units, grid.cells))
    diagonal[:, :-1] += rates
    diagonal[:, 1:] += rates
    diagonal[:, 0] += exit_rate
    source, _ = reset_source(boundaries, grid)
    occupation = _solve(lower, diagonal, upper, source)
    mean_active = occupation.sum(axis=1)
    rate = 1/(grid.delay+mean_active)
    active = rate[:, None]*occupation
    refractory = np.repeat((grid.dt*rate)[:, None], grid.delay_steps, axis=1)
    return State(active, refractory, coordinate), {
        "rate": rate, "mean_active": mean_active,
        "controller_baseline": (boundaries-p.weights @ rate
                                -p.boundary_weights @ boundaries),
        "source": source,
    }


def density_cell_averages(state, grid):
    """Physical y-density averages, including the moving-domain Jacobian."""
    boundary, _ = boundary_from_coordinate(state.coordinate, grid)
    widths = (grid.upper-boundary)*grid.h
    return state.active/widths[:, None]


def physical_cell_centers(state, grid):
    """Coordinates for external same-generator frozen-boundary readouts."""
    boundary, mobility = boundary_from_coordinate(state.coordinate, grid)
    x = (np.arange(grid.cells)+.5)*grid.h
    y = boundary[:, None]+(grid.upper-boundary)[:, None]*x[None, :]
    coordinate_derivative = mobility[:, None]*(1-x)[None, :]
    return y, boundary, coordinate_derivative


def mass_weighted_readout(state, activity_values, refractory_values=None):
    """Quadrature readout; values may contain multiple channels on their last axis.

    This never feeds an equity/call value back as an extra physical force.
    The caller supplies values evaluated from the declared frozen generator.
    """
    values = np.asarray(activity_values, dtype=float)
    if values.ndim != 3 or values.shape[:2] != state.active.shape:
        raise ValueError("Activity values must have shape (units,cells,channels).")
    result = np.einsum('un,unc->uc', state.active, values)
    if refractory_values is not None:
        refractory_values = np.asarray(refractory_values, dtype=float)
        if refractory_values.shape != (*state.refractory.shape, values.shape[-1]):
            raise ValueError("Refractory readout values have incompatible shape.")
        result += np.einsum('um,umc->uc', state.refractory, refractory_values)
    return result


def mass_weighted_readout_jvp(state, tangent, values, values_tangent,
                             refractory_values=None, refractory_values_tangent=None):
    """The caller includes both point-motion and boundary/parameter value derivatives."""
    result = (mass_weighted_readout(tangent, values, refractory_values)
              + mass_weighted_readout(state, values_tangent,
                                      refractory_values_tangent))
    return result


def dot_state(a, b):
    return float(np.sum(a.active*b.active)+np.sum(a.refractory*b.refractory)
                 +np.sum(a.coordinate*b.coordinate))


def dot_parameters(a, b):
    return float(np.sum(a.diffusion*b.diffusion)
                 +np.sum(a.controller_time*b.controller_time)
                 +np.sum(a.baseline*b.baseline)+np.sum(a.weights*b.weights)
                 +np.sum(a.boundary_weights*b.boundary_weights))

