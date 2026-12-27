"""Compile a declared two-state renewal POMDP into finite policy-tree weights.

Reward R[a,s] is paid at the current decision state, then action a advances
Qr for duration[a], then the new state emits an observation. Future utility
is discounted by exp(-discount_rate * duration[a]). Horizon counts decisions,
not wall time. No fitting is performed. This small advisory operator is
separate from the dense stem model.
"""
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
from types import MappingProxyType

import numpy as np

if __package__:
    from . import phase_primitives as phase
else:
    import phase_primitives as phase

SCHEMA = "hepta.hcsn.finite-control.v1"
STATES = ("not_ready", "ready")
ACTIONS = ("hold", "emit")
OBSERVATIONS = ("quiet", "active")
PROTECTED = ("rates", "duration", "generator", "transition", "emission", "gross_utility")
UNITS = {"rates": "inverse_internal_time", "duration": "internal_time",
         "generator": "inverse_internal_time", "transition": "probability",
         "emission": "probability", "gross_utility": "utility",
         "cost": "utility_per_decision", "reward": "utility_per_decision",
         "discount_rate": "inverse_internal_time", "discount": "dimensionless"}


def _real(value, shape, name):
    raw = np.asarray(value)
    if raw.dtype.kind not in "fiu" or raw.shape != shape:
        raise ValueError(f"{name} must be real numeric with shape {shape}")
    result = np.array(raw, dtype=np.float64, copy=True)
    if not np.isfinite(result).all():
        raise ValueError(f"{name} must be finite")
    return result


def _frozen(value, dtype=None):
    result = np.array(value, dtype=dtype, copy=True)
    result.setflags(write=False)
    return result


def _horizon(value, maximum=4):
    if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= maximum:
        raise ValueError(f"horizon must be an integer in [0,{maximum}]")
    return value


@dataclass(frozen=True)
class Belief:
    not_ready: float
    ready: float

    def array(self):
        result = _real([self.not_ready, self.ready], (2,), "belief")
        if np.any(result < 0) or abs(float(result.sum()) - 1) > 1e-14:
            raise ValueError("belief must be a normalized probability row")
        return result


@dataclass(frozen=True)
class Generation:
    generation_id: str
    parent_id: str | None
    parent_digest: str | None
    horizon: int
    tensors: object
    levels: tuple


def _compile(tensors, horizon, generation_id, parent=None):
    _horizon(horizon)
    if not all(np.isfinite(array).all() for array in tensors.values()):
        raise ValueError("derived model tensors must be finite")
    if not isinstance(generation_id, str) or not generation_id or len(generation_id) > 80:
        raise ValueError("generation_id must be a nonempty short string")
    if parent is not None and generation_id == parent.generation_id:
        raise ValueError("an edit must have a new generation_id")
    levels = [(np.zeros((1, 2)), np.array([-1]), np.array([[-1, -1]]))]
    for _ in range(horizon):
        previous = levels[-1][0]
        n = len(previous)
        pairs = np.column_stack((np.repeat(np.arange(n), n), np.tile(np.arange(n), n)))
        vectors = []
        for action in range(2):
            transition = tensors["transition"][action]
            branch0 = previous @ (transition * tensors["emission"][:, 0]).T
            branch1 = previous @ (transition * tensors["emission"][:, 1]).T
            with np.errstate(over="ignore", invalid="ignore"):
                candidate = (tensors["reward"][action] + tensors["discount"][action]
                             * (branch0[:, None, :] + branch1[None, :, :])).reshape(-1, 2)
            if not np.isfinite(candidate).all():
                raise ValueError("finite-horizon utility exceeds finite float64 representation")
            vectors.append(candidate)
        levels.append((np.concatenate(vectors), np.repeat(np.arange(2), n*n),
                       np.tile(pairs, (2, 1))))
    frozen_levels = tuple((_frozen(v, np.float64), _frozen(a, np.int32),
                           _frozen(c, np.int32)) for v, a, c in levels)
    return Generation(generation_id, None if parent is None else parent.generation_id,
                      None if parent is None else generation_digest(parent), horizon,
                      MappingProxyType({k: _frozen(v) for k, v in tensors.items()}), frozen_levels)


