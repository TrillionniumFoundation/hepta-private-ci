"""Consume the complete numeric-bank archive and bind its finite native state."""
from dataclasses import dataclass
from fractions import Fraction
import hashlib
import io
import json
from pathlib import Path
import zipfile

import numpy as np

from ..numeric_belief_20261231 import model as floating
from ..numeric_belief_native_20261231 import hia_loader, native_f32_patch_adapter
from ..regime_belief_native_20261231 import native_regime
from ..regime_belief_native_20261231.native_regime import Q16, Q30, decode_state, encode_config, encode_state

SCHEMA = "hepta.numeric-bank-q30-bound-state.v1"
FLOAT_RUNTIME = "e13a6d1c8fb72e215a20316be9d20d89736a461086083794975e61a9c026b2ee"


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def valid_identity(value):
    return type(value) is str and len(value) == 64 and all(c in "0123456789abcdef" for c in value)


def runtime_identity(native):
    record = dict(schema="hepta.numeric-bank-q30-bound-runtime.v1",
        source=native.receipt["source"], native_image=native.receipt["native_image"],
        installation=native.receipt["installation"],
        binding_sha256=digest(Path(__file__).read_bytes()),
        dependencies={Path(module.__file__).name: digest(Path(module.__file__).read_bytes())
                      for module in (floating, hia_loader, native_f32_patch_adapter, native_regime)},
        floating_runtime=FLOAT_RUNTIME, profile="canonical symmetric Q16 bank, rho=0",
        prior="floor Q30 times each stored F32 joint weight divided by exact total")
    return digest(canonical(record)), record


@dataclass(frozen=True)
class NativeBankState:
    model_id: str
    weights_id: str
    config_id: str
    runtime_id: str
    payload: bytes


