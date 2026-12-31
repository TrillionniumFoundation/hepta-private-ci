"""Exact rational Bellman boundary recursion, with explicit F32 rounding bounds."""
from fractions import Fraction as F
import hashlib
import io
import json
import math
from pathlib import Path

import numpy as np

from ..numeric_belief_20261231.model import Belief, RUNTIME_ID as BELIEF_RUNTIME

SCHEMA = "hepta.ndu-alpha-weights.v1"
RUNTIME = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
CAP = 4096


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def exact(value):
    return F(*float(value).as_integer_ratio())


def outward(value, upper):
    """Convert an exact rational endpoint toward the requested outer side."""
    result = float(value)
    if not math.isfinite(result):
        raise ValueError("finite representable decision endpoint required")
    if (upper and exact(result) < value) or (not upper and exact(result) > value):
        result = math.nextafter(result, math.inf if upper else -math.inf)
    if (not math.isfinite(result) or (upper and exact(result) < value)
            or (not upper and exact(result) > value)):
        raise ValueError("outward endpoint conversion could not be verified")
    return result


def parameters(utility, action_cost, observation_cost, discount):
    arrays = [utility, action_cost, observation_cost, discount]
    if any(type(a) is not np.ndarray or a.dtype != np.dtype("<f4")
           or not np.isfinite(a).all() for a in arrays):
        raise ValueError("explicit finite little-endian F32 objective arrays required")
    if (utility.ndim != 2 or utility.shape[1] != 2 or not 2 <= len(utility) <= 8
            or action_cost.shape != (len(utility),) or observation_cost.shape != (1,)
            or discount.shape != (1,) or np.any(abs(utility) > 1)
            or np.any(action_cost < 0) or np.any(action_cost > 1)
            or not 0 <= observation_cost[0] <= 1 or not 0 <= discount[0] <= 1):
        raise ValueError("bounded utility, nonnegative costs and discount required")
    return [[exact(v) for v in row] for row in utility], [exact(v) for v in action_cost], exact(observation_cost[0]), exact(discount[0])


def pullback(model, vector, observed, transition):
    """Return (O_y T)^T alpha, or O_y^T alpha at the first observation."""
    result = []
    for k in range(len(model.prior)):
        weighted = [exact(model.emission[k, observed, s])*vector[2*k+s] for s in (0, 1)]
        for old in (0, 1):
            result.append(sum(exact(model.transition[k, new, old])*weighted[new] for new in (0, 1))
                          if transition else weighted[old])
    return tuple(result)


def rounded(vectors):
    weights = np.asarray([[float(v) for v in row] for row in vectors], dtype="<f4")
    errors = []
    for row, stored in zip(vectors, weights):
        bound = max(abs(v-exact(w)) for v, w in zip(row, stored))
        errors.append(outward(bound, True))
    return weights, np.array(errors, dtype="<f8")


def compile_head(model, utility, action_cost, observation_cost, discount, horizon=2):
    """Enumerate every contingent stopping policy; never fit task examples."""
    if type(model) is not Belief or type(horizon) is not int or not 0 <= horizon <= 3:
        raise ValueError("numeric Belief and horizon 0..3 required")
    for name in ("transition", "emission"):
        for conditional in getattr(model, name):
            if any(sum(exact(value) for value in conditional[:, column]) != 1 for column in (0, 1)):
                raise ValueError("exact stored conditional probability columns required")
    u, ca, c, gamma = parameters(utility, action_cost, observation_cost, discount)
    k, actions = len(model.prior), len(u)
    terminals = [tuple(u[a][s]-ca[a] for _ in range(k) for s in (0, 1)) for a in range(actions)]
    normal = terminals
    arrays = {}
    descriptors = []
    for depth in range(horizon+1):
        previous = normal
        if depth == 0:
            policies = [(a, -1, -1) for a in range(actions)]
            tables = {"ordinary": terminals, "genesis": terminals}
        else:
            count = actions+len(previous)**2
            if count > CAP:
                raise ValueError("exact alpha-vector budget exceeded; no silent pruning")
            policies = [(a, -1, -1) for a in range(actions)] + [
                (actions, minus, plus) for minus in range(len(previous)) for plus in range(len(previous))]
            tables = {}
            for name, transition in (("ordinary", True), ("genesis", False)):
                minus = [pullback(model, v, 0, transition) for v in previous]
                plus = [pullback(model, v, 1, transition) for v in previous]
                tables[name] = terminals + [tuple(-c+gamma*(x+y) for x, y in zip(a, b))
                                            for a in minus for b in plus]
            normal = tables["ordinary"]
        for name, vectors in tables.items():
            key = name+"_"+str(depth)
            arrays[key], arrays[key+"_rounding"] = rounded(vectors)
            arrays[key+"_policy"] = np.array(policies, dtype="<i4")
            descriptors.append(dict(name=key, rows=len(vectors), state_dimension=2*k))
    arrays.update(utility=utility.copy(), action_cost=action_cost.copy(),
                  observation_cost=observation_cost.copy(), discount=discount.copy())
    metadata = dict(schema=SCHEMA, model_id=model.identity, belief_runtime=BELIEF_RUNTIME,
                    compiler_runtime=RUNTIME, horizon=horizon, actions=actions,
                    objective="terminal utility minus action/observation costs",
                    observation_action=actions, tables=descriptors,
                    first_observation="emission only; later observations apply transition then emission",
                    policy_children="ordinary table at depth-1; minus child, plus child",
                    parameter_origin="exact rational boundary pullback; no task inputs or optimization",
                    gradient_steps=0, optimizer_steps=0, task_examples=0)
    h = hashlib.sha256(canonical(metadata))
    for name in sorted(arrays):
        a = arrays[name]
        h.update(canonical([name, list(a.shape), a.dtype.str])+a.tobytes())
    metadata["identity"] = h.hexdigest()
    stream = io.BytesIO()
    np.savez(stream, metadata=np.frombuffer(canonical(metadata), dtype="u1"), **arrays)
    return stream.getvalue(), metadata