def compile_literal_model(rates, duration, emission, gross_utility, cost,
                          discount_rate, horizon=3, generation_id="base"):
    """Compile explicitly supplied model knowledge; the fixed action pair is legal at every node."""
    t = {"rates": _real(rates, (2, 2), "rates"),
         "duration": _real(duration, (2,), "duration"),
         "emission": _real(emission, (2, 2), "emission"),
         "gross_utility": _real(gross_utility, (2, 2), "gross_utility"),
         "cost": _real(cost, (2,), "cost"),
         "discount_rate": _real(discount_rate, (), "discount_rate")}
    if any(np.any(t[key] < 0) for key in ("rates", "duration", "emission", "cost", "discount_rate")):
        raise ValueError("rates, duration, probabilities, costs and discount rate must be nonnegative")
    if np.max(np.abs(t["emission"].sum(axis=1) - 1)) > 1e-14:
        raise ValueError("each emission row must sum to one")
    t["generator"] = np.array([[[-a, a], [hit, -hit]] for a, hit in t["rates"]])
    t["transition"] = np.array([phase.renewal(a, hit, np.array([0., 1.]), dt)
                                 ["endpoint_probabilities"]
                                 for (a, hit), dt in zip(t["rates"], t["duration"])])
    t["reward"] = t["gross_utility"] - t["cost"][:, None]
    t["discount"] = np.exp(-t["discount_rate"] * t["duration"])
    return _compile(t, horizon, generation_id)


def make_seed(horizon=3, generation_id="base"):
    """Seventeen literal scalar slots; a chosen synthetic finite decision model."""
    return compile_literal_model([[.5, .1], [.5, 1.]], [.4, .8],
                                 [[.85, .15], [.2, .8]], [[.02, .35], [0., 1.25]],
                                 [.02, .35], .1, horizon, generation_id)


def _index(value, labels, kind):
    if value not in labels:
        raise ValueError(f"unknown {kind}; admitted values are {labels}")
    return labels.index(value)


def predict(generation, belief, action):
    """Predict endpoint state probability, not first-hit probability or hit count."""
    a = _index(action, ACTIONS, "action")
    predicted = belief.array() @ generation.tensors["transition"][a]
    return Belief(*map(float, predicted))


def update_belief(generation, belief, action, observation):
    o = _index(observation, OBSERVATIONS, "observation")
    predicted = predict(generation, belief, action).array()
    joint = predicted * generation.tensors["emission"][:, o]
    likelihood = float(joint.sum())
    if likelihood <= 0:
        raise ValueError("observation has zero likelihood; no posterior is defined")
    posterior = Belief(*map(float, joint / likelihood))
    return posterior, likelihood


def _selection(generation, belief, horizon=None):
    h = generation.horizon if horizon is None else _horizon(horizon, generation.horizon)
    scores = generation.levels[h][0] @ belief.array()
    index = int(np.argmax(scores))
    return h, index, float(scores[index])


def value(generation, belief, horizon=None):
    return _selection(generation, belief, horizon)[2]


def decide(generation, belief, horizon=None):
    h, index, utility = _selection(generation, belief, horizon)
    action = None if h == 0 else ACTIONS[int(generation.levels[h][1][index])]
    return dict(action=action, expected_utility=utility, utility_unit="utility",
                horizon_decisions=h, policy_index=index, generation=generation.generation_id,
                effect_authority="none", advisory=True)


def plan(generation, belief, horizon=None):
    """Return the selected conditional action tree, never execute its actions."""
    h, index, _ = _selection(generation, belief, horizon)

    def decode(depth, row):
        if depth == 0:
            return {"terminal_utility": 0.0}
        _, actions, children = generation.levels[depth]
        return {"action": ACTIONS[int(actions[row])],
                "after_observation": {OBSERVATIONS[o]: decode(depth-1, int(children[row, o]))
                                      for o in range(2)}}

    return {"decision": decide(generation, belief, h), "tree": decode(h, index)}


def edit_generation(parent, generation_id, cost_delta=(0., 0.), discount_rate=None):
    """Exact objective edit; transition/emission arrays retain identical bytes."""
    t = dict(parent.tensors)
    t["cost"] = t["cost"] + _real(cost_delta, (2,), "cost_delta")
    t["discount_rate"] = t["discount_rate"] if discount_rate is None else _real(discount_rate, (), "discount_rate")
    if np.any(t["cost"] < 0) or float(t["discount_rate"]) < 0:
        raise ValueError("edited cost and discount rate must be nonnegative")
    t["reward"] = t["gross_utility"] - t["cost"][:, None]
    t["discount"] = np.exp(-t["discount_rate"] * t["duration"])
    return _compile(t, parent.horizon, generation_id, parent)


def numeric_tables(generation):
    arrays = dict(generation.tensors)
    for h, (vectors, actions, children) in enumerate(generation.levels):
        arrays.update({f"alpha_{h}": vectors, f"action_{h}": actions, f"children_{h}": children})
    return arrays


