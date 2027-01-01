"""Complete F32 bank admission and identity-bound exact integer CPU states."""
from dataclasses import dataclass
from fractions import Fraction as F
import hashlib
import io
import json
import math
from pathlib import Path
import platform
import zipfile

import numpy as np

from ..numeric_belief_20261231 import model as floating
from . import codec

SCHEMA = "hepta.exact-integer-belief-state.v1"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON field")
        result[key] = value
    return result


def identity(value):
    return type(value) is str and len(value) == 64 and all(c in "0123456789abcdef" for c in value)


RUNTIME_RECORD = canonical(dict(schema="hepta.exact-integer-belief-cpu-runtime.v1",
    model_sha256=sha(Path(__file__).read_bytes()), codec_sha256=sha(Path(codec.__file__).read_bytes()),
    numeric_model_sha256=sha(Path(floating.__file__).read_bytes()),
    python_implementation=platform.python_implementation(), python_version=platform.python_version(),
    numpy_version=np.__version__, arithmetic="exact Python integer masses; no gcd, floor, rescale or fallback"))
RUNTIME_ID = sha(RUNTIME_RECORD)


def read_model(raw):
    """Validate NPY extents before any allocation from declared array shape."""
    if type(raw) is not bytes or len(raw) > 1048576:
        raise ValueError("bounded immutable complete numeric NPZ required")
    names = set(floating.ARRAYS)|{"metadata"}
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        entries = archive.infolist()
        if (len(entries) != 5 or {entry.filename for entry in entries} != {name+".npy" for name in names}
                or sum(entry.file_size for entry in entries) > 1048576):
            raise ValueError("exact bounded numeric archive members required")
        arrays = {}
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
            expected = "|u1" if name == "metadata" else "<f4"
            if (dtype.str != expected or fortran or not 1 <= len(shape) <= 3
                    or any(type(size) is not int or size < 0 for size in shape)):
                raise ValueError("canonical C-order primitive array layout required")
            count = math.prod(shape)
            if stream.tell()+count*dtype.itemsize != len(payload):
                raise ValueError("declared NPY extent differs from retained bytes")
            arrays[name] = np.frombuffer(payload, dtype=dtype, count=count, offset=stream.tell()).reshape(shape)
    if arrays["metadata"].ndim != 1:
        raise ValueError("one-dimensional metadata bytes required")
    metadata = json.loads(arrays.pop("metadata").tobytes(), object_pairs_hook=unique_object)
    if (type(metadata) is not dict or set(metadata) != {"schema", "identity", "parent"}
            or metadata["schema"] != floating.SCHEMA or not identity(metadata["identity"])
            or (metadata["parent"] is not None and not identity(metadata["parent"]))):
        raise ValueError("exact numeric metadata required")
    model = floating.Belief(*(arrays[name] for name in floating.ARRAYS), parent=metadata["parent"])
    if model.identity != metadata["identity"]:
        raise ValueError("full numeric model content identity mismatch")
    return model


@dataclass(frozen=True)
class IntegerState:
    model_id: str
    weights_id: str
    config_id: str
    budget_id: str
    runtime_id: str
    payload: bytes


class StepRejected(ValueError):
    def __init__(self, status, message):
        self.status = status
        super().__init__(message)


