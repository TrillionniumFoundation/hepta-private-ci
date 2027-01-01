"""Finite-horizon Gaussian-node Bayes research consumer; no owner authority."""
from dataclasses import dataclass
import hashlib
import json
import math

SCHEMA = 'hepta.gaussian-node-bayes.reference.r0'
MAX_HORIZON = 64
NODES = 33
QUALIFIED_RULES = {
    '961d9cce0831c2d17d35d167fc96a93769e598daf0059d1cb741a4aa4089a6d1': (1, 1, 'lower'),
    'b675c739c9b95aebdd95a0c9de1eb70aadb0e6a4d616154942ebcd5ca92ab5b1': (1, 1, 'upper'),
    'c700ae71af7494640e8e9f1d7c6169bdb28c53a1fcaab4f1d8aa4be62d749e37': (2, 1, 'upper'),
    'd5406372beef07c409e8a812022ea1a86576eb9bc33514f8dfc04e9856dc6b84': (1, 3, 'lower'),
    '93fe40f7b2a12b3fce59cb38a3216e91ac5bbfc38012cc9a07c920f3270ccfa9': (2, 2, 'lower'),
    'ef7e470140940fdf76528cfa003a4609c7712d7b6c3d84c87cd54c41928fd52c': (2, 2, 'upper'),
}


def exact_int(value, low, high, label):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(label)
    return value


def read_qualified_rule(raw, side):
    if type(raw) is not bytes:
        raise ValueError('complete immutable original rule bytes required')
    digest = hashlib.sha256(raw).hexdigest()
    known = QUALIFIED_RULES.get(digest)
    if known is None or known[2] != side:
        raise ValueError('rule is not an original qualified record for this axis')
    record = json.loads(raw)
    cfg = record['config']
    if (cfg['alpha'], cfg['beta'], cfg['side']) != known or cfg['nodes'] != NODES:
        raise ValueError('qualified rule configuration differs')
    if record['float_weights_renormalized'] is not False or len(record['nodes']) != NODES:
        raise ValueError('complete original unnormalised literals required')
    nodes, weights = [], []
    for row in record['nodes']:
        x, w = float.fromhex(row['f64_node_hex']), float.fromhex(row['f64_weight_hex'])
        inside = 0 < x < 0.5 if side == 'lower' else 0.5 < x < 1
        if (not math.isfinite(x) or not math.isfinite(w) or w <= 0 or not inside
                or row['f64_node_hex'] != x.hex() or row['f64_weight_hex'] != w.hex()):
            raise ValueError('positive interior canonical literals required')
        if nodes and x <= nodes[-1]:
            raise ValueError('strictly ordered nodes required')
        nodes.append(x); weights.append(w)
    return digest, known[:2], tuple(nodes), tuple(weights)


@dataclass(frozen=True)
class State:
    model_id: str
    cursor: int
    masses: tuple


@dataclass(frozen=True)
class Step:
    state: State
    forecast_plus: float
    evidence: float
    transition_contributions: int


