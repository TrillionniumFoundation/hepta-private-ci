"""Conditional smooth-flow orbit/event derivatives; no reset or task training."""
from collections import Counter
from dataclasses import dataclass, replace
import hashlib
import json
from pathlib import Path
import sys
import numpy as np
from scipy.integrate import solve_ivp

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / 'fixed_upper_phase_20261222'))
from phase import PhaseCell


def checked(value, shape):
    out = np.asarray(value, dtype=float)
    if out.shape != shape or not np.all(np.isfinite(out)):
        raise ValueError(f'finite array with shape {shape} required')
    return out


@dataclass(frozen=True)
class Settings:
    rtol: float = 3e-11
    atol: float = 1e-12
    max_step: float = .1
    horizon: float = 60.
    speed_floor: float = 1e-7
    gap_floor: float = 1e-5
    root_tolerance: float = 1e-10
    root_evaluations: int = 8

    def __post_init__(self):
        values = tuple(vars(self).values())
        if not all(np.isfinite(v) and v > 0 for v in values):
            raise ValueError('positive finite integration/conditioning settings required')
        if isinstance(self.root_evaluations, bool) or int(self.root_evaluations) != self.root_evaluations:
            raise ValueError('integer root evaluation budget required')


class Orbit:
    """Fixed physical controls (u,B,b), upward section x=b and coordinate v."""
    def __init__(self, parameters, *, cell=None, settings=None, work=None, journal=None):
        p = checked(parameters, (3,)).copy()
        if p[1] < 0:
            raise ValueError('nonnegative regenerative weight required')
        self.parameters = tuple(float(x) for x in p)
        self.cell = PhaseCell(boundary=float(p[2])) if cell is None else replace(cell, boundary=float(p[2]))
        self.settings = Settings() if settings is None else settings
        if not isinstance(self.settings, Settings):
            raise ValueError('Settings instance required')
        self.work = Counter() if work is None else work
        self.journal = [] if journal is None else journal
        self.work['operator_constructions'] += 1
        self.signature = json.dumps(dict(parameters=self.parameters,
            cell=self.cell.configuration(), settings=vars(self.settings)), sort_keys=True)

    def field(self, state, *, partials=False):
        self.work['field_bundle_attempts'] += 1
        x, v = checked(state, (2,))
        u, B, b = self.parameters
        c = self.cell
        call, risk, cx, px = c.channels(float(x))
        F = np.array([u-c.damping*x-c.restoring*call-B*risk-v,
                      c.epsilon*(x-c.gamma*v)])
        A = np.array([[-c.damping-c.restoring*cx-B*px, -1.],
                      [c.epsilon, -c.epsilon*c.gamma]])
        Q = None
        if partials:
            self.work['shape_bundle_attempts'] += 1
            point = min(max(float(x), b), c.model.upper)
            scalar = c.scalar
            cb = (scalar.normalized_call_cost_derivative(point)*scalar.cost_slope
                  if b < x < c.model.upper else 0.)
            pb = scalar.risk_cost_derivative(point)*scalar.cost_slope
            Q = checked([[1., -risk, -c.restoring*cb-B*pb], [0., 0., 0.]], (2, 3))
        return checked(F, (2,)), checked(A, (2, 2)), Q

    def _rhs(self, kind):
        def rhs(time, y):
            self.work[kind+'_rhs_attempts'] += 1
            F, A, Q = self.field(y[:2], partials=kind != 'physical')
            if kind == 'physical':
                return F
            if kind == 'variational':
                return np.r_[F, (A@y[2:6].reshape(2, 2)).ravel(),
                    (A@y[6:12].reshape(2, 3)+Q).ravel(), np.trace(A)]
            return np.r_[F, -A.T@y[2:4], -y[2:4]@Q]
        return rhs

    def _event(self, direction):
        def event(time, y):
            self.work['section_callback_attempts'] += 1
            return y[0]-self.parameters[2]
        event.direction, event.terminal = direction, True
        return event

    def _integrate(self, kind, span, initial, direction=None):
        self.work['ivp_attempts'] += 1
        s = self.settings
        try:
            sol = solve_ivp(self._rhs(kind), span, initial, method='DOP853',
                rtol=s.rtol, atol=s.atol, max_step=s.max_step, dense_output=True,
                events=None if direction is None else self._event(direction))
            self.work['completed_ivp_reported_nfev'] += sol.nfev
            if not sol.success or not np.all(np.isfinite(sol.y)):
                raise ArithmeticError('IVP failed or produced nonfinite values')
            self.work['ivp_completed'] += 1
            if direction is not None and len(sol.t_events[0]) != 1:
                raise ArithmeticError('requested transverse section return not resolved')
            return sol
        except Exception:
            self.work['ivp_or_event_failures'] += 1
            raise

    def _speed(self, state, direction):
        speed = self.field(state)[0][0]
        if direction*speed <= self.settings.speed_floor:
            raise ArithmeticError('section orientation/transversality unresolved')
        return float(speed)

    def first_up(self, initial):
        initial = checked(initial, (2,))
        if abs(initial[0]-self.parameters[2]) <= self.settings.speed_floor:
            raise ValueError('seed must be away from the section')
        sol = self._integrate('physical', (0., self.settings.horizon), initial, 1)
        self._speed(sol.y[:2, -1], 1)
        return float(sol.y[1, -1])

    def _full_return(self, initial, kind):
        self._speed(initial[:2], 1)
        down = self._integrate(kind, (0., self.settings.horizon), initial, -1)
        self._speed(down.y[:2, -1], -1)
        if down.t[-1] >= self.settings.horizon:
            raise ArithmeticError('no remaining clock interval for a full return')
        up = self._integrate(kind, (float(down.t[-1]), self.settings.horizon), down.y[:, -1], 1)
        self._speed(up.y[:2, -1], 1)
        return down, up

    def return_map(self, q):
        self.work['return_map_attempts'] += 1
        q = float(checked([q], (1,))[0])
        initial = np.r_[self.parameters[2], q, np.eye(2).ravel(), [0., 0., 1., 0., 0., 0.], 0.]
        down, up = self._full_return(initial, 'variational')
        end = up.y[:, -1]
        M, S = end[2:6].reshape(2, 2), end[6:12].reshape(2, 3)
        F = self.field(end[:2])[0]
        tq = -M[0, 1]/F[0]
        tp = -(S[0]+np.array([0., 0., -1.]))/F[0]
        pq = M[1, 1]+F[1]*tq
        pp = S[1]+F[1]*tp
        times = np.linspace(0., up.t[-1], 257)
        self.work['dense_sample_points'] += len(times)
        path = checked(np.array([down.sol(t) if t <= down.t[-1] else up.sol(t) for t in times]), (257, 13))
        result = dict(signature=self.signature, q=q, returned_q=float(end[1]),
            residual=float(end[1]-q), period=float(up.t[-1]), M=M, S=S, F_end=F,
            divergence=float(end[12]), P_q=float(pq), P_p=pp, T_q=float(tq), T_p=tp,
            times=times, augmented_path=path)
        checked(np.r_[pq, pp, tq, tp, end], (21,))
        return result

    def cycle(self, guess):
        self.work['cycle_root_attempts'] += 1
        history, q = [], float(guess)
        attempt = dict(parameters=self.parameters, settings=vars(self.settings), history=history, completed=False)
        self.journal.append(attempt)
        try:
            for _ in range(int(self.settings.root_evaluations)):
                self.work['cycle_root_evaluations'] += 1
                r = self.return_map(q)
                history.append(dict(q=q, residual=r['residual'], P_q=r['P_q'], period=r['period']))
                gap = 1-r['P_q']
                if abs(gap) <= self.settings.gap_floor:
                    raise ArithmeticError('periodic fixed-point conditioning unresolved')
                if abs(r['residual']) <= self.settings.root_tolerance:
                    r.update(root_history=history, q_p=r['P_p']/gap)
                    r['period_p'] = r['T_p']+r['T_q']*r['q_p']
                    checked(np.r_[r['q_p'], r['period_p']], (6,))
                    self.work['cycle_roots_completed'] += 1
                    attempt['completed'] = True
                    return r
                q += r['residual']/gap
            raise ArithmeticError('periodic fixed point did not meet the fixed root budget')
        except Exception as error:
            self.work['cycle_root_failures'] += 1
            attempt['error'] = str(error)
            raise

    def phase(self, cycle):
        if cycle['signature'] != self.signature:
            raise ValueError('cycle and physical/numerical configuration differ')
        if not (0 < cycle['period'] < self.settings.horizon and
                abs(cycle['residual']) <= self.settings.root_tolerance and
                0 < cycle['P_q'] < 1-self.settings.gap_floor):
            raise ArithmeticError('resolved attracting transverse cycle required for asymptotic phase')
        q, M = cycle['q'], checked(cycle['M'], (2, 2))
        F = self.field([self.parameters[2], q])[0]
        border = np.block([[M.T-np.eye(2), np.array([[1.], [0.]])],
                           [F.reshape(1, 2), np.zeros((1, 1))]])
        self.work['linear_solve_attempts'] += 1
        self.work['linear_solve_rhs_columns'] += 1
        try:
            solved = checked(np.linalg.solve(border, [0., 0., 1.]), (3,))
            self.work['linear_solves_completed'] += 1
        except Exception:
            self.work['linear_solve_failures'] += 1
            raise
        initial = np.r_[self.parameters[2], q, solved[:2], np.zeros(3)]
        sol = self._integrate('adjoint', (0., cycle['period']), initial)
        times = checked(cycle['times'], (257,))
        self.work['dense_sample_points'] += len(times)
        path = checked(sol.sol(times).T, (257, 7))
        products = np.array([y[2:4]@self.field(y[:2])[0] for y in path])
        return dict(Z0=solved[:2], border=border, lagrange=float(solved[2]),
            border_residual=float(np.max(np.abs(border@solved-[0., 0., 1.]))),
            periodicity_error=float(np.max(np.abs(path[-1, 2:4]-solved[:2]))),
            normalization_error=float(np.max(np.abs(products-1))),
            integral_period_p=path[-1, 4:7], path=path,
            flow_tangent_error=float(np.max(np.abs(M@F-F))),
            event_covector0=np.array([1., 0.])/F[0])

    def event_times(self, recovery, count=8):
        if isinstance(count, bool) or not isinstance(count, int) or count < 1:
            raise ValueError('positive integer return count required')
        state, elapsed, result = np.array([self.parameters[2], float(recovery)]), 0., []
        attempt = dict(kind='physical_event_sequence', initial=state.copy(), count=count,
                       times=result, completed=False)
        self.journal.append(attempt)
        try:
            for _ in range(count):
                self.work['physical_full_return_attempts'] += 1
                _, up = self._full_return(state, 'physical')
                elapsed += float(up.t[-1])
                result.append(elapsed)
                state = up.y[:, -1].copy()
            attempt['completed'] = True
        except Exception as error:
            attempt['error'] = str(error)
            raise
        return np.asarray(result)


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()
