"""Immutable full F32 renewal weights and complete two-branch F64 log state."""
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
import hashlib
import io
import json
import math
import platform
import zipfile

import numpy as np

from ..numeric_belief_20261231.model import Belief, State as BaseState, RUNTIME_ID as BASE_RUNTIME

SCHEMA = "hepta.renewal-belief-weights.v1"
STATE_SCHEMA = "hepta.renewal-belief-state.v1"
MAX_STATE_BYTES = 65536
BASE_ID = "ed3bb0b61218862191b93a6acf3ee8ca1be8c317f562a506d4e26d4d94ee9dff"
BASE_NPZ_SHA = "6b7c3b48c0550632a8d1b38d3d8afe1d2f3735bd4df00814cb8310ea9631bab7"
ARRAYS = ("branch_prior", "reset", "clock", "transition", "emission", "readout")
SHAPES = {"branch_prior": (2,), "reset": (128,), "clock": (128,),
          "transition": (128, 128), "emission": (2, 128), "readout": (2, 128)}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


RUNTIME_ID = sha(canonical(dict(schema=SCHEMA, source=sha(Path(__file__).read_bytes()),
    base_runtime=BASE_RUNTIME, python=platform.python_version(), numpy=np.__version__,
    machine=platform.machine(), arithmetic="complete-f64-log-state")))


def frozen(value, dtype):
    array = np.ascontiguousarray(value, dtype=dtype)
    return np.frombuffer(array.tobytes(), dtype=dtype).reshape(array.shape)


