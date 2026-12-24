"""Direct held-boundary control for the frozen moving-phase numerical flow.

K_H(target) is retained as analytic metadata. No cost inverse is used by step
or pullback. The inherited fixed cost-box construction still solves its two
endpoints once; it is not part of the per-step inverse count.
"""
from dataclasses import dataclass
import math
from pathlib import Path
import sys
from types import MappingProxyType
import numpy as np

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE/'fixed_upper_moving_phase_20261222'))
from moving import MovingPhase, checked, frozen


@dataclass(frozen=True)
class TargetStep:
    signature: str
    before: np.ndarray
    control: np.ndarray
    after: np.ndarray
    observation: object
    target_boundary: float
    target_cost: float
    target_cost_slope: float
    stage_states: np.ndarray
    stage_rhs: np.ndarray
    stage_boundaries: np.ndarray
    stage_actual_costs: np.ndarray
    stage_x_slopes: np.ndarray
    stage_b_slopes: np.ndarray
    stage_q: np.ndarray
    stage_alpha: np.ndarray
    final_q: float
    final_alpha: float


@dataclass(frozen=True)
class DirectTargetPhase(MovingPhase):
    profile = 'hepta.hcsn.fixed-H.direct-target-moving-phase.exact-b-rk4.v1'

    def configuration(self):
        result = super().configuration()
        result.update(control_order=['drive', 'target_boundary'],
            target_cost_semantics='analytic K_H(target_boundary); metadata, not a held cost input',
            target_derivative='identity with respect to the second control',
            cost_inverse_calls_per_step=0,
            relation_to_cost_mode='equal held target implies the same discrete state map; parameterization differs')
        return result

    def step(self, before, control):
        before = self.state(before)
        control = checked(control, (2,), 'held drive and target boundary')
        target = float(control[1])
        if not self.boundary_box[0] <= target <= self.boundary_box[1]:
            raise ValueError('held target boundary outside invariant box')
        semantic = self.model.fields(target)
        if not math.isfinite(semantic.cost) or not semantic.cost_slope < 0:
            raise ArithmeticError('analytic target-cost semantics unresolved')
        h = self.dt/self.substeps
        states = np.empty((self.substeps, 4, 2))
        values = np.empty_like(states)
        boundaries, costs, fx, fb, qs, alphas = [
            np.empty((self.substeps, 4)) for _ in range(6)]
        current = np.array(before[:2], copy=True)
        for substep in range(self.substeps):
            for stage, fraction in enumerate((0., .5, .5, 1.)):
                local = current if stage == 0 else current+fraction*h*values[substep, stage-1]
                absolute_time = (substep+fraction)*h
                q = math.exp(-self.relaxation*absolute_time)
                alpha = -math.expm1(-self.relaxation*absolute_time)
                boundary = before[2]+alpha*(target-before[2])
                c, p, cx, px, cb, pb, actual_cost = self.channels(float(local[0]), boundary)
                rhs = np.array([control[0]-self.damping*local[0]-self.restoring*c-
                                self.risk_weight*p-local[1],
                                self.epsilon*(local[0]-self.gamma*local[1])])
                if not np.all(np.isfinite(rhs)):
                    raise ArithmeticError('nonfinite direct-target stage vector field')
                states[substep, stage], values[substep, stage] = local, rhs
                boundaries[substep, stage], costs[substep, stage] = boundary, actual_cost
                fx[substep, stage] = -self.damping-self.restoring*cx-self.risk_weight*px
                fb[substep, stage] = -self.restoring*cb-self.risk_weight*pb
                qs[substep, stage], alphas[substep, stage] = q, alpha
            k = values[substep]
            current = current+h/6*(k[0]+2*k[1]+2*k[2]+k[3])
        q, alpha = math.exp(-self.relaxation*self.dt), -math.expm1(-self.relaxation*self.dt)
        after = self.state([*current, before[2]+alpha*(target-before[2])])
        return TargetStep(self.signature(), before, control, after, self.observation(after),
            target, float(semantic.cost), float(semantic.cost_slope),
            frozen(states), frozen(values), frozen(boundaries), frozen(costs),
            frozen(fx), frozen(fb), frozen(qs), frozen(alphas), q, alpha)

    def pullback(self, step, *, terminal=None, output=None):
        if not isinstance(step, TargetStep) or step.signature != self.signature():
            raise ValueError('step belongs to a different direct-target configuration')
        terminal = checked(np.zeros(3) if terminal is None else terminal, (3,), 'terminal seed')
        output = checked(np.zeros(4) if output is None else output, (4,), 'output seed')
        seed = terminal+step.observation.jacobian.T@output
        carry = np.array(seed[:2], copy=True)
        old_b, target_b, drive = step.final_q*seed[2], step.final_alpha*seed[2], 0.
        h = self.dt/self.substeps
        a = self.epsilon*self.gamma
        for substep in reversed(range(self.substeps)):
            old_xy = carry.copy()
            rhs_bars = np.array([h/6*carry, h/3*carry, h/3*carry, h/6*carry])
            for stage in (3, 2, 1, 0):
                gx, gv = rhs_bars[stage]
                drive += gx
                boundary_bar = step.stage_b_slopes[substep, stage]*gx
                old_b += step.stage_q[substep, stage]*boundary_bar
                target_b += step.stage_alpha[substep, stage]*boundary_bar
                local_bar = np.array([step.stage_x_slopes[substep, stage]*gx+self.epsilon*gv,
                                      -gx-a*gv])
                old_xy += local_bar
                if stage:
                    rhs_bars[stage-1] += (h if stage == 3 else h/2)*local_bar
            carry = old_xy
        state_bar = np.r_[carry, old_b]
        control_bar = np.array([drive, target_b])
        if not np.all(np.isfinite(np.r_[state_bar, control_bar])):
            raise ArithmeticError('nonfinite direct-target adjoint')
        return MappingProxyType(dict(state=frozen(state_bar), control=frozen(control_bar)))