@dataclass(frozen=True)
class BoundNumericBank:
    """Admit K<=64 symmetric Q16 channels and an arbitrary positive F32 prior.

    The archive digest binds metadata and every stored byte. Content identity is
    not publication authority. The owner still controls epochs and adoption.
    The numeric update executes in HIA; the host only admits and binds buffers.
    """
    weights: bytes
    runtime_id: str

    def __post_init__(self):
        if type(self.weights) is not bytes or floating.RUNTIME_ID != FLOAT_RUNTIME:
            raise ValueError("immutable archive and exact numeric runtime required")
        if not valid_identity(self.runtime_id):
            raise ValueError("lowercase native runtime identity required")
        with zipfile.ZipFile(io.BytesIO(self.weights)) as archive:
            infos = archive.infolist()
            if (len(infos) != 5 or len({item.filename for item in infos}) != 5
                    or sum(item.file_size for item in infos) > 1048576):
                raise ValueError("bounded nonduplicate numeric archive required")
        with np.load(io.BytesIO(self.weights), allow_pickle=False) as archive:
            metadata = json.loads(archive["metadata"].tobytes())
        if (type(metadata) is not dict or set(metadata) != {"schema", "identity", "parent"}
                or metadata["schema"] != floating.SCHEMA or not valid_identity(metadata["identity"])
                or (metadata["parent"] is not None and not valid_identity(metadata["parent"]))):
            raise ValueError("exact numeric metadata schema required")
        model = floating.Belief.loads(self.weights)
        k = len(model.prior)
        readout = np.zeros((2, 2*k), dtype="<f4")
        readout[0, ::2], readout[1, 1::2] = 1, 1
        if readout.tobytes() != model.readout.tobytes():
            raise ValueError("canonical plus/minus readout words required")
        probabilities, hazards = [], []
        for transition, emission in zip(model.transition, model.emission):
            p_scaled, h_scaled = float(emission[1, 0])*Q16, float(transition[1, 0])*Q16
            if (p_scaled != int(p_scaled) or h_scaled != int(h_scaled)
                    or not 0 < p_scaled < Q16 or not 0 <= h_scaled <= Q16//2):
                raise ValueError("interior reliability and hazard<=1/2 on exact Q16 grid required")
            p, h = int(p_scaled), int(h_scaled)
            expected_t = np.array([[Q16-h, h], [h, Q16-h]], dtype="<f4")/Q16
            expected_e = np.array([[Q16-p, p], [p, Q16-p]], dtype="<f4")/Q16
            if (transition.tobytes() != expected_t.astype("<f4").tobytes()
                    or emission.tobytes() != expected_e.astype("<f4").tobytes()):
                raise ValueError("all transition/emission words must match canonical symmetry")
            probabilities.append(p)
            hazards.append(h)
        exact = [Fraction.from_float(float(value)) for value in model.prior.ravel()]
        total = sum(exact, Fraction(0))
        normalized = [value/total for value in exact]
        scaled = [Q30*value for value in normalized]
        quantized = [value.numerator//value.denominator for value in scaled]
        deficit = Q30-sum(quantized)
        if not 0 <= deficit < 2*k:
            raise RuntimeError("global prior quantization mass invariant failed")
        config = encode_config(probabilities, hazards, 0)
        genesis = encode_state(quantized[::2], quantized[1::2])
        all_words = b"".join(getattr(model, name).tobytes() for name in floating.ARRAYS)
        admission = dict(schema="hepta.numeric-bank-q30-admission.v1", k=k,
            f32_parameter_count=len(all_words)//4, full_f32_sha256=digest(all_words),
            prior_f32_sha256=digest(model.prior.tobytes()), exact_prior_total=str(total),
            normalized_prior_fractions=[str(value) for value in normalized],
            prior_q30_words=quantized, prior_floor_residual_units=[str(value-q) for value, q in zip(scaled, quantized)],
            initial_mass_deficit_units=deficit, initial_raw_l1_error_fraction=str(Fraction(deficit, Q30)),
            zeroed_positive_prior_indices=[index for index, value in enumerate(quantized) if value == 0],
            rho_q16=0, probability_q16=probabilities, hazard_q16=hazards,
            first_observation="no hidden transition; rho is identically zero",
            state_update_is_weight_edit=False)
        for name, value in dict(model=model, model_id=model.identity, weights_id=digest(self.weights),
                raw_f32_sha256=digest(all_words), k=k, config=config, config_id=digest(config),
                genesis=genesis, admission=admission).items():
            object.__setattr__(self, name, value)
        self.validate(self.initial())

    def initial(self):
        return NativeBankState(self.model_id, self.weights_id, self.config_id, self.runtime_id, self.genesis)

    def validate(self, state):
        if (type(state) is not NativeBankState or state.model_id != self.model_id
                or state.weights_id != self.weights_id or state.config_id != self.config_id
                or state.runtime_id != self.runtime_id or type(state.payload) is not bytes):
            raise ValueError("model/archive/config/runtime immutable-state identity mismatch")
        decoded = decode_state(state.payload)
        words = decoded["a"]+decoded["b"]
        if (decoded["k"] != self.k or any(value > Q30 for value in words)
                or not Q30-2*self.k < sum(words) <= Q30):
            raise ValueError("bounded positive bank state with matching K required")
        if decoded["cursor"] == 0 and state.payload != self.genesis:
            raise ValueError("cursor-zero state must equal the exact authored-prior genesis")

    def step(self, native, observation, state):
        self.validate(state)
        if type(observation) is not int or observation not in (-1, 1):
            raise ValueError("one integer signed observation required")
        if runtime_identity(native)[0] != self.runtime_id:
            raise ValueError("native execution runtime identity mismatch")
        status, raw, receipt = native.step(self.config, state.payload, (observation+1)//2)
        if status:
            raise ValueError("native numeric bank step rejected: "+str(status))
        result = NativeBankState(self.model_id, self.weights_id, self.config_id, self.runtime_id, raw)
        self.validate(result)
        if decode_state(raw)["cursor"] != decode_state(state.payload)["cursor"]+1:
            raise RuntimeError("native cursor did not advance exactly once")
        return result, receipt

    def checkpoint(self, state):
        self.validate(state)
        return canonical(dict(schema=SCHEMA, model_id=state.model_id, weights_id=state.weights_id,
            config_id=state.config_id, runtime_id=state.runtime_id,
            payload_hex=state.payload.hex(), payload_sha256=digest(state.payload)))

    def restore(self, raw):
        if type(raw) is not bytes or len(raw) > 4096:
            raise ValueError("bounded immutable checkpoint required")
        item = json.loads(raw)
        if (type(item) is not dict or set(item) != {"schema", "model_id", "weights_id", "config_id",
                "runtime_id", "payload_hex", "payload_sha256"} or item["schema"] != SCHEMA):
            raise ValueError("exact numeric bank native checkpoint schema required")
        payload = bytes.fromhex(item["payload_hex"])
        if digest(payload) != item["payload_sha256"]:
            raise ValueError("checkpoint payload identity mismatch")
        state = NativeBankState(item["model_id"], item["weights_id"], item["config_id"], item["runtime_id"], payload)
        self.validate(state)
        return state