@dataclass(frozen=True)
class ExactBank:
    weights: bytes
    limbs: int = 66
    max_steps: int = 64

    def __post_init__(self):
        if (type(self.limbs) is not int or not codec.MIN_LIMBS <= self.limbs <= codec.MAX_LIMBS
                or type(self.max_steps) is not int or not 1 <= self.max_steps <= codec.U32_MAX):
            raise ValueError("explicit finite limb and observation budgets required")
        model = read_model(self.weights)
        k = len(model.prior)
        wanted_readout = np.zeros((2, 2*k), dtype="<f4")
        wanted_readout[0, ::2], wanted_readout[1, 1::2] = 1, 1
        if model.readout.tobytes() != wanted_readout.tobytes():
            raise ValueError("all readout words must be canonical plus/minus sums")
        probabilities, hazards = [], []
        for transition, emission in zip(model.transition, model.emission):
            ps, hs = F.from_float(float(emission[1, 0]))*codec.D, F.from_float(float(transition[1, 0]))*codec.D
            if (ps.denominator != 1 or hs.denominator != 1 or not 0 < ps < codec.D
                    or not 0 <= hs <= codec.D//2):
                raise ValueError("interior symmetric exact Q16 channel required")
            p, h = int(ps), int(hs)
            wt = np.array([[codec.D-h, h], [h, codec.D-h]], dtype="<f4")/codec.D
            we = np.array([[codec.D-p, p], [p, codec.D-p]], dtype="<f4")/codec.D
            if transition.tobytes() != wt.astype("<f4").tobytes() or emission.tobytes() != we.astype("<f4").tobytes():
                raise ValueError("every transition and emission word must match exact canonical symmetry")
            probabilities.append(p)
            hazards.append(h)
        prior = tuple(F.from_float(float(value)) for value in model.prior.ravel())
        scale = math.lcm(*(value.denominator for value in prior))
        initial = tuple(int(value*scale) for value in prior)
        if any(value <= 0 or value.bit_length() > 32*(self.limbs-1) for value in initial):
            raise ValueError("initial integer prior requires positive mass and one spare limb")
        config = codec.encode_config(probabilities, hazards, self.limbs)
        genesis = codec.encode_payload(initial, k, self.limbs, 0)
        budget = canonical(dict(schema="hepta.exact-integer-belief-budget.v1", max_steps=self.max_steps,
            limbs=self.limbs, k=k, initial_payload_sha256=sha(genesis), rescale=False))
        raw_words = b"".join(getattr(model, name).tobytes() for name in floating.ARRAYS)
        admission = canonical(dict(schema="hepta.exact-integer-belief-admission.v1", k=k,
            f32_parameter_count=len(raw_words)//4, raw_f32_sha256=sha(raw_words),
            initial_prior_denominator=str(scale), initial_integer_masses=[str(value) for value in initial],
            exact_prior_total=str(sum(prior)), initial_integer_total=str(sum(initial)),
            prior_max_bits=max(value.bit_length() for value in initial), probabilities_q16=probabilities,
            hazards_q16=hazards, limbs=self.limbs, max_steps=self.max_steps,
            update="emission only at cursor zero; later transition then emission; no gcd or floor",
            state_update_is_weight_edit=False))
        fields = dict(model=model, model_id=model.identity, weights_id=sha(self.weights), k=k,
            probabilities=tuple(probabilities), hazards=tuple(hazards), initial_scale=scale,
            initial_masses=initial, config=config, config_id=sha(config), genesis=genesis,
            budget_bytes=budget, budget_id=sha(budget), runtime_id=RUNTIME_ID, admission_bytes=admission)
        for name, value in fields.items():
            object.__setattr__(self, name, value)
        self.validate(self.initial())

    def initial(self):
        return IntegerState(self.model_id, self.weights_id, self.config_id, self.budget_id, self.runtime_id, self.genesis)

    def validate(self, state):
        if (type(state) is not IntegerState or any(getattr(state, key) != getattr(self, key)
                for key in ("model_id", "weights_id", "config_id", "budget_id", "runtime_id"))):
            raise ValueError("model/archive/config/budget/runtime identity mismatch")
        k, limbs, cursor, masses = codec.decode_payload(state.payload)
        if k != self.k or limbs != self.limbs or cursor > self.max_steps or any(value <= 0 for value in masses):
            raise ValueError("bounded positive complete integer state required")
        if cursor == 0 and state.payload != self.genesis:
            raise ValueError("cursor-zero payload must equal the exact stored-prior genesis")
        return cursor, masses

    def step(self, observation, state=None):
        state = self.initial() if state is None else state
        cursor, masses = self.validate(state)
        if type(observation) is not int or observation not in (-1, 1):
            raise ValueError("one integer signed observation required")
        if cursor >= self.max_steps:
            raise StepRejected(14, "explicit observation budget exhausted; state unchanged")
        status, after = codec.reference_step(self.config, codec.envelope(state.payload), (observation+1)//2)
        if status:
            raise StepRejected(status, "exact integer update rejected before mutation: "+str(status))
        payload = after[:len(state.payload)]
        next_state = IntegerState(self.model_id, self.weights_id, self.config_id, self.budget_id, self.runtime_id, payload)
        next_cursor, updated = self.validate(next_state)
        if next_cursor != cursor+1:
            raise ArithmeticError("integer clock did not advance exactly once")
        evidence = F(sum(updated), sum(masses)*(codec.D if cursor == 0 else codec.D**2))
        return next_state, evidence

    def joint(self, state):
        _, masses = self.validate(state)
        return tuple(F(value, sum(masses)) for value in masses)

    def outputs(self, state):
        joint = self.joint(state)
        return sum(joint[::2], F(0)), sum(joint[1::2], F(0))

    def checkpoint(self, state):
        self.validate(state)
        return canonical(dict(schema=SCHEMA, model_id=state.model_id, weights_id=state.weights_id,
            config_id=state.config_id, budget_id=state.budget_id, runtime_id=state.runtime_id,
            payload_hex=state.payload.hex(), payload_sha256=sha(state.payload)))

    def restore(self, raw):
        if type(raw) is not bytes or len(raw) > 2*codec.MAX_ENVELOPE+4096:
            raise ValueError("bounded immutable integer checkpoint required")
        item = json.loads(raw, object_pairs_hook=unique_object)
        keys = {"schema", "model_id", "weights_id", "config_id", "budget_id", "runtime_id", "payload_hex", "payload_sha256"}
        if type(item) is not dict or set(item) != keys or item["schema"] != SCHEMA or type(item["payload_hex"]) is not str:
            raise ValueError("exact integer checkpoint schema required")
        payload = bytes.fromhex(item["payload_hex"])
        if payload.hex() != item["payload_hex"] or sha(payload) != item["payload_sha256"]:
            raise ValueError("integer checkpoint payload identity mismatch")
        state = IntegerState(*(item[key] for key in ("model_id", "weights_id", "config_id", "budget_id", "runtime_id")), payload)
        self.validate(state)
        return state
