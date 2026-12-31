"""A hypothesis-redraw HMM with immutable F32 parameters and complete log state."""
import hashlib
import io
import json
from pathlib import Path
import zipfile

import numpy as np

from ..numeric_belief_20261231 import model as base_runtime
from ..numeric_belief_20261231.model import Belief, State, frozen, log_total, message

SCHEMA = "hepta.regime-belief-weights.v1"
STATE_SCHEMA = "hepta.regime-belief-state.v1"
ARRAYS = base_runtime.ARRAYS + ("regime_prior", "reset")
RUNTIME_ID = hashlib.sha256(
    Path(__file__).read_bytes() + Path(base_runtime.__file__).read_bytes()).hexdigest()


class RegimeBelief:
    """Redraw the hypothesis, preserve the latent sign, then advance and observe.

    The first observation advances neither hypothesis nor latent sign. Redraw
    weights are stored as positive unnormalized F32 values, not as rounded
    conditional probabilities. Their normalization is part of F64 inference.
    """

    def __setattr__(self, name, value):
        if getattr(self, "_sealed", False):
            raise AttributeError("immutable regime-belief weights")
        object.__setattr__(self, name, value)

    def __init__(self, prior, transition, emission, readout, regime_prior, reset,
                 *, parent=None):
        self.bank = Belief(prior, transition, emission, readout)
        if np.iscomplexobj(regime_prior) or np.iscomplexobj(reset):
            raise ValueError("real regime parameters required")
        self.regime_prior = frozen(regime_prior, "<f4")
        self.reset = frozen(reset, "<f4")
        if (self.regime_prior.shape != (len(self.bank.prior),)
                or not np.isfinite(self.regime_prior).all()
                or np.any(self.regime_prior <= 0)
                or self.reset.shape != (1,) or not np.isfinite(self.reset).all()
                or not 0 <= self.reset[0] < 1):
            raise ValueError("positive redraw weights and one stored reset in [0,1) required")
        if parent is not None and (not isinstance(parent, str) or len(parent) != 64
                                   or any(c not in "0123456789abcdef" for c in parent)):
            raise ValueError("parent must be a model identity or null")
        log_prior = np.log(self.regime_prior.astype(np.float64))
        self._log_redraw = frozen(log_prior-log_total(log_prior), "<f8")
        digest = hashlib.sha256(SCHEMA.encode())
        for name, array in self.arrays().items():
            digest.update(name.encode()+str((array.shape, array.dtype.str)).encode()
                          +array.tobytes())
        self.identity, self.parent = digest.hexdigest(), parent
        self._sealed = True

    def arrays(self):
        return dict(**{name: getattr(self.bank, name) for name in base_runtime.ARRAYS},
                    regime_prior=self.regime_prior, reset=self.reset)

    def initial(self):
        old = self.bank.initial()
        return State(self.identity, RUNTIME_ID, 0, old.log_joint)

    def validate(self, state):
        if (not isinstance(state, State) or state.model_id != self.identity
                or state.runtime_id != RUNTIME_ID or type(state.cursor) is not int
                or not 0 <= state.cursor < 2**63):
            raise ValueError("regime model/runtime/frontier identity mismatch")
        joint = state.log_joint
        if (joint.shape != self.bank.prior.shape or joint.dtype != np.dtype("<f8")
                or not np.isfinite(joint).all() or abs(log_total(joint)) > 1e-12):
            raise ValueError("normalized finite log posterior required")

    def _message(self, state, observation):
        old = state.log_joint
        rho = float(self.reset[0])
        if state.cursor and rho:
            sign_mass = np.logaddexp.reduce(old, axis=0)
            reset_mass = self._log_redraw[:, None]+sign_mass[None, :]
            old = np.logaddexp(np.log1p(-rho)+old, np.log(rho)+reset_mass)
        return message(self.bank.transition, self.bank.emission, old,
                       state.cursor, observation)

    def step(self, observation, state=None):
        state = self.initial() if state is None else state
        self.validate(state)
        if type(observation) is not int or observation not in (-1, 1):
            raise ValueError("one integer observation, minus or plus, required")
        proposal = self._message(state, observation)
        normalizer = log_total(proposal)
        if not np.isfinite(normalizer):
            raise ValueError("nonfinite evidence normalizer")
        result = State(self.identity, RUNTIME_ID, state.cursor+1,
                       frozen(proposal-normalizer, "<f8"))
        self.validate(result)
        return result, float(np.exp(normalizer))

    def outputs(self, state):
        self.validate(state)
        return self.bank.readout.astype(np.float64) @ state.joint.ravel()

    def forecast_plus(self, state):
        self.validate(state)
        return float(np.exp(log_total(self._message(state, 1))))

    def dumps(self):
        metadata = dict(schema=SCHEMA, identity=self.identity, parent=self.parent)
        stream = io.BytesIO()
        np.savez(stream, metadata=np.frombuffer(json.dumps(metadata, sort_keys=True).encode(),
                                               dtype="u1"), **self.arrays())
        return stream.getvalue()

    @classmethod
    def loads(cls, raw):
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            infos = archive.infolist()
            if (sum(item.file_size for item in infos) > 1048576
                    or len({item.filename for item in infos}) != len(infos)):
                raise ValueError("bounded nonduplicate weight archive required")
        with np.load(io.BytesIO(raw), allow_pickle=False) as archive:
            if set(archive.files) != set(ARRAYS)|{"metadata"}:
                raise ValueError("exact regime weight manifest required")
            if any(archive[name].dtype != np.dtype("<f4") for name in ARRAYS):
                raise ValueError("stored weights must be exact little-endian F32")
            if archive["metadata"].dtype != np.dtype("u1") or archive["metadata"].ndim != 1:
                raise ValueError("byte vector metadata required")
            metadata = json.loads(archive["metadata"].tobytes())
            if (set(metadata) != {"schema", "identity", "parent"}
                    or metadata["schema"] != SCHEMA):
                raise ValueError("unknown regime weight metadata")
            model = cls(*(archive[name] for name in ARRAYS), parent=metadata["parent"])
        if model.identity != metadata["identity"]:
            raise ValueError("weight identity mismatch")
        return model

    def checkpoint(self, state):
        self.validate(state)
        return json.dumps(dict(schema=STATE_SCHEMA, model_id=state.model_id,
            runtime_id=state.runtime_id, cursor=state.cursor, log_joint=state.log_joint.tolist()),
            sort_keys=True, allow_nan=False).encode()

    def restore(self, raw):
        if len(raw) > 1048576:
            raise ValueError("bounded state required")
        item = json.loads(raw)
        if (set(item) != {"schema", "model_id", "runtime_id", "cursor", "log_joint"}
                or item["schema"] != STATE_SCHEMA):
            raise ValueError("unknown regime state metadata")
        state = State(item["model_id"], item["runtime_id"], item["cursor"],
                      frozen(item["log_joint"], "<f8"))
        self.validate(state)
        return state