class GaussianNodeBayes:
    """Joint state order: (negative/positive, p-node, h-node).

    Parameters are fixed within a flow. There is no first-observation hazard.
    F64 arithmetic is separate from the exact-real projection theorem. The
    identifier binds schema and rules; it does not authenticate Python execution.
    """
    def __init__(self, p_rule, h_rule, horizon=MAX_HORIZON):
        self.horizon = exact_int(horizon, 1, MAX_HORIZON, 'horizon')
        pd, ps, self._p, wp = read_qualified_rule(p_rule, 'upper')
        hd, hs, self._h, wh = read_qualified_rule(h_rule, 'lower')
        self.shapes = (*ps, *hs)
        self.config = dict(schema=SCHEMA, horizon=horizon, p_rule_sha256=pd,
                           h_rule_sha256=hd, initial_plus=[1, 2],
                           first_observation_has_hazard=False,
                           literal_weight_normalization='one joint F64 fsum before first observation',
                           complement_profile='F64 subtraction from one')
        wire = json.dumps(self.config, sort_keys=True, separators=(',', ':')).encode()
        self.identity = hashlib.sha256(wire).hexdigest()
        self._p_not = tuple(1.0 - x for x in self._p)
        self._h_not = tuple(1.0 - x for x in self._h)
        products = tuple(a * b for a in wp for b in wh)
        self.literal_joint_weight_sum_f64 = math.fsum(products)
        if not math.isfinite(self.literal_joint_weight_sum_f64) or self.literal_joint_weight_sum_f64 <= 0:
            raise ArithmeticError('positive finite prior weight sum required')
        self._initial_half = tuple(0.5 * (x / self.literal_joint_weight_sum_f64) for x in products)
        self.grid_size = len(products)
        if self.grid_size != NODES * NODES:
            raise ArithmeticError('fixed grid size differs')

    def initial(self):
        state = State(self.identity, 0, self._initial_half + self._initial_half)
        self.validate(state)
        return state

    def validate(self, state):
        if type(state) is not State or state.model_id != self.identity:
            raise ValueError('reference model identity differs')
        exact_int(state.cursor, 0, self.horizon, 'cursor')
        if type(state.masses) is not tuple or len(state.masses) != 2 * self.grid_size:
            raise ValueError('complete fixed joint node state required')
        if any(type(x) is not float or not math.isfinite(x) or x <= 0 for x in state.masses):
            raise ValueError('positive finite F64 masses required')
        if abs(math.fsum(state.masses) - 1.0) > 1e-12:
            raise ValueError('normalised state required')

    def _predicted_pairs(self, state):
        for i, (p, p_not) in enumerate(zip(self._p, self._p_not)):
            for j, (h, h_not) in enumerate(zip(self._h, self._h_not)):
                k = i * NODES + j
                minus, plus = state.masses[k], state.masses[self.grid_size + k]
                if state.cursor:
                    next_minus = minus * h_not + plus * h
                    next_plus = plus * h_not + minus * h
                else:
                    next_minus, next_plus = minus, plus
                yield p, p_not, next_minus, next_plus

    def forecast_plus(self, state):
        self.validate(state)
        result = math.fsum(plus * p + minus * p_not
                           for p, p_not, minus, plus in self._predicted_pairs(state))
        if not 0 < result < 1:
            raise ArithmeticError('finite interior forecast required')
        return result

    def step(self, observation, state=None):
        state = self.initial() if state is None else state
        self.validate(state)
        exact_int(observation, -1, 1, 'observation')
        if observation == 0:
            raise ValueError('observation must be minus or plus')
        if state.cursor >= self.horizon:
            raise ValueError('declared observation horizon exhausted')
        negative, positive, forecasts = [], [], []
        for p, p_not, minus, plus in self._predicted_pairs(state):
            forecasts.append(plus * p + minus * p_not)
            negative.append(minus * (p_not if observation == 1 else p))
            positive.append(plus * (p if observation == 1 else p_not))
        output = negative + positive
        evidence, forecast = math.fsum(output), math.fsum(forecasts)
        if not 0 < evidence <= 1 or not 0 < forecast < 1:
            raise ArithmeticError('finite positive likelihood required')
        expected = forecast if observation == 1 else 1.0 - forecast
        if abs(evidence - expected) > 2e-12:
            raise ArithmeticError('forecast/evidence identity differs')
        result = State(self.identity, state.cursor + 1, tuple(x / evidence for x in output))
        self.validate(result)
        return Step(result, forecast, evidence, self.grid_size * (4 if state.cursor else 2))

    def summary(self, state):
        self.validate(state)
        ps, hs, pzs, hzs, phs = [], [], [], [], []
        for sign in (0, 1):
            z = 2 * sign - 1
            for i, p in enumerate(self._p):
                for j, h in enumerate(self._h):
                    mass = state.masses[sign * self.grid_size + i * NODES + j]
                    ps.append(mass * p); hs.append(mass * h)
                    pzs.append(mass * p * z); hzs.append(mass * h * z)
                    phs.append(mass * p * h)
        plus = math.fsum(state.masses[self.grid_size:])
        mean_p, mean_h = math.fsum(ps), math.fsum(hs)
        mean_z = 2.0 * plus - 1.0
        return dict(cursor=state.cursor, posterior_plus=plus,
                    posterior_p_mean=mean_p, posterior_h_mean=mean_h,
                    covariance_p_sign=math.fsum(pzs) - mean_p * mean_z,
                    covariance_h_sign=math.fsum(hzs) - mean_h * mean_z,
                    covariance_p_h=math.fsum(phs) - mean_p * mean_h,
                    state_entries=len(state.masses), owner_origin_authenticated=False,
                    physical_deadline_authenticated=False)
