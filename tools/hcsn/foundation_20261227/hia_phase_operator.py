"""Optional native HIA fixed-Q24 x/v/b phase, with no numerical Python oracle.

All field lookup, boundary relaxation, 32 implicit bisections, recovery update
and typed output writes execute in the retained HIA shared ELF. Python owns
input quantization, local buffers and FFI dispatch only. This profile does not
replace the canonical floating-point MovingImplicit implementation.
"""

import base64
import ctypes
from dataclasses import asdict, dataclass
import hashlib
import json
import math
import operator
from pathlib import Path
import platform
import struct
import tempfile


Q24 = 1 << 24
NATIVE_SHA256 = "1218de9c90d6e77f49bb8271bd7d6b370ef2e3038f46e2d748a73dbaacc4d3fa"
PROFILE_SHA256 = "d1809a451326276bef1f91b75a134ed26a7a860e934543219a9e098a8b358855"


@dataclass(frozen=True)
class PhaseState:
    x: float
    v: float
    b: float

    def as_tuple(self):
        return self.x, self.v, self.b


@dataclass(frozen=True)
class PhaseOutput:
    state: PhaseState
    margin: float
    call: float
    risk: float
    table_equation_residual: float
    iterations: int
    words: tuple

    def to_dict(self):
        return asdict(self)


