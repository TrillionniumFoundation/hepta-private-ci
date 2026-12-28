"""CPU-authored event weights with persistent Bayes state and finite control.

This is a compact known-law HCSN skill. It does not establish semantic abilities
of the dense stem, and caller scope is not server authentication.
"""
from dataclasses import dataclass
import hashlib
import json
import math
import numbers
from pathlib import Path
from types import MappingProxyType

import numpy as np

from ... import finite_control as fc
from ... import phase_primitives as phase

SCHEMA = "hepta.hcsn.stateful-skill.v1"
STATE_SCHEMA = "hepta.hcsn.stateful-skill-state.v1"
MAX_EVENTS = 1_000_000
MAX_SNAPSHOT_BYTES = 4096
COLUMNS = ("endpoint_ready", "first_hit_cdf", "expected_renewal_count",
           "quiet_probability", "active_probability")
SPEC_SHAPES = {"rates": (2, 2), "duration": (2,), "emission": (2, 2),
               "gross_utility": (2, 2), "cost": (2,), "discount_rate": ()}


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode()


def _real(value, name):
    if isinstance(value, (bool, np.bool_)) or not isinstance(value, numbers.Real):
        raise ValueError(name + " must be a real scalar, not bool")
    result = float(value)
    if not math.isfinite(result):
        raise ValueError(name + " must be finite")
    return result


def _frozen(value):
    source = np.asarray(value)
    # An immutable bytes owner prevents setflags(write=True) from succeeding.
    return np.frombuffer(source.tobytes(), dtype=source.dtype).reshape(source.shape)


def default_spec():
    return dict(rates=[[.5, .1], [.5, 1.]], duration=[.4, .8],
                emission=[[.85, .15], [.2, .8]], gross_utility=[[.02, .35], [0., 1.25]],
                cost=[.02, .35], discount_rate=.1)


@dataclass(frozen=True)
class Skill:
    generation: fc.Generation
    event_weights: np.ndarray
    prediction_weights: np.ndarray
    model_digest: str
    protected_digest: str


def _assemble(generation):
    g = fc.Generation(generation.generation_id, generation.parent_id,
                      generation.parent_digest, generation.horizon,
                      MappingProxyType({k: _frozen(v) for k, v in generation.tensors.items()}),
                      tuple(tuple(_frozen(v) for v in level) for level in generation.levels))
    t = g.tensors
    events = np.stack([np.stack([p * t["emission"][:, o] for o in range(2)])
                       for p in t["transition"]])
    heads = []
    for a, ((alpha, hit), dt) in enumerate(zip(t["rates"], t["duration"])):
        count = phase.renewal(alpha, hit, np.array([0., 1.]), dt)["expected_renewal_count"]
        cdf = phase.first_hit(alpha, hit, np.array([0., 1.]), dt)["first_hit_cdf"]
        obs = t["transition"][a] @ t["emission"]
        heads.append(np.column_stack((t["transition"][a, :, 1], cdf, count, obs)))
    events, heads = _frozen(events), _frozen(heads)
    protected = {k: fc.tensor_digest(t[k]) for k in fc.PROTECTED}
    protected.update(event_weights=fc.tensor_digest(events), prediction_weights=fc.tensor_digest(heads))
    protected_digest = hashlib.sha256(_canonical(protected)).hexdigest()
    identity = dict(schema=SCHEMA, generation_id=g.generation_id, parent_id=g.parent_id,
                    parent_digest=g.parent_digest, numeric_digest=fc.generation_digest(g),
                    protected_digest=protected_digest, horizon=g.horizon,
                    sources={Path(p).name: hashlib.sha256(Path(p).read_bytes()).hexdigest()
                             for p in (__file__, fc.__file__, phase.__file__)})
    return Skill(g, events, heads, hashlib.sha256(_canonical(identity)).hexdigest(), protected_digest)


def compile_skill(spec, horizon=3, generation_id="base"):
    """Compile only supplied model coefficients; accepts no samples or targets."""
    if not isinstance(spec, dict) or set(spec) != set(SPEC_SHAPES):
        raise ValueError("spec must contain exactly the declared model fields")
    for key, shape in SPEC_SHAPES.items():
        raw = np.asarray(spec[key], dtype=object)
        if raw.shape != shape:
            raise ValueError(key + " has an invalid shape")
        for value in raw.flat:
            _real(value, key)
    return _assemble(fc.compile_literal_model(**spec, horizon=horizon, generation_id=generation_id))


def edit_cost(skill, cost_delta, generation_id):
    raw = np.asarray(cost_delta, dtype=object)
    if raw.shape != (2,):
        raise ValueError("cost_delta must contain two scalars")
    for value in raw:
        _real(value, "cost_delta")
    result = _assemble(fc.edit_generation(skill.generation, generation_id, cost_delta))
    if result.protected_digest != skill.protected_digest:
        raise ValueError("cost edit changed protected dynamics or observation weights")
    return result


