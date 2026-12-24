"""Three-state phase dynamics with exact relaxed boundary and RK4 x/v flow.

Controls (u,K) are held over a macro step. All stage boundaries come from
the same initial b and one target beta(K). The output margin is x-b.
"""
from dataclasses import dataclass, field
import json
import math
from pathlib import Path
import sys
from types import MappingProxyType
import numpy as np

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE/'fixed_upper_cost_20261222'))
from fixed_upper import FixedUpperModel


def frozen(value):
    a = np.asarray(value, dtype=np.float64, order='C')
    return np.frombuffer(a.tobytes(), dtype=np.float64).reshape(a.shape)


def checked(value, shape, name):
    a = np.asarray(value, dtype=np.float64)
    if a.shape != tuple(shape) or not np.all(np.isfinite(a)):
        raise ValueError(f'{name} requires finite shape {tuple(shape)}')
    return frozen(a)


@dataclass(frozen=True)
class Observation:
    value: np.ndarray
    jacobian: np.ndarray
    actual_cost: float


@dataclass(frozen=True)
class Step:
    signature: str
    before: np.ndarray
    control: np.ndarray
    after: np.ndarray
    observation: Observation
    target_boundary: float
    target_derivative: float
    target_cost_residual: float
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
class Sequence:
    signature: str
    initial: np.ndarray
    controls: np.ndarray
    states: np.ndarray
    outputs: np.ndarray
    steps: tuple