class HIAQ24Phase:
    def __init__(self, *, binary_path=None, encoded_path=None, table_path=None,
                 profile_path=None):
        if platform.system() != "Linux" or platform.machine() not in ("x86_64", "AMD64"):
            raise OSError("retained phase image requires Linux x86-64")
        if binary_path is not None and encoded_path is not None:
            raise ValueError("choose binary_path or encoded_path")
        source = Path(__file__).parent / "hia_phase"
        root = Path(__file__).resolve().parents[3]
        raw_profile = (Path(profile_path) if profile_path else source / "profile.json").read_bytes()
        if hashlib.sha256(raw_profile).hexdigest() != PROFILE_SHA256:
            raise ValueError("native phase profile identity differs")
        self.profile = json.loads(raw_profile)
        table_file = Path(table_path) if table_path else source / "field_table.u64le.base64"
        table = base64.b64decode(table_file.read_text().strip(), validate=True)
        if len(table) != self.profile["table_bytes"] or hashlib.sha256(table).hexdigest() != self.profile["table_sha256"]:
            raise ValueError("native phase table identity differs")
        if binary_path is not None:
            image = Path(binary_path).read_bytes()
        else:
            image_file = (Path(encoded_path) if encoded_path else
                          root / "research/hcsn_foundation_20261227/hia_phase/phase_step.so.base64")
            image = base64.b64decode(image_file.read_text().strip(), validate=True)
        if hashlib.sha256(image).hexdigest() != NATIVE_SHA256:
            raise ValueError("native phase image identity differs")
        self._temporary = tempfile.TemporaryDirectory(prefix="hcsn-hia-phase-")
        image_path = Path(self._temporary.name) / "phase_step.so"
        image_path.write_bytes(image)
        self._library = ctypes.CDLL(str(image_path))
        self._native = self._library.phase_step
        self._native.argtypes = [ctypes.c_void_p, ctypes.c_size_t,
                                 ctypes.c_void_p, ctypes.c_size_t,
                                 ctypes.c_int64, ctypes.c_int64]
        # The borrowed-buffer entry uses packed u32 result / ABI status.
        # This Core function returns zero; any nonzero packed word is rejected.
        self._native.restype = ctypes.c_uint64
        self._table = ctypes.create_string_buffer(table, len(table))
        self.native_calls = 0

    @property
    def boundary_box(self):
        return (self.profile["boundary_low_q24"] / Q24,
                self.profile["boundary_high_q24"] / Q24)

    def initial_state(self):
        b = (self.profile["boundary_low_q24"] + self.profile["boundary_high_q24"]) // 2
        return PhaseState(0.0, 0.0, b / Q24)

    @staticmethod
    def _integer(value):
        if isinstance(value, bool):
            raise TypeError("Q24 state and controls require integers")
        return operator.index(value)

    def step_words(self, state_words, drive_q24, target_boundary_q24):
        if len(state_words) not in (3, 8):
            raise ValueError("three state words or eight output words required")
        x, v, b = (self._integer(value) for value in state_words[:3])
        drive, target = self._integer(drive_q24), self._integer(target_boundary_q24)
        lo, hi = self.profile["boundary_low_q24"], self.profile["boundary_high_q24"]
        if not (-32 * Q24 <= x <= 32 * Q24 and -32 * Q24 <= v <= 32 * Q24):
            raise ValueError("native phase state exceeds declared +/-32 domain")
        if not lo <= b <= hi or not lo <= target <= hi:
            raise ValueError("native phase requires an admissible physical boundary")
        if not -8 * Q24 <= drive <= 8 * Q24:
            raise ValueError("native phase drive exceeds declared +/-8 domain")
        # Conservative arithmetic admission leaves room for the next root.
        # It is a domain bound, not a field evaluation or a phase solver.
        # This prevents knowingly entering the native abort path at the box edge.
        extent = abs(x) + (abs(v) + 7) // 8 + (abs(drive) + 7) // 8 + Q24
        if extent > 32 * Q24:
            raise ValueError("state/control combination lacks conservative next-state room")
        before = struct.pack("<8q", x, v, b, 0, 0, 0, 0, 0)
        state = ctypes.create_string_buffer(before, len(before))
        status = int(self._native(self._table, self.profile["table_bytes"],
                                  state, len(before), drive, target))
        self.native_calls += 1
        if status != 0:
            raise ArithmeticError(f"native phase returned nonzero packed status {status}")
        result = struct.unpack("<8q", state.raw)
        if (result[7] != self.profile["iterations"] or abs(result[6]) > 32
                or result[3] != result[0] - result[2]
                or not (0 <= result[4] <= Q24 and 0 <= result[5] <= Q24)):
            raise ArithmeticError("native typed output invariant failed")
        return result

    def step(self, state, drive, target_boundary):
        before = state.as_tuple() if hasattr(state, "as_tuple") else tuple(state)
        if len(before) != 3:
            raise ValueError("x/v/b state required")
        values = tuple(map(float, (*before, drive, target_boundary)))
        if not all(map(math.isfinite, values)):
            raise ValueError("finite state and controls required")
        x, v, b, u, target = (round(value * Q24) for value in values)
        words = self.step_words((x, v, b), u, target)
        return PhaseOutput(PhaseState(*(value / Q24 for value in words[:3])),
                           words[3] / Q24, words[4] / Q24, words[5] / Q24,
                           words[6] / Q24, words[7], words)

    def target_from_logit(self, boundary_logit):
        """Explicit caller-side preprocessing; never part of phase_step."""
        value = float(boundary_logit)
        if not math.isfinite(value):
            raise ValueError("finite boundary logit required")
        probability = (1 / (1 + math.exp(-value)) if value >= 0 else
                       math.exp(value) / (1 + math.exp(value)))
        lo, hi = self.boundary_box
        return lo + (hi - lo) * probability

    def describe(self):
        return {"profile": "bounded Q24 moving implicit phase, 129x15 physical table",
                "native_sha256": NATIVE_SHA256, "profile_sha256": PROFILE_SHA256,
                "table_sha256": self.profile["table_sha256"],
                "native_calls": self.native_calls,
                "native_numerical_scope": ["boundary relaxation", "Call/Risk table interpolation",
                                           "32 implicit bisections", "recovery update", "typed outputs"],
                "python_scope": ["input quantization", "buffers and FFI", "optional explicit sigmoid preprocessing"],
                "wrapper_domain_bound": "abs(x)+ceil(abs(v)/8)+ceil(abs(drive)/8)+2**24 <= 32*2**24 in integer words",
                "reset_semantics": self.profile["reset_semantics"],
                "independent_native_refinement_proved": False,
                "canonical_model_changed": False, "runtime_slot_changed": False}
