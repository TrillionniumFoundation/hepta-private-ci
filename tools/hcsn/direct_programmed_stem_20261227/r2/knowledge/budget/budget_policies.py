"""Direct finite policy weights with exact worst-branch budget feasibility.

The state/observation law and action costs are supplied, not inferred. Stop is
terminal with zero further cost and utility. Horizon counts decisions.
"""

from dataclasses import dataclass
from fractions import Fraction
import hashlib
import json
import math
from numbers import Real
from pathlib import Path
from types import MappingProxyType

import numpy as np

SCHEMA = "hepta.hcsn.budget-policy-weights.v1"
ACTIONS = ("hold", "emit", "stop")
OBSERVATIONS = ("quiet", "active")
SHAPES = dict(rates=(2,2), duration=(2,), generator=(2,2,2), transition=(2,2,2),
              emission=(2,2), gross_utility=(2,2), cost=(2,), reward=(2,2),
              discount_rate=(), discount=(2,))
PROTECTED = ("rates", "duration", "generator", "transition", "emission", "gross_utility")


def exact(value):
    """Return a bounded rational; a float denotes its exact stored binary value."""
    if isinstance(value, (bool, np.bool_)):
        raise ValueError("boolean is not a budget")
    if isinstance(value, Fraction):
        result = value
    elif type(value) is int:
        result = Fraction(value)
    elif isinstance(value, Real):
        x = float(value)
        if not math.isfinite(x):
            raise ValueError("budget must be finite")
        result = Fraction.from_float(x)
    elif type(value) is dict and set(value) == {"numerator", "denominator"}:
        values = []
        for name in ("numerator", "denominator"):
            s = value[name]
            if type(s) is not str or not 1 <= len(s) <= 620:
                raise ValueError("exact fractions use bounded decimal strings")
            n = int(s)
            if str(n) != s:
                raise ValueError("noncanonical rational integer")
            values.append(n)
        if values[1] <= 0:
            raise ValueError("denominator must be positive")
        result = Fraction(*values)
    else:
        raise ValueError("unsupported exact budget representation")
    if max(result.numerator.bit_length(), result.denominator.bit_length()) > 2048:
        raise ValueError("rational budget exceeds its bit bound")
    return result


def rational_payload(value):
    value = exact(value)
    return dict(numerator=str(value.numerator), denominator=str(value.denominator))


def _frozen(value, dtype=None):
    a = np.array(value, dtype=dtype, copy=True)
    return np.frombuffer(a.tobytes(), dtype=a.dtype).reshape(a.shape)


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def _digest(array):
    return hashlib.sha256(_canonical([array.dtype.str, list(array.shape)]) + array.tobytes()).hexdigest()


@dataclass(frozen=True)
class Level:
    alpha: np.ndarray
    actions: np.ndarray
    children: np.ndarray
    costs: tuple