@dataclass(frozen=True)
class MovingPhase:
    model: FixedUpperModel = field(default_factory=FixedUpperModel)
    restoring: float = 1.
    risk_weight: float = 6.2594850859985565
    damping: float = .1
    epsilon: float = .1
    gamma: float = 1.
    relaxation: float = 2.
    dt: float = .1
    substeps: int = 2
    cost_box: tuple = (.2, .8)
    profile = 'hepta.hcsn.fixed-H.moving-boundary-phase.exact-b-rk4.v1'

    def __post_init__(self):
        values = (self.restoring, self.risk_weight, self.damping, self.epsilon,
                  self.gamma, self.relaxation, self.dt)
        if not all(math.isfinite(v) for v in values):
            raise ValueError('finite dynamics parameters required')
        if min(self.restoring, self.risk_weight) < 0 or min(values[2:]) <= 0:
            raise ValueError('nonnegative channel weights and positive rates required')
        if isinstance(self.substeps, bool) or not isinstance(self.substeps, (int, np.integer)) or self.substeps < 1:
            raise ValueError('positive integer substep count required')
        box = tuple(float(v) for v in self.cost_box)
        if len(box) != 2 or not all(math.isfinite(v) for v in box):
            raise ValueError('finite cost interval required')
        if not max(0., self.model.minimum_cost) < box[0] < box[1]:
            raise ValueError('cost interval must lie in the positive compatible range')
        bounds = (self.model.solve_cost(box[1]).boundary, self.model.solve_cost(box[0]).boundary)
        object.__setattr__(self, 'cost_box', box)
        object.__setattr__(self, 'boundary_box', bounds)
        object.__setattr__(self, 'substeps', int(self.substeps))

    def configuration(self):
        return dict(profile=self.profile, physics=vars(self.model), restoring=self.restoring,
            risk_weight=self.risk_weight, damping=self.damping, epsilon=self.epsilon,
            gamma=self.gamma, relaxation=self.relaxation, dt=self.dt, substeps=self.substeps,
            cost_box=self.cost_box, boundary_box=self.boundary_box,
            output_order=['Call','Risk','x_minus_actual_b','actual_b'])

    def signature(self):
        return json.dumps(self.configuration(), sort_keys=True, separators=(',', ':'), allow_nan=False)

    def state(self, value):
        value = checked(value, (3,), 'state (x,v,b)')
        if not self.boundary_box[0] <= value[2] <= self.boundary_box[1]:
            raise ValueError('actual boundary lies outside the invariant box')
        return value

    def channels(self, x, boundary):
        if not math.isfinite(x) or not self.boundary_box[0] <= boundary <= self.boundary_box[1]:
            raise ValueError('finite x and admissible actual boundary required')
        fields = self.model.fields(boundary)
        point = min(max(x, boundary), self.model.upper)
        scale = fields.call(self.model.upper)
        h, gap = fields.hitting(point), fields._one_minus_hitting(point)
        reset_gap = fields._one_minus_hitting(self.model.reset)
        amplitude = self.model.missing/(self.model.missing+self.model.survival*reset_gap**2)
        risk = amplitude*h*(2-h)
        risk_b = fields.risk_cost_derivative(point)*fields.cost_slope
        if x <= boundary:
            call, call_x, risk_x, call_b = 0., 0., 0., 0.
        elif x >= self.model.upper:
            call, call_x, risk_x, call_b = 1., 0., 0., 0.
        else:
            call = fields.call(point)/scale
            call_x = fields.call_slope(point)/scale
            risk_x = 2*amplitude*gap*fields.hitting_slope(point)
            call_b = fields.normalized_call_cost_derivative(point)*fields.cost_slope
        values = np.array([call, risk, call_x, risk_x, call_b, risk_b, fields.cost])
        if not np.all(np.isfinite(values)):
            raise ArithmeticError('actual-boundary channel or shape derivative is unresolved')
        return values

    def observation(self, state):
        state = self.state(state)
        c, p, cx, px, cb, pb, actual_cost = self.channels(state[0], state[2])
        value = np.array([c, p, state[0]-state[2], state[2]])
        jacobian = np.array([[cx, 0., cb], [px, 0., pb], [1., 0., -1.], [0., 0., 1.]])
        return Observation(frozen(value), frozen(jacobian), float(actual_cost))

    def continuous_state_jacobian(self, state):
        state = self.state(state)
        _, _, cx, px, cb, pb, _ = self.channels(state[0], state[2])
        return frozen([[-self.damping-self.restoring*cx-self.risk_weight*px, -1.,
                         -self.restoring*cb-self.risk_weight*pb],
                        [self.epsilon, -self.epsilon*self.gamma, 0.],
                        [0., 0., -self.relaxation]])

    def step(self, before, control):
        before = self.state(before)
        control = checked(control, (2,), 'held control (u,K)')
        if not self.cost_box[0] <= control[1] <= self.cost_box[1]:
            raise ValueError('held target cost is outside its box')
        target = self.model.solve_cost(float(control[1]))
        subdt = self.dt/self.substeps
        states = np.empty((self.substeps, 4, 2))
        values = np.empty_like(states)
        boundaries, costs, fx, fb, qs, alphas = [
            np.empty((self.substeps, 4)) for _ in range(6)]
        current = np.array(before[:2], copy=True)
        for substep in range(self.substeps):
            for stage, fraction in enumerate((0., .5, .5, 1.)):
                local = current if stage == 0 else current+fraction*subdt*values[substep, stage-1]
                absolute_time = (substep+fraction)*subdt
                q = math.exp(-self.relaxation*absolute_time)
                alpha = -math.expm1(-self.relaxation*absolute_time)
                boundary = before[2]+alpha*(target.boundary-before[2])
                c, p, cx, px, cb, pb, actual_cost = self.channels(float(local[0]), boundary)
                rhs = np.array([control[0]-self.damping*local[0]-self.restoring*c-
                                self.risk_weight*p-local[1],
                                self.epsilon*(local[0]-self.gamma*local[1])])
                if not np.all(np.isfinite(rhs)):
                    raise ArithmeticError('nonfinite stage vector field')
                states[substep, stage], values[substep, stage] = local, rhs
                boundaries[substep, stage], costs[substep, stage] = boundary, actual_cost
                fx[substep, stage] = -self.damping-self.restoring*cx-self.risk_weight*px
                fb[substep, stage] = -self.restoring*cb-self.risk_weight*pb
                qs[substep, stage], alphas[substep, stage] = q, alpha
            k = values[substep]
            current = current+subdt/6*(k[0]+2*k[1]+2*k[2]+k[3])
        q, alpha = math.exp(-self.relaxation*self.dt), -math.expm1(-self.relaxation*self.dt)
        after = self.state([*current, before[2]+alpha*(target.boundary-before[2])])
        return Step(self.signature(), before, control, after, self.observation(after),
            target.boundary, target.db_dcost, target.cost_residual,
            frozen(states), frozen(values), frozen(boundaries), frozen(costs),
            frozen(fx), frozen(fb), frozen(qs), frozen(alphas), q, alpha)

    def pullback(self, step, *, terminal=None, output=None):
        if not isinstance(step, Step) or step.signature != self.signature():
            raise ValueError('step belongs to a different moving-phase configuration')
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
        control_bar = np.array([drive, target_b*step.target_derivative])
        if not np.all(np.isfinite(np.r_[state_bar, control_bar])):
            raise ArithmeticError('nonfinite moving-phase adjoint')
        return MappingProxyType(dict(state=frozen(state_bar), control=frozen(control_bar)))

    def run(self, initial, controls):
        initial = self.state(initial)
        controls = np.asarray(controls, dtype=float)
        if controls.ndim != 2 or controls.shape[1] != 2:
            raise ValueError('controls require shape (time,2)')
        controls = checked(controls, controls.shape, 'controls')
        state, records = initial, []
        states, outputs = [initial], []
        for control in controls:
            record = self.step(state, control)
            state = record.after
            records.append(record)
            states.append(state)
            outputs.append(record.observation.value)
        return Sequence(self.signature(), initial, controls, frozen(states),
                        frozen(np.asarray(outputs).reshape(-1, 4)), tuple(records))

    def vjp(self, sequence, *, outputs=None, terminal=None):
        if not isinstance(sequence, Sequence) or sequence.signature != self.signature():
            raise ValueError('sequence belongs to a different moving-phase configuration')
        outputs = checked(np.zeros_like(sequence.outputs) if outputs is None else outputs,
                          sequence.outputs.shape, 'sequence output seeds')
        carry = checked(np.zeros(3) if terminal is None else terminal, (3,), 'terminal seed')
        control_bars = np.empty_like(sequence.controls)
        for index in reversed(range(len(sequence.steps))):
            bar = self.pullback(sequence.steps[index], terminal=carry, output=outputs[index])
            carry, control_bars[index] = bar['state'], bar['control']
        return MappingProxyType(dict(initial=carry, controls=frozen(control_bars)))
