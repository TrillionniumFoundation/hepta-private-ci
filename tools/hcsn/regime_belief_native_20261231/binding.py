"""Derive the native config from all admitted F32 bytes and bind checkpoints."""
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path

import numpy as np

from ..numeric_belief_20261231.compiler import flat_weights as bank_words
from ..numeric_belief_native_20261231 import hia_loader, native_f32_patch_adapter
from ..regime_belief_20261231 import model as floating
from ..regime_belief_20261231.compiler import flat_weights
from .native_regime import Q16, Q30, decode_state, encode_config, encode_state

SCHEMA = "hepta.regime-belief-q30-bound-state.v1"
FLOAT_RUNTIME = "f1b54ab0345706c54a24475c4f2d20455d913887754a55edbe886bb1fe174768"
BANK_WORDS_SHA = "c323c8496a2c167d5f6cc291f3aa05520185323600b2a9c0608134d306a8c62a"


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def runtime_identity(native):
    here = Path(__file__).parent
    record = dict(schema="hepta.regime-belief-q30-bound-runtime.v1",
        source=native.receipt["source"], native_image=native.receipt["native_image"],
        installation=native.receipt["installation"],
        adapters={name: digest((here/name).read_bytes()) for name in
                  ("binding.py", "native_regime.py", "build_regime_q30.py")},
        transport={Path(module.__file__).name: digest(Path(module.__file__).read_bytes())
                   for module in (hia_loader, native_f32_patch_adapter)},
        floating_runtime=FLOAT_RUNTIME, admitted_bank_words_sha256=BANK_WORDS_SHA)
    return digest(canonical(record)), record


@dataclass(frozen=True)
class BoundState:
    model_id: str
    config_id: str
    runtime_id: str
    payload: bytes


@dataclass(frozen=True)
class BoundRegime:
    """Admit the exact original 168-word bank plus uniform redraw and Q16 rho.

    Runtime IDs identify bytes; they are not execution authorization. Full model
    bytes determine every native config field, rather than caller-supplied IDs.
    """
    weights: bytes
    runtime_id: str

    def __post_init__(self):
        if type(self.weights) is not bytes or floating.RUNTIME_ID != FLOAT_RUNTIME:
            raise ValueError("exact frozen floating runtime and immutable weights required")
        if (type(self.runtime_id) is not str or len(self.runtime_id) != 64
                or any(c not in "0123456789abcdef" for c in self.runtime_id)):
            raise ValueError("lowercase native runtime identity required")
        model = floating.RegimeBelief.loads(self.weights)
        if (digest(bank_words(model.bank).tobytes()) != BANK_WORDS_SHA
                or not np.array_equal(model.regime_prior, np.ones(12, dtype="<f4"))):
            raise ValueError("frozen 168-word bank and 12 unit redraw weights required")
        rho = float(model.reset[0])*Q16
        if rho != int(rho) or not 0 <= rho < Q16:
            raise ValueError("reset must be an exact Q16 value in [0,1)")
        p = [int(float(x)*Q16) for x in model.bank.emission[:, 1, 0]]
        h = [int(float(x)*Q16) for x in model.bank.transition[:, 1, 0]]
        config = encode_config(p, h, int(rho))
        object.__setattr__(self, "model", model)
        object.__setattr__(self, "model_id", model.identity)
        object.__setattr__(self, "weights_sha256", digest(self.weights))
        object.__setattr__(self, "raw_f32_sha256", digest(flat_weights(model).tobytes()))
        object.__setattr__(self, "config", config)
        object.__setattr__(self, "config_id", digest(config))
        object.__setattr__(self, "genesis", encode_state([Q30//24]*12, [Q30//24]*12))
        self.validate(self.initial())

    def initial(self):
        return BoundState(self.model_id, self.config_id, self.runtime_id, self.genesis)

    def validate(self, state):
        if (type(state) is not BoundState or state.model_id != self.model_id
                or state.config_id != self.config_id or state.runtime_id != self.runtime_id
                or type(state.payload) is not bytes):
            raise ValueError("model/config/runtime immutable-state identity mismatch")
        value = decode_state(state.payload)
        masses = value["a"]+value["b"]
        if value["k"] != 12 or any(x > Q30 for x in masses) or not 0 < sum(masses) <= Q30:
            raise ValueError("bounded positive 12-hypothesis mass required")

    def step(self, native, observation, state):
        self.validate(state)
        if type(observation) is not int or observation not in (-1, 1):
            raise ValueError("one integer signed observation required")
        if runtime_identity(native)[0] != self.runtime_id:
            raise ValueError("native runtime identity mismatch")
        code, raw, receipt = native.step(self.config, state.payload, (observation+1)//2)
        if code:
            raise ValueError("native regime step rejected: "+str(code))
        result = BoundState(self.model_id, self.config_id, self.runtime_id, raw)
        self.validate(result)
        if decode_state(raw)["cursor"] != decode_state(state.payload)["cursor"]+1:
            raise RuntimeError("native cursor did not advance exactly once")
        return result, receipt

    def checkpoint(self, state):
        self.validate(state)
        return canonical(dict(schema=SCHEMA, model_id=state.model_id, config_id=state.config_id,
            runtime_id=state.runtime_id, payload_hex=state.payload.hex(), payload_sha256=digest(state.payload)))

    def restore(self, raw):
        if type(raw) is not bytes or len(raw) > 4096:
            raise ValueError("bounded checkpoint bytes required")
        item = json.loads(raw)
        if (type(item) is not dict or set(item) != {"schema", "model_id", "config_id", "runtime_id",
                "payload_hex", "payload_sha256"} or item["schema"] != SCHEMA):
            raise ValueError("exact bound regime checkpoint schema required")
        payload = bytes.fromhex(item["payload_hex"])
        if digest(payload) != item["payload_sha256"]:
            raise ValueError("checkpoint payload identity mismatch")
        result = BoundState(item["model_id"], item["config_id"], item["runtime_id"], payload)
        self.validate(result)
        return result