def tensor_digest(array):
    header = json.dumps([array.dtype.str, list(array.shape)], separators=(",", ":")).encode()
    return hashlib.sha256(header + array.tobytes(order="C")).hexdigest()


def generation_digest(generation):
    records = {key: tensor_digest(array) for key, array in sorted(numeric_tables(generation).items())}
    return hashlib.sha256(json.dumps(records, sort_keys=True).encode()).hexdigest()


def save_generation(generation, directory):
    """Write a new standalone numeric generation; preserve all existing generations."""
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    arrays = numeric_tables(generation)
    np.savez(directory / "parameters.npz", **arrays)
    manifest = dict(schema=SCHEMA, generation_id=generation.generation_id,
                    parent_id=generation.parent_id, parent_digest=generation.parent_digest,
                    horizon=generation.horizon, numeric_digest=generation_digest(generation),
                    states=STATES, legal_actions=ACTIONS, observations=OBSERVATIONS, units=UNITS,
                    horizon_unit="decision_count", policy_counts=[len(level[0]) for level in generation.levels],
                    tie_policy="first exact floating-point maximum; action then child0 then child1",
                    protected_tensors=PROTECTED, literal_scalar_slots=17,
                    construction="exhaustive finite-model policy-tree compilation on CPU",
                    source_semantics=phase.SOURCE,
                    phase_source_sha256=hashlib.sha256(Path(phase.__file__).read_bytes()).hexdigest(),
                    compiler_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                    tensors={key: dict(shape=list(a.shape), dtype=a.dtype.str, sha256=tensor_digest(a))
                             for key, a in sorted(arrays.items())},
                    float_scalar_count=sum(a.size for a in arrays.values() if a.dtype.kind == "f"),
                    integer_scalar_count=sum(a.size for a in arrays.values() if a.dtype.kind in "iu"),
                    learned_parameter_count=0, training_examples=0, optimizer_steps=0,
                    gpu_weight_updates=0, effect_authority="none", production_adoption=False,
                    integrated_into_dense_stem=False, foundation_capability_claim=False)
    (directory / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest


def load_generation(directory):
    directory = Path(directory)
    manifest = json.loads((directory / "manifest.json").read_text())
    if manifest["schema"] != SCHEMA:
        raise ValueError("unsupported generation schema")
    contract = dict(states=list(STATES), legal_actions=list(ACTIONS), observations=list(OBSERVATIONS),
                    units=UNITS, horizon_unit="decision_count", protected_tensors=list(PROTECTED),
                    tie_policy="first exact floating-point maximum; action then child0 then child1",
                    source_semantics=phase.SOURCE, effect_authority="none", production_adoption=False,
                    integrated_into_dense_stem=False, foundation_capability_claim=False,
                    phase_source_sha256=hashlib.sha256(Path(phase.__file__).read_bytes()).hexdigest(),
                    compiler_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    if any(manifest.get(key) != expected for key, expected in contract.items()):
        raise ValueError("generation contract or source differs from this compiler")
    h = _horizon(manifest["horizon"])
    with np.load(directory / "parameters.npz", allow_pickle=False) as archive:
        arrays = {key: _frozen(archive[key]) for key in archive.files}
    if set(arrays) != set(manifest["tensors"]):
        raise ValueError("numeric table names differ from manifest")
    for key, array in arrays.items():
        declared = manifest["tensors"][key]
        if (list(array.shape) != declared["shape"] or array.dtype.str != declared["dtype"]
                or tensor_digest(array) != declared["sha256"]):
            raise ValueError(f"numeric table integrity mismatch: {key}")
    rebuilt = compile_literal_model(arrays["rates"], arrays["duration"], arrays["emission"],
                                     arrays["gross_utility"], arrays["cost"], arrays["discount_rate"],
                                     h, manifest["generation_id"])
    expected_arrays = numeric_tables(rebuilt)
    if (set(arrays) != set(expected_arrays)
            or any(tensor_digest(arrays[key]) != tensor_digest(expected)
                   for key, expected in expected_arrays.items())
            or manifest["policy_counts"] != [len(level[0]) for level in rebuilt.levels]):
        raise ValueError("derived tables, dimensions or policy indices disagree with literal model")
    levels = tuple((arrays[f"alpha_{i}"], arrays[f"action_{i}"], arrays[f"children_{i}"])
                   for i in range(h+1))
    tensors = MappingProxyType({key: arrays[key] for key in UNITS})
    generation = Generation(manifest["generation_id"], manifest["parent_id"],
                            manifest["parent_digest"], h, tensors, levels)
    if generation_digest(generation) != manifest["numeric_digest"]:
        raise ValueError("generation integrity mismatch")
    return generation
