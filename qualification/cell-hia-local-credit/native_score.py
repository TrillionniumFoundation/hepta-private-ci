"""Borrowed-byte ABI for the native Q24 Bernoulli logit-score kernel."""

import ctypes
from fractions import Fraction
import hashlib
from pathlib import Path
import platform
import struct

Q, H, MAX_BYTES = 1 << 24, 8 << 24, 4160
MAGIC = int.from_bytes(b"HBSQ24V1", "little")
COMPILER_COMMIT = "1f42d962952a9ab76ac9d09be453d074e587b7fb"


def sha(payload):
    return hashlib.sha256(payload).hexdigest()


def frame(features, probability, action):
    return struct.pack("<8Q", MAGIC, 1, len(features), probability, action, 0, 111, 222) + b"".join(
        struct.pack("<2q", value, 0x1234567890ABCDEF) for value in features)


def reference(raw):
    """Exact rational arithmetic oracle, including impossible observed actions."""
    if not 64 <= len(raw) <= MAX_BYTES:
        return None
    tag, version, width, probability, action, reserved, _, _ = struct.unpack_from("<8Q", raw)
    if (tag != MAGIC or version != 1 or not 1 <= width <= 256 or probability > Q
            or action > 1 or reserved or len(raw) != 64 + 16 * width):
        return None
    sampled = probability if action else Q - probability
    if not sampled:
        return None
    features = [struct.unpack_from("<q", raw, 64 + 16 * i)[0] for i in range(width)]
    if any(abs(value) > H for value in features):
        return None
    scores = [round(Fraction((action * Q - probability) * value, Q)) for value in features]
    output = bytearray(raw)
    struct.pack_into("<2Q", output, 48, sum(abs(value) for value in scores), sampled)
    for i, value in enumerate(scores):
        struct.pack_into("<q", output, 72 + 16 * i, value)
    return bytes(output)


class NativeScore:
    """Load caller-selected verified bytes; this class grants no adoption authority."""

    def __init__(self, path, *, artifact_sha256, source_sha256, core_sha256):
        path = Path(path).resolve()
        if platform.system() != "Linux" or platform.machine() != "x86_64":
            raise ValueError("Linux x86-64 native artifact required")
        if sha(path.read_bytes()) != artifact_sha256:
            raise ValueError("native score artifact identity differs")
        self.library = ctypes.CDLL(str(path))
        self.function = self.library.cell_logit_score
        self.function.argtypes, self.function.restype = [ctypes.c_void_p, ctypes.c_uint64], ctypes.c_uint64
        self.native_calls = 0
        self.identity = {"schema": "hepta.cell.logit-score-native.v1", "artifact_sha256": artifact_sha256,
                         "source_sha256": source_sha256, "core_sha256": core_sha256,
                         "compiler_commit": COMPILER_COMMIT, "abi": "HBSQ24V1"}

    def invoke(self, raw):
        owned = ctypes.create_string_buffer(b"A" + raw + b"Z")
        self.native_calls += 1
        status = self.function(ctypes.addressof(owned) + 1, len(raw))
        if owned.raw[:1] != b"A" or owned.raw[-2:-1] != b"Z":
            raise ValueError("native score changed a canary")
        return int(status), owned.raw[1:1 + len(raw)]

    def score(self, features, probability, action):
        raw = frame(features, probability, action)
        status, output = self.invoke(raw)
        if status:
            if output != raw:
                raise ValueError("native refusal changed frame")
            raise ValueError("native score refused: " + str(status))
        values = [struct.unpack_from("<q", output, 72 + 16 * i)[0] for i in range(len(features))]
        norm, sampled = struct.unpack_from("<2Q", output, 48)
        return {"scores": values, "l1_norm": norm, "sampled_probability_q24": sampled,
                "input_sha256": sha(raw), "output_sha256": sha(output), "native_identity": self.identity}
