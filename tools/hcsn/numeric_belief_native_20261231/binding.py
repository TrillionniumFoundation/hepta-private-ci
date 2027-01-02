"""Model/config/runtime state custody recovered from the original written contract.
Hashes identify bytes; they are not signatures or proof of metadata authenticity.
"""
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import struct

if __package__:
    from .native_bayes_q30 import Q16, Q30, decode_state
else:
    from native_bayes_q30 import Q16, Q30, decode_state

SCHEMA = "hepta.numeric-belief-q30-bound-state.recovery.v2"


def sha256(raw):
    return hashlib.sha256(raw).hexdigest()


def runtime_identity(native):
    here = Path(__file__).parent
    record = dict(schema="hepta.numeric-belief-q30-bound-runtime.recovery.v2",
        source=native.receipt["source"], native_image=native.receipt["native_image"],
        installation=native.receipt["installation"],
        adapters={name: sha256((here/name).read_bytes()) for name in
            ("binding.py", "native_bayes_q30.py", "native_f32_patch_adapter.py", "hia_loader.py")})
    return sha256(json.dumps(record, sort_keys=True, separators=(",", ":")).encode()), record


def checked_identity(value):
    if (type(value) is not str or len(value) != 64
            or any(c not in "0123456789abcdef" for c in value)):
        raise ValueError("lowercase SHA256 identity required")
    return value


@dataclass(frozen=True)
class BoundState:
    model_id: str
    config_id: str
    runtime_id: str
    payload: bytes


@dataclass(frozen=True)
class BoundModel:
    model_id: str
    config: bytes
    genesis: bytes
    runtime_id: str

    def __post_init__(self):
        checked_identity(self.model_id)
        checked_identity(self.runtime_id)
        if type(self.config) is not bytes or len(self.config) < 8 or self.config[:4] != b"BQ16":
            raise ValueError("Q16 config bytes required")
        k = struct.unpack_from("<I", self.config, 4)[0]
        if not 1 <= k <= 64 or len(self.config) != 8+8*k:
            raise ValueError("bounded exact Q16 config required")
        for i in range(k):
            p, h = struct.unpack_from("<II", self.config, 8+8*i)
            if not 0 < p < Q16 or h > Q16//2:
                raise ValueError("Q16 probability or hazard outside profile")
        state = self.initial()
        self.validate(state)
        if decode_state(state.payload)["cursor"] != 0:
            raise ValueError("genesis cursor must be zero; edited models require replay")

    @property
    def config_id(self):
        return sha256(self.config)

    def initial(self):
        return BoundState(self.model_id, self.config_id, self.runtime_id, self.genesis)

    def validate(self, state):
        if (not isinstance(state, BoundState) or state.model_id != self.model_id
                or state.config_id != self.config_id or state.runtime_id != self.runtime_id):
            raise ValueError("model/config/runtime identity mismatch")
        if type(state.payload) is not bytes:
            raise ValueError("immutable state bytes required")
        decoded = decode_state(state.payload)
        if decoded["k"] != struct.unpack_from("<I", self.config, 4)[0]:
            raise ValueError("state/config dimension mismatch")
        masses = decoded["a"]+decoded["b"]
        if any(x > Q30 for x in masses) or not 0 < sum(masses) <= Q30:
            raise ValueError("positive bounded global Q30 state mass required")

    def step(self, native, observation, state):
        self.validate(state)
        if type(observation) is not int or observation not in (-1, 1):
            raise ValueError("one signed observation required")
        if runtime_identity(native)[0] != self.runtime_id:
            raise ValueError("native runtime identity mismatch")
        code, output, receipt = native.step(self.config, state.payload, (observation+1)//2)
        if code:
            raise ValueError("native Q30 step rejected with status "+str(code))
        result = BoundState(self.model_id, self.config_id, self.runtime_id, output)
        self.validate(result)
        if decode_state(output)["cursor"] != decode_state(state.payload)["cursor"]+1:
            raise RuntimeError("native observation cursor did not advance exactly once")
        return result, receipt

    def checkpoint(self, state):
        self.validate(state)
        return json.dumps(dict(schema=SCHEMA, model_id=state.model_id,
            config_id=state.config_id, runtime_id=state.runtime_id,
            payload_hex=state.payload.hex(), payload_sha256=sha256(state.payload)),
            sort_keys=True, separators=(",", ":")).encode()

    def restore(self, raw):
        if type(raw) is not bytes or len(raw) > 4096:
            raise ValueError("bounded checkpoint bytes required")
        item = json.loads(raw)
        fields = {"schema", "model_id", "config_id", "runtime_id", "payload_hex", "payload_sha256"}
        if type(item) is not dict or set(item) != fields or item["schema"] != SCHEMA:
            raise ValueError("exact bound checkpoint schema required")
        payload = bytes.fromhex(item["payload_hex"])
        if sha256(payload) != item["payload_sha256"]:
            raise ValueError("checkpoint payload identity mismatch")
        state = BoundState(item["model_id"], item["config_id"], item["runtime_id"], payload)
        self.validate(state)
        return state