@dataclass(frozen=True)
class BudgetPolicies:
    generation_id: str
    horizon: int
    tensors: object
    levels: tuple
    model_identity: str
    protected_identity: str

    def evaluate(self, belief, remaining_budget):
        if hasattr(belief, "not_ready") and hasattr(belief, "ready"):
            belief = (belief.not_ready, belief.ready)
        if not isinstance(belief, (list, tuple, np.ndarray)) or len(belief) != 2:
            raise ValueError("belief requires two probabilities")
        if any(isinstance(x, (bool, np.bool_)) or not isinstance(x, Real) for x in belief):
            raise ValueError("belief requires real probabilities")
        p = np.array(belief, dtype=np.float64)
        if not np.isfinite(p).all() or np.any(p < 0) or np.any(p > 1) or abs(float(p.sum())-1) > 1e-14:
            raise ValueError("invalid normalized belief")
        budget = exact(remaining_budget)
        level = self.levels[self.horizon]
        if budget < 0:
            return dict(action="stop", value=0.0, root_scores={a:None for a in ACTIONS},
                        policy_index=0, max_cost=0.0, max_cost_exact=rational_payload(0),
                        remaining_budget_exact=rational_payload(budget), feasible_policy=False,
                        feasible_policy_count=0, already_overspent=True, horizon_decisions=self.horizon,
                        model_identity=self.model_identity, advisory=True,
                        interpretation="terminal recovery; no policy satisfies an already-negative remaining budget")
        allowed = np.array([cost <= budget for cost in level.costs])
        scores = level.alpha @ p
        available = np.flatnonzero(allowed)
        selected = int(available[int(np.argmax(scores[available]))])
        roots = {}
        for a, name in enumerate(ACTIONS):
            candidates = allowed & (level.actions == a)
            roots[name] = float(np.max(scores[candidates])) if candidates.any() else None
        return dict(action=ACTIONS[int(level.actions[selected])], value=float(scores[selected]),
                    root_scores=roots, policy_index=selected, max_cost=float(level.costs[selected]),
                    max_cost_exact=rational_payload(level.costs[selected]),
                    remaining_budget_exact=rational_payload(budget), feasible_policy=True,
                    feasible_policy_count=int(allowed.sum()), already_overspent=False, horizon_decisions=self.horizon,
                    model_identity=self.model_identity, advisory=True)

    def plan(self, policy_index):
        if type(policy_index) is not int or not 0 <= policy_index < len(self.levels[-1].costs):
            raise ValueError("invalid policy index")
        def decode(h, i):
            level = self.levels[h]
            a = int(level.actions[i])
            if a == 2:
                return dict(action="stop", additional_cost_exact=rational_payload(0))
            return dict(action=ACTIONS[a], max_cost_exact=rational_payload(level.costs[i]),
                        after_observation={name:decode(h-1,int(level.children[i,o]))
                                           for o,name in enumerate(OBSERVATIONS)})
        return decode(self.horizon, policy_index)

    def snapshot(self):
        result = dict(schema=SCHEMA, model_identity=self.model_identity,
                      protected_identity=self.protected_identity, generation_id=self.generation_id,
                      horizon=self.horizon, tensors={k:_digest(v) for k,v in self.tensors.items()},
                      levels=[dict(alpha=x.alpha.tolist(), actions=x.actions.tolist(),
                                   children=x.children.tolist(), costs=[rational_payload(c) for c in x.costs])
                              for x in self.levels])
        if len(_canonical(result)) > 786432:
            raise ValueError("budget policy snapshot exceeds its bound")
        return result

    def save(self, directory):
        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=False)
        arrays = dict(self.tensors)
        costs = {}
        for h, level in enumerate(self.levels):
            arrays.update({f"alpha_{h}":level.alpha, f"action_{h}":level.actions,
                           f"children_{h}":level.children})
            costs[str(h)] = [rational_payload(c) for c in level.costs]
        np.savez(directory/"weights.npz", **arrays)
        (directory/"costs.json").write_bytes(_canonical(costs)+b"\n")
        manifest = dict(schema=SCHEMA, model_identity=self.model_identity,
                        protected_identity=self.protected_identity, generation_id=self.generation_id,
                        horizon_decisions=self.horizon, policy_counts=[len(x.costs) for x in self.levels],
                        cost_semantics="exact dyadic costs, undiscounted maximum over every structural observation branch",
                        reward_semantics="current-state net utility, then transition/observation and discounted continuation",
                        stop_semantics="terminal, zero additional cost and utility",
                        tie_order="first floating maximum; stop, hold, emit, then child indices",
                        float_scalars=sum(a.size for a in arrays.values() if a.dtype.kind=="f"),
                        integer_scalars=sum(a.size for a in arrays.values() if a.dtype.kind in "iu"),
                        training_examples=0, optimizer_steps=0, gpu_weight_updates=0,
                        artifacts={p.name:hashlib.sha256(p.read_bytes()).hexdigest()
                                   for p in (directory/"weights.npz",directory/"costs.json")})
        (directory/"manifest.json").write_bytes(_canonical(manifest)+b"\n")
        return manifest