def unique_fields(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate metadata field")
        result[key] = value
    return result


def require_log_list(value, length):
    if type(value) is not list or len(value) != length:
        raise ValueError("fixed-length log list required before array conversion")
    for item in value:
        try:
            valid = type(item) in (int, float) and math.isfinite(item)
        except (OverflowError, TypeError):
            valid = False
        if not valid:
            raise ValueError("finite real log values required before array conversion")


def read_arrays(raw):
    """Check every retained NPY extent before any shape-driven array creation."""
    if type(raw) is not bytes or len(raw) > 2**20:
        raise ValueError("bounded immutable NPZ bytes required")
    names = set(ARRAYS) | {"metadata", "base_npz"}
    checked = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        entries = archive.infolist()
        if (len(entries) != len(names)
                or {entry.filename for entry in entries} != {name+".npy" for name in names}
                or sum(entry.file_size for entry in entries) > 2**20):
            raise ValueError("exact bounded unique archive members required")
        for entry in entries:
            payload = archive.read(entry)
            stream = io.BytesIO(payload)
            version = np.lib.format.read_magic(stream)
            if version == (1, 0):
                shape, fortran, dtype = np.lib.format.read_array_header_1_0(stream)
            elif version == (2, 0):
                shape, fortran, dtype = np.lib.format.read_array_header_2_0(stream)
            else:
                raise ValueError("primitive NPY version required")
            name = entry.filename[:-4]
            expected = "<f4" if name in ARRAYS else "|u1"
            if (dtype.str != expected or fortran
                    or any(type(size) is not int or size < 0 for size in shape)):
                raise ValueError("canonical C-order primitive stored array required")
            count = math.prod(shape)
            if stream.tell()+count*dtype.itemsize != len(payload):
                raise ValueError("declared NPY extent differs from retained bytes")
            if ((name in SHAPES and shape != SHAPES[name])
                    or (name == "base_npz" and shape != (2071,))
                    or (name == "metadata" and (len(shape) != 1 or not 1 <= count <= 4096))):
                raise ValueError("fixed weight or bounded byte-array shape required")
            checked[name] = (payload, dtype, count, stream.tell(), shape)
    return {name:np.frombuffer(payload,dtype=dtype,count=count,offset=offset).reshape(shape)
            for name,(payload,dtype,count,offset,shape) in checked.items()}


def total(log_values):
    return float(np.logaddexp.reduce(np.asarray(log_values).ravel()))


def identity(base_raw, arrays):
    digest = hashlib.sha256(SCHEMA.encode())
    digest.update(bytes.fromhex(sha(base_raw)))
    for name in ARRAYS:
        value = arrays[name]
        digest.update(name.encode() + str((value.shape, value.dtype.str)).encode() + value.tobytes())
    return digest.hexdigest()


@dataclass(frozen=True)
class RenewalState:
    model_id: str
    runtime_id: str
    cursor: int
    base: BaseState
    log_renewal: np.ndarray
    log_gate: np.ndarray

    def __post_init__(self):
        for name in ("log_renewal", "log_gate"):
            value = getattr(self, name)
            if not isinstance(value, np.ndarray):
                raise ValueError("complete numeric log arrays required")
            object.__setattr__(self, name, frozen(value, value.dtype))

    @property
    def log_joint(self):
        return frozen(np.r_[self.log_gate[0] + self.base.log_joint.ravel(),
                            self.log_gate[1] + self.log_renewal], "<f8")

    @property
    def joint(self):
        return np.exp(self.log_joint)


class RenewalBelief:
    """Original B actor plus a 128-state renewal actor, with shared evidence mass."""
    def __setattr__(self, name, value):
        if getattr(self, "_sealed", False):
            raise AttributeError("immutable gene archive and runtime")
        object.__setattr__(self, name, value)

    def __init__(self, base_raw, **arrays):
        base_raw = bytes(base_raw)
        if sha(base_raw) != BASE_NPZ_SHA:
            raise ValueError("the original base file bytes must be preserved")
        self.base_raw = base_raw
        self.base = Belief.loads(base_raw)
        if self.base.identity != BASE_ID or self.base.prior.shape != (12, 2):
            raise ValueError("original 24-state base required")
        if set(arrays) != set(ARRAYS):
            raise ValueError("all and only declared renewal arrays required")
        for name in ARRAYS:
            value = arrays[name]
            if np.iscomplexobj(value):
                raise ValueError("real stored weights required")
            value = frozen(value, "<f4")
            if value.shape != SHAPES[name] or not np.isfinite(value).all():
                raise ValueError("complete finite fixed-shape F32 arrays required")
            setattr(self, name, value)
        if np.any(self.branch_prior <= 0) or np.any(self.reset <= 0):
            raise ValueError("positive branch and reset priors required")
        reset = [Fraction(float(x)) for x in self.reset]
        if (sum(reset) != 1
                or sum(Fraction(float(x)) for x in self.branch_prior) != 1):
            raise ValueError("stored reset and branch priors must sum exactly to one")
        if np.any(self.clock <= 0) or np.any(self.clock > 1):
            raise ValueError("renewal probabilities must lie in (0,1]")
        clock = [Fraction(float(x)) for x in self.clock]
        for v in range(128):
            column = [Fraction(float(self.transition[u,v])) for u in range(128)]
            expected = [reset[u]*clock[v]+((1-clock[v]) if u == v else 0)
                        for u in range(128)]
            if min(column) <= 0 or sum(column) != 1 or column != expected:
                raise ValueError("full stored transition requires exact Fraction normalization and rank-one relation")
        if (np.any(self.emission <= 0) or np.any(self.emission >= 1)
                or any(sum(Fraction(float(self.emission[x,u])) for x in range(2)) != 1
                       for u in range(128))):
            raise ValueError("interior, exactly normalized emission columns required")
        canonical_readout = np.zeros((2,128), dtype="<f4")
        canonical_readout[0,::2], canonical_readout[1,1::2] = 1, 1
        if not np.array_equal(self.readout, canonical_readout):
            raise ValueError("this schema has the declared canonical binary state readout")
        self.identity = identity(base_raw, {name:getattr(self,name) for name in ARRAYS})
        self.parent = BASE_ID
        self._sealed = True

    def arrays(self):
        return {name:getattr(self,name) for name in ARRAYS}

    def initial(self):
        gate = np.log(self.branch_prior.astype(np.float64))
        renewal = np.log(self.reset.astype(np.float64))
        return RenewalState(self.identity, RUNTIME_ID, 0, self.base.initial(),
            frozen(renewal-total(renewal), "<f8"), frozen(gate-total(gate), "<f8"))

    def validate(self, state):
        if (not isinstance(state, RenewalState) or state.model_id != self.identity
                or state.runtime_id != RUNTIME_ID or type(state.cursor) is not int
                or not 0 <= state.cursor < 2**63):
            raise ValueError("new model/runtime/frontier identity required")
        self.base.validate(state.base)
        if state.base.cursor != state.cursor:
            raise ValueError("both branches must share one observation frontier")
        for value, shape in ((state.log_renewal,(128,)), (state.log_gate,(2,))):
            if (value.shape != shape or value.dtype != np.dtype("<f8")
                    or not np.isfinite(value).all() or abs(total(value)) > 1e-12):
                raise ValueError("complete normalized F64 log state required")
        if state.log_joint.shape != (152,) or abs(total(state.log_joint)) > 1e-12:
            raise ValueError("one globally normalized 152-state joint required")
        if state.cursor == 0:
            genesis = self.initial()
            if (state.base.log_joint.tobytes() != genesis.base.log_joint.tobytes()
                    or state.log_renewal.tobytes() != genesis.log_renewal.tobytes()
                    or state.log_gate.tobytes() != genesis.log_gate.tobytes()):
                raise ValueError("cursor zero requires the complete canonical genesis")

    def _predict_renewal(self, log_state, cursor):
        if not cursor:
            return log_state
        clock = self.clock.astype(np.float64)
        reset_mass = total(log_state + np.log(clock))
        with np.errstate(divide="ignore"):
            continuation = log_state + np.log1p(-clock)
        return np.logaddexp(continuation,
                            np.log(self.reset.astype(np.float64)) + reset_mass)

    def step(self, observation, state=None):
        state = self.initial() if state is None else state
        self.validate(state)
        if type(observation) is not int or observation not in (-1,1):
            raise ValueError("one integer binary observation required")
        base_state, base_evidence = self.base.step(observation, state.base)
        proposal = self._predict_renewal(state.log_renewal, state.cursor)
        proposal = proposal + np.log(self.emission[(observation+1)//2].astype(np.float64))
        renewal_evidence = total(proposal)
        gate_proposal = state.log_gate + np.array([math.log(base_evidence), renewal_evidence])
        common_evidence = total(gate_proposal)
        next_state = RenewalState(self.identity, RUNTIME_ID, state.cursor+1, base_state,
            frozen(proposal-renewal_evidence,"<f8"), frozen(gate_proposal-common_evidence,"<f8"))
        self.validate(next_state)
        return next_state, math.exp(common_evidence)

    def outputs(self, state):
        self.validate(state)
        gate = np.exp(state.log_gate)
        return gate[0]*self.base.outputs(state.base) + gate[1]*(
            self.readout.astype(np.float64) @ np.exp(state.log_renewal))

    def forecast_plus(self, state):
        self.validate(state)
        base_log = math.log(self.base.forecast_plus(state.base))
        renewal_log = total(self._predict_renewal(state.log_renewal,state.cursor)
            + np.log(self.emission[1].astype(np.float64)))
        result = math.exp(total(state.log_gate + np.array([base_log,renewal_log])))
        if not 0 < result < 1:
            raise ValueError("finite interior mixture forecast required")
        return result

    def base_outputs(self, state):
        self.validate(state)
        return self.base.outputs(state.base)

    def base_forecast_plus(self, state):
        self.validate(state)
        return self.base.forecast_plus(state.base)

    def dumps(self):
        metadata = dict(schema=SCHEMA, identity=self.identity, parent=self.parent,
                        runtime_id=RUNTIME_ID, base_npz_sha256=BASE_NPZ_SHA)
        stream = io.BytesIO()
        np.savez(stream, metadata=np.frombuffer(canonical(metadata),dtype="u1"),
                 base_npz=np.frombuffer(self.base_raw,dtype="u1"), **self.arrays())
        return stream.getvalue()

    @classmethod
    def loads(cls, raw):
        archive = read_arrays(raw)
        metadata = json.loads(archive["metadata"].tobytes(),object_pairs_hook=unique_fields)
        expected_keys={"schema","identity","parent","runtime_id","base_npz_sha256"}
        if (type(metadata) is not dict or set(metadata) != expected_keys or metadata["schema"] != SCHEMA
                or metadata["runtime_id"] != RUNTIME_ID or metadata["parent"] != BASE_ID
                or metadata["base_npz_sha256"] != BASE_NPZ_SHA):
            raise ValueError("weight schema/runtime/parent mismatch")
        result = cls(archive["base_npz"].tobytes(), **{name:archive[name] for name in ARRAYS})
        if result.identity != metadata["identity"]:
            raise ValueError("complete materialized weight identity mismatch")
        return result

    def checkpoint(self, state):
        self.validate(state)
        return canonical(dict(schema=STATE_SCHEMA,model_id=self.identity,runtime_id=RUNTIME_ID,
            cursor=state.cursor,base=json.loads(self.base.checkpoint(state.base)),
            log_renewal=state.log_renewal.tolist(),log_gate=state.log_gate.tolist()))

    def restore(self, raw):
        if type(raw) is not bytes or not 1 <= len(raw) <= MAX_STATE_BYTES:
            raise ValueError("bounded immutable state bytes required")
        item = json.loads(raw,object_pairs_hook=unique_fields)
        if (type(item) is not dict
                or set(item) != {"schema","model_id","runtime_id","cursor","base","log_renewal","log_gate"}
                or item["schema"] != STATE_SCHEMA):
            raise ValueError("complete new-schema state required")
        require_log_list(item["log_renewal"],128)
        require_log_list(item["log_gate"],2)
        base = item["base"]
        if (type(base) is not dict or set(base) != {"schema","model_id","runtime_id","cursor","log_joint"}
                or type(base["log_joint"]) is not list or len(base["log_joint"]) != 12):
            raise ValueError("complete original base state layout required before array conversion")
        for row in base["log_joint"]:
            require_log_list(row,2)
        state = RenewalState(item["model_id"],item["runtime_id"],item["cursor"],
            self.base.restore(canonical(base)),
            frozen(item["log_renewal"],"<f8"),frozen(item["log_gate"],"<f8"))
        self.validate(state)
        return state