def save_skill(skill, directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    base = fc.save_generation(skill.generation, directory / "finite_control")
    np.savez(directory / "state_weights.npz", event_weights=skill.event_weights,
             prediction_weights=skill.prediction_weights)
    manifest = dict(schema=SCHEMA, model_digest=skill.model_digest,
                    protected_digest=skill.protected_digest, generation_id=skill.generation.generation_id,
                    columns=list(COLUMNS), state_weights_sha256=hashlib.sha256(
                        (directory / "state_weights.npz").read_bytes()).hexdigest(),
                    float_scalar_count=base["float_scalar_count"] + 36,
                    integer_scalar_count=base["integer_scalar_count"], literal_scalar_slots=17,
                    training_examples=0, optimizer_steps=0, gpu_weight_updates=0,
                    stateful=True, dense_stem_integrated=False, production_adoption=False)
    (directory / "manifest.json").write_bytes(_canonical(manifest) + b"\n")
    return manifest


def load_skill(directory):
    directory = Path(directory)
    raw = (directory / "manifest.json").read_bytes()
    if len(raw) > 16384:
        raise ValueError("skill manifest exceeds its bound")
    manifest = json.loads(raw)
    keys = {"schema", "model_digest", "protected_digest", "generation_id", "columns",
            "state_weights_sha256", "float_scalar_count", "integer_scalar_count",
            "literal_scalar_slots", "training_examples", "optimizer_steps", "gpu_weight_updates",
            "stateful", "dense_stem_integrated", "production_adoption"}
    if not isinstance(manifest, dict) or set(manifest) != keys:
        raise ValueError("skill manifest fields differ from the exact schema")
    result = _assemble(fc.load_generation(directory / "finite_control"))
    if (manifest.get("schema") != SCHEMA or manifest.get("model_digest") != result.model_digest
            or manifest.get("protected_digest") != result.protected_digest
            or manifest["generation_id"] != result.generation.generation_id
            or manifest["columns"] != list(COLUMNS)):
        raise ValueError("skill manifest identity mismatch")
    raw_weights = (directory / "state_weights.npz").read_bytes()
    if len(raw_weights) > 16384 or hashlib.sha256(raw_weights).hexdigest() != manifest["state_weights_sha256"]:
        raise ValueError("state weights differ from their retained identity")
    import io
    with np.load(io.BytesIO(raw_weights), allow_pickle=False) as a:
        if set(a.files) != {"event_weights", "prediction_weights"}:
            raise ValueError("unexpected state weight names")
        for name in a.files:
            if fc.tensor_digest(a[name]) != fc.tensor_digest(getattr(result, name)):
                raise ValueError("state weights do not match the declared law")
        loaded_events, loaded_heads = _frozen(a["event_weights"]), _frozen(a["prediction_weights"])
    arrays = fc.numeric_tables(result.generation)
    expected_meta = dict(float_scalar_count=sum(x.size for x in arrays.values() if x.dtype.kind == "f")+36,
                         integer_scalar_count=sum(x.size for x in arrays.values() if x.dtype.kind in "iu"),
                         literal_scalar_slots=17, training_examples=0, optimizer_steps=0,
                         gpu_weight_updates=0, stateful=True, dense_stem_integrated=False,
                         production_adoption=False)
    if any(type(manifest[k]) is not type(v) or manifest[k] != v for k,v in expected_meta.items()):
        raise ValueError("skill manifest counters or declared scope mismatch")
    return Skill(result.generation, loaded_events, loaded_heads, result.model_digest, result.protected_digest)


class Session:
    """One caller-owned state; concurrency and authority belong to its provider."""
    def __init__(self, skill, prior_ready, scope):
        prior = _real(prior_ready, "prior_ready")
        if not 0 <= prior <= 1:
            raise ValueError("prior_ready must lie in [0,1]")
        if not isinstance(scope, str) or not scope or len(scope) > 128 or "\0" in scope:
            raise ValueError("scope must be a nonempty bounded string")
        self.skill, self.scope = skill, scope
        self._posterior = (1 - prior, prior)
        self.revision, self.internal_time, self.log_evidence = 0, 0., 0.

    @property
    def posterior(self):
        return self._posterior

    def predict(self, action):
        if not isinstance(action, str) or action not in fc.ACTIONS:
            raise ValueError("unknown action")
        a = fc.ACTIONS.index(action)
        values = np.asarray(self._posterior) @ self.skill.prediction_weights[a]
        return dict(zip(COLUMNS, map(float, values)))

    def observe(self, action, observation):
        if not isinstance(action, str) or action not in fc.ACTIONS:
            raise ValueError("unknown action")
        if not isinstance(observation, str) or observation not in fc.OBSERVATIONS:
            raise ValueError("unknown observation")
        if self.revision >= MAX_EVENTS:
            raise ValueError("session event bound exhausted")
        a, o = fc.ACTIONS.index(action), fc.OBSERVATIONS.index(observation)
        joint = np.asarray(self._posterior) @ self.skill.event_weights[a, o]
        likelihood = float(joint.sum())
        if not math.isfinite(likelihood) or likelihood <= 0:
            raise ValueError("observation has no finite positive likelihood")
        posterior = tuple(map(float, joint / likelihood))
        clock = self.internal_time + float(self.skill.generation.tensors["duration"][a])
        log_evidence = self.log_evidence + math.log(likelihood)
        if clock > 1e12 or log_evidence < -1e9:
            raise ValueError("session numeric bound exhausted")
        before, prediction = self._posterior, self.predict(action)
        self._posterior, self.internal_time, self.log_evidence = posterior, clock, log_evidence
        self.revision += 1
        return dict(revision=self.revision, prior=list(before), posterior=list(posterior),
                    prediction=prediction, observation_likelihood=likelihood,
                    log_evidence=log_evidence, internal_time=clock, model_digest=self.skill.model_digest)

    def decide(self, horizon=None):
        return fc.decide(self.skill.generation, fc.Belief(*self._posterior), horizon)

    def plan(self, horizon=None):
        return fc.plan(self.skill.generation, fc.Belief(*self._posterior), horizon)

    def snapshot(self):
        body = dict(schema=STATE_SCHEMA, model_digest=self.skill.model_digest,
                    generation=self.skill.generation.generation_id, scope=self.scope,
                    revision=self.revision, posterior=list(self._posterior),
                    internal_time=self.internal_time, log_evidence=self.log_evidence)
        result = dict(body, snapshot_digest=hashlib.sha256(_canonical(body)).hexdigest())
        if len(_canonical(result)) > MAX_SNAPSHOT_BYTES:
            raise ValueError("snapshot exceeds its bound")
        return result

    def rebind(self, candidate):
        """Explicit objective-only rebinding; does not grant adoption authority."""
        if candidate.protected_digest != self.skill.protected_digest:
            raise ValueError("cannot reuse state under changed dynamics")
        result = Session(candidate, self._posterior[1], self.scope)
        result._posterior = self._posterior
        result.revision, result.internal_time, result.log_evidence = (
            self.revision, self.internal_time, self.log_evidence)
        return result


def start_session(skill, prior_ready, scope):
    return Session(skill, prior_ready, scope)


def restore_session(skill, snapshot, scope):
    keys = {"schema", "model_digest", "generation", "scope", "revision", "posterior",
            "internal_time", "log_evidence", "snapshot_digest"}
    if not isinstance(snapshot, dict) or set(snapshot) != keys:
        raise ValueError("snapshot fields do not match the exact schema")
    raw = _canonical(snapshot)
    if len(raw) > MAX_SNAPSHOT_BYTES:
        raise ValueError("snapshot exceeds its bound")
    if (snapshot["schema"] != STATE_SCHEMA or snapshot["model_digest"] != skill.model_digest
            or snapshot["generation"] != skill.generation.generation_id or snapshot["scope"] != scope):
        raise ValueError("snapshot is bound to a different model, generation or scope")
    body = {k: v for k, v in snapshot.items() if k != "snapshot_digest"}
    if snapshot["snapshot_digest"] != hashlib.sha256(_canonical(body)).hexdigest():
        raise ValueError("snapshot content digest mismatch")
    rev = snapshot["revision"]
    if type(rev) is not int or not 0 <= rev <= MAX_EVENTS:
        raise ValueError("revision must be a bounded nonnegative integer")
    probabilities = snapshot["posterior"]
    if not isinstance(probabilities, list) or len(probabilities) != 2:
        raise ValueError("posterior must be two probabilities")
    p = tuple(_real(v, "posterior") for v in probabilities)
    clock = _real(snapshot["internal_time"], "internal_time")
    log_evidence = _real(snapshot["log_evidence"], "log_evidence")
    durations = skill.generation.tensors["duration"]
    if (min(p) < 0 or max(p) > 1 or abs(sum(p) - 1) > 1e-14 or not 0 <= clock <= 1e12
            or not -1e9 <= log_evidence <= 1e-12):
        raise ValueError("snapshot probability, time or evidence bound violated")
    allowance = max(1., clock) * 1e-10
    if not rev * float(min(durations)) - allowance <= clock <= rev * float(max(durations)) + allowance:
        raise ValueError("clock is inconsistent with event count and action durations")
    if rev == 0 and (clock != 0 or log_evidence != 0):
        raise ValueError("an initial session cannot contain elapsed time or evidence")
    result = Session(skill, p[1], scope)
    result._posterior, result.revision = p, rev
    result.internal_time, result.log_evidence = clock, log_evidence
    return result