def compile_budget_policies(generation):
    """Compile all finite conditional policies with stop, without sample fitting."""
    h = generation.horizon
    if type(h) is not int or not 0 <= h <= 3:
        raise ValueError("budget policy horizon must be an integer in [0,3]")
    if not isinstance(generation.generation_id, str) or not 0 < len(generation.generation_id) <= 80:
        raise ValueError("invalid generation identifier")
    t = {}
    for name, shape in SHAPES.items():
        a = np.asarray(generation.tensors[name])
        if a.dtype.kind not in "fiu" or a.shape != shape or not np.isfinite(a).all() or np.any(np.abs(a)>1e6):
            raise ValueError("invalid bounded model tensor: "+name)
        t[name] = _frozen(a, np.float64)
    for name in ("cost", "duration", "rates", "discount_rate"):
        if np.any(t[name]<0):
            raise ValueError("negative declared model coefficient")
    for name in ("transition", "emission"):
        if np.any(t[name]<0) or np.any(t[name]>1) or np.max(np.abs(t[name].sum(axis=-1)-1))>1e-12:
            raise ValueError("invalid conditional probability matrix")
    if np.any(t["discount"]<0) or np.any(t["discount"]>1) or not np.array_equal(t["reward"],t["gross_utility"]-t["cost"][:,None]):
        raise ValueError("inconsistent rewards or discounts")
    action_costs = tuple(exact(float(x)) for x in t["cost"])
    levels = [Level(_frozen([[0.,0.]],np.float64),_frozen([2],np.int32),
                    _frozen([[-1,-1]],np.int32),(Fraction(0),))]
    for depth in range(1,h+1):
        previous = levels[-1]
        n = len(previous.costs)
        pairs = np.column_stack((np.repeat(np.arange(n),n),np.tile(np.arange(n),n)))
        vectors, costs = [np.zeros((1,2))], [Fraction(0)]
        for a in range(2):
            branches = [previous.alpha @ (t["transition"][a]*t["emission"][:,o]).T for o in range(2)]
            alpha = (t["reward"][a] + t["discount"][a]*(branches[0][:,None,:]+branches[1][None,:,:])).reshape(-1,2)
            if not np.isfinite(alpha).all():
                raise ValueError("nonfinite compiled utility")
            vectors.append(alpha)
            costs.extend(action_costs[a]+max(previous.costs[i],previous.costs[j]) for i,j in pairs)
        levels.append(Level(_frozen(np.concatenate(vectors)),
                            _frozen(np.r_[2,np.repeat(np.arange(2),n*n)],np.int32),
                            _frozen(np.vstack(([-1,-1],np.tile(pairs,(2,1)))),np.int32),tuple(costs)))
    protected = hashlib.sha256(_canonical({k:_digest(t[k]) for k in PROTECTED})).hexdigest()
    declaration = dict(schema=SCHEMA, horizon=h, source=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                       tensors={k:_digest(a) for k,a in sorted(t.items())},
                       weights=[dict(alpha=_digest(x.alpha),actions=_digest(x.actions),children=_digest(x.children),
                                     costs=[rational_payload(c) for c in x.costs]) for x in levels])
    return BudgetPolicies(generation.generation_id,h,MappingProxyType(t),tuple(levels),
                          hashlib.sha256(_canonical(declaration)).hexdigest(),protected)


def restore_budget_policies(snapshot, generation):
    """Validate declared-law equivalence, then consume the persisted alpha/cost tables."""
    if type(snapshot) is not dict or len(_canonical(snapshot)) > 786432:
        raise ValueError("invalid bounded budget snapshot")
    reference = compile_budget_policies(generation)
    if _canonical(snapshot) != _canonical(reference.snapshot()):
        raise ValueError("budget snapshot differs from the declared compiled model")
    levels = tuple(Level(_frozen(v["alpha"],np.float64),_frozen(v["actions"],np.int32),
                         _frozen(v["children"],np.int32),tuple(exact(c) for c in v["costs"]))
                   for v in snapshot["levels"])
    return BudgetPolicies(reference.generation_id,reference.horizon,reference.tensors,levels,
                          reference.model_identity,reference.protected_identity)
