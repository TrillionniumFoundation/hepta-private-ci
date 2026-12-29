"""Content identities for actual node inputs; no numeric entry at import."""
from dataclasses import dataclass
import hashlib
import json
import math
import struct

MAX_ATOMS = 1024
ROOT_TOLERANCE = 4e-14
MASS_TOLERANCE = 1e-12
CONTEXT_BYTE_CAP = 65536
RECORD_BYTE_CAP = 524288


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("ascii")


def digest(domain, value):
    return hashlib.sha256(domain.encode("ascii") + b"\0" + canonical(value)).hexdigest()


def hash64(value, name):
    if (type(value) is not str or len(value) != 64
            or any(c not in "0123456789abcdef" for c in value)):
        raise ValueError(name + " must be a lowercase SHA256")
    return value


def word(value):
    if type(value) is not float:
        raise TypeError("stored node coordinates must be actual binary64 floats")
    return struct.unpack("<Q", struct.pack("<d", value))[0]


def number(value):
    if type(value) is not int or not 0 <= value < 1 << 64:
        raise TypeError("complete u64 word required")
    return struct.unpack("<d", struct.pack("<Q", value))[0]


def words(values):
    return tuple(word(value) for value in values)


def hex_words(values):
    return [f"{value:016x}" for value in words(values)]


def finite(value, name):
    word(value)
    if not math.isfinite(value):
        raise ValueError(name + " must be finite")
    return value


@dataclass(frozen=True)
class PublicContext:
    """Upstream bytes are bound, not certified as a true environment law.

    Supply the real public-history/action/clock and parameter receipts. Names
    alone are never accepted as a forward tape by the backward interface.
    """
    public_history: bytes
    action_receipt: bytes
    clock_receipt: bytes
    parameter_snapshot: bytes
    law_source: bytes
    child_forward_ids: tuple
    law_role: str
    child_kinds: tuple
    child_receipts: tuple

    def wire(self, count):
        parts = ("public_history", "action_receipt", "clock_receipt",
                 "parameter_snapshot", "law_source")
        if any(type(getattr(self, name)) is not bytes or not getattr(self, name)
               for name in parts):
            raise TypeError("nonempty immutable upstream receipt bytes required")
        if (type(self.child_kinds) is not tuple or type(self.child_receipts) is not tuple
                or len(self.child_kinds) != count or len(self.child_receipts) != count
                or any(type(value) is not bytes for value in self.child_receipts)):
            raise ValueError("bounded ordered child kinds and receipt bytes required")
        if any(kind not in ("owned_node", "external_terminal") for kind in self.child_kinds):
            raise ValueError("closed child binding kind required")
        if sum(len(getattr(self, name)) for name in parts)+sum(map(len, self.child_receipts)) > CONTEXT_BYTE_CAP:
            raise ValueError("bounded upstream receipt bytes exceeded")
        if type(self.child_forward_ids) is not tuple or len(self.child_forward_ids) != count:
            raise ValueError("one ordered child identity per complete law atom required")
        for value in self.child_forward_ids:
            hash64(value, "child_forward_id")
        if self.law_role not in ("known_conditional_law", "frozen_prediction_detached"):
            raise ValueError("explicit known-law or detached-forecast role required")
        return {**{name: {"bytes": len(getattr(self, name)),
                           "sha256": hashlib.sha256(getattr(self, name)).hexdigest(),
                           "hex": getattr(self, name).hex()} for name in parts},
                "child_forward_ids": list(self.child_forward_ids),
                "child_kinds": list(self.child_kinds),
                "child_receipts_hex": [value.hex() for value in self.child_receipts],
                "law_role": self.law_role,
                "upstream_truth_or_public_admission_certified_here": False}


def terminal_id(receipt, value):
    if type(receipt) is not bytes or not receipt:
        raise ValueError("nonempty original terminal receipt bytes required")
    return digest("ndu.node.terminal-content.v1", {
        "receipt_hex": receipt.hex(), "value_f64_hex": f"{word(value):016x}"})


@dataclass(frozen=True)
class NodeInputs:
    probabilities: tuple
    continuations: tuple
    additive_reward: float
    delta: float
    rho: float
    lam: float
    beta: float
    bound: float

    def wire(self):
        if type(self.probabilities) is not tuple or type(self.continuations) is not tuple:
            raise TypeError("immutable complete ordered law vectors required")
        return {"p_f64_hex": hex_words(self.probabilities),
                "Y_f64_hex": hex_words(self.continuations),
                "driver_fields": ["k", "Delta", "rho", "lambda", "beta", "M"],
                "driver_f64_hex": hex_words((self.additive_reward, self.delta, self.rho,
                                               self.lam, self.beta, self.bound))}

    def validate(self):
        if type(self.probabilities) is not tuple or type(self.continuations) is not tuple:
            raise TypeError("immutable complete ordered law vectors required")
        count = len(self.probabilities)
        if not 1 <= count <= MAX_ATOMS or len(self.continuations) != count:
            raise ValueError("equal law vectors of length 1..1024 required")
        self.wire()
        for value in self.probabilities + self.continuations:
            finite(value, "law coordinate")
        for name in ("additive_reward", "delta", "rho", "lam", "beta", "bound"):
            finite(getattr(self, name), name)
        if not 1e-8 <= self.delta <= 1e6 or not 1e-8 <= self.bound <= 1e6:
            raise ValueError("delta and bound outside original bounded moment domain")
        if not 0 <= self.lam < self.rho <= 1e6 or self.beta < 0 or self.beta*self.bound > 1:
            raise ValueError("original monotone driver domain rejected")
        if self.additive_reward > 0:
            raise ValueError("k must be the original nonpositive additive reward")
        if any(not 0 <= value <= 1 for value in self.probabilities):
            raise ValueError("probability outside [0,1]")
        if any(not -self.bound <= value <= 0 for value in self.continuations):
            raise ValueError("continuation outside original bounded utility domain")
        mass = math.fsum(self.probabilities)
        if abs(mass-1.0) > MASS_TOLERANCE:
            raise ValueError("observed mass guard failed; probabilities are never normalized")
        return mass


def scale_call_bound(count):
    if type(count) is not int or not 1 <= count <= MAX_ATOMS:
        raise ValueError("bounded atom count required")
    return 3*((count+6)//7) + count + 3


def forward_charge(count):
    # Fixed structural rate: bounded scan, two own record encodings, and one
    # retained child-record verification per atom. This is not CPU instructions.
    return 128 + 64*count + 64*65 + CONTEXT_BYTE_CAP + (count+2)*RECORD_BYTE_CAP


def backward_charge(count):
    return 128 + 64*count + 2*RECORD_BYTE_CAP + 16*(2+scale_call_bound(count))
