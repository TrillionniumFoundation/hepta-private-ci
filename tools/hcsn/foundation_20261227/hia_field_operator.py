"""Optional HIA-native Q24 interpolation of the real HCSN Call/Risk fields.

Only the normalized interpolation kernel is native HIA. Table construction,
coordinates and the implicit HCSN phase solver remain hosted Python/NumPy.
This module never substitutes approximate fields into HCSNCell implicitly.
"""

import base64
import ctypes
import hashlib
import math
import operator
from pathlib import Path
import platform
import tempfile

import numpy as np

try:
    from .hcsn_adapter import AnalyticHCSNBank
except ImportError:
    from hcsn_adapter import AnalyticHCSNBank


Q24 = 1 << 24
NATIVE_SHA256 = "1e2641a032a2dab4b0ddd262bcbce80ff1c9c512a15b4213c423792538a12536"


class HIAQ24Lerp:
    """Load the exact tested local artifact, without changing any runtime slot.

    Integer inputs are normalized unsigned Q24 values in [0, 2**24]. The
    native result is floor((a*(2**24-t)+b*t)/2**24). The wrapper rejects bad
    values before entering a kernel whose native trap behavior is abort.
    """

    def __init__(self, binary_path=None, *, encoded_path=None):
        if platform.system() != "Linux" or platform.machine() not in ("x86_64", "AMD64"):
            raise OSError("this retained HIA artifact requires Linux x86-64")
        self._temporary = None
        if binary_path is not None and encoded_path is not None:
            raise ValueError("choose either binary_path or encoded_path")
        if binary_path is None:
            source = (Path(encoded_path) if encoded_path is not None else
                      Path(__file__).resolve().parents[3] /
                      "research/hcsn_foundation_20261227/hia/q24_lerp.so.base64")
            data = base64.b64decode(source.read_text().strip(), validate=True)
        else:
            data = Path(binary_path).read_bytes()
        actual = hashlib.sha256(data).hexdigest()
        if actual != NATIVE_SHA256:
            raise ValueError("HIA interpolation artifact identity differs")
        # Load a private copy of the exact checked bytes; caller path mutation
        # cannot exchange the file between the digest and the loader.
        self._temporary = tempfile.TemporaryDirectory(prefix="hcsn-hia-q24-")
        private = Path(self._temporary.name) / "q24_lerp.so"
        private.write_bytes(data)
        self._library = ctypes.CDLL(str(private))
        self._function = self._library.q24_lerp
        self._function.argtypes = [ctypes.c_uint64] * 3
        self._function.restype = ctypes.c_uint64
        self.native_calls = 0

    def __call__(self, a, b, t):
        values = []
        for raw in (a, b, t):
            if isinstance(raw, (bool, np.bool_)):
                raise TypeError("Q24 values must be integers, not bool")
            value = operator.index(raw)
            if not 0 <= value <= Q24:
                raise ValueError("normalized Q24 input outside [0, 2**24]")
            values.append(value)
        result = int(self._function(*values))
        self.native_calls += 1
        return result

    def describe(self):
        return {"backend": "HIA direct x86-64 shared ELF via ctypes",
                "sha256": NATIVE_SHA256, "native_calls": self.native_calls,
                "scope": "normalized Q24 interpolation only",
                "independent_native_refinement_proved": False,
                "runtime_slot_changed": False}


class HIAFieldTable:
    """Explicit approximate Call/Risk field oracle with native interpolation.

    Uniform grid in physical b and normalized x distance (x-b)/(H-b).
    The original scalar field's exterior clamp is respected. This is an opt-in
    oracle; errors against the analytic oracle must be measured for its use.
    """

    def __init__(self, bank=None, *, position_points=257, boundary_points=65,
                 native=None):
        for count in (position_points, boundary_points):
            if isinstance(count, bool) or not isinstance(count, int) or not 2 <= count <= 4097:
                raise ValueError("table axes require 2..4097 integer points")
        if position_points * boundary_points > 1_048_576:
            raise ValueError("table exceeds declared cell limit")
        self.bank = AnalyticHCSNBank() if bank is None else bank
        self.native = HIAQ24Lerp() if native is None else native
        self.lo, self.hi = self.bank.operator.phase.boundary_box
        self.upper = self.bank.operator.phase.model.upper
        self.position_points = position_points
        self.boundary_points = boundary_points
        boundary = np.linspace(self.lo, self.hi, boundary_points)
        fraction = np.linspace(0, 1, position_points)
        x = boundary[:, None] + fraction[None, :] * (self.upper - boundary[:, None])
        call, risk = self.bank.channels(x, boundary[:, None])
        fields = np.stack((call, risk), axis=-1)
        tolerance = 4 * np.finfo(np.float64).eps
        if (not np.all(np.isfinite(fields)) or np.any(fields < -tolerance)
                or np.any(fields > 1 + tolerance)):
            raise ArithmeticError("source fields outside normalized Q24 domain")
        self.source_range_roundoff = float(max(0.0, -np.min(fields), np.max(fields) - 1))
        # Explicit bounded quantization: round-to-nearest table entries. Native
        # lerps themselves use floor; no float field is silently called at query.
        self.values = np.rint(np.clip(fields, 0, 1) * Q24).astype(np.uint32)

    def channels(self, x, boundary):
        x, boundary = float(x), float(boundary)
        if not math.isfinite(x) or not math.isfinite(boundary) or not self.lo <= boundary <= self.hi:
            raise ValueError("finite query and admissible physical boundary required")
        p = min(1.0, max(0.0, (x - boundary) / (self.upper - boundary)))
        pcoord = p * (self.position_points - 1)
        bcoord = (boundary - self.lo) / (self.hi - self.lo) * (self.boundary_points - 1)
        pi = min(self.position_points - 2, max(0, int(pcoord)))
        bi = min(self.boundary_points - 2, max(0, int(bcoord)))
        pt = round(min(1.0, max(0.0, pcoord - pi)) * Q24)
        bt = round(min(1.0, max(0.0, bcoord - bi)) * Q24)
        result = []
        for channel in range(2):
            row0 = self.native(self.values[bi, pi, channel], self.values[bi, pi + 1, channel], pt)
            row1 = self.native(self.values[bi + 1, pi, channel], self.values[bi + 1, pi + 1, channel], pt)
            result.append(self.native(row0, row1, bt) / Q24)
        return tuple(result)

    def describe(self):
        return {"position_points": self.position_points,
                "boundary_points": self.boundary_points,
                "table_bytes": self.values.nbytes,
                "source_range_roundoff": self.source_range_roundoff,
                "quantization": "nearest Q24 entries; floor Q24 lerps",
                "source": "actual AnalyticHCSNBank Call/reset-corrected Risk",
                "phase_dynamics_changed": False, "native": self.native.describe()}
