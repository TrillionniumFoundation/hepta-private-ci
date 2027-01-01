"""Frozen fixtures and call adapters for one separate Gaussian R2 qualification."""
import ctypes
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path
import struct

FRAME_BYTES = 17584
MODEL_BYTES = 1712
CONTROL_BYTES = 128
ENTRIES = 2178
GENERATION = (1 << 63) + 19
SHAPES = ((1, 1, 1, 1), (2, 1, 1, 3), (2, 2, 2, 2))
PAIRS = (
    ("RULE_uniform_upper_n33.json", "RULE_uniform_lower_n33.json"),
    ("RULE_p21_upper_n33.json", "RULE_h13_lower_n33.json"),
    ("RULE_symmetric22_upper_n33.json", "RULE_symmetric22_lower_n33.json"),
)
SOURCE_SHA = "a43572787cc9d2d1830befbf4603941106e6ce673c6b0947a40eaa91d711a510"
CORE_SHA = "d71b8c398542838e644249282be1e51c214ea1b2d39def5912d8b59351458e44"
ARTIFACT_SHA = "ae8bb3b9e9fb3597aeb64a5063799e50e4d8ca1f030a19a0b942422d9d81d7c1"
EXPORTS = (("gp_seed", FRAME_BYTES), ("gp_step", FRAME_BYTES))


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write_new(path, raw):
    if not isinstance(raw, bytes):
        raw = json.dumps(raw, sort_keys=True, indent=2, allow_nan=False).encode() + b"\n"
    with Path(path).open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return {"bytes": len(raw), "sha256": sha(raw)}


def control(model, state=None, observation=2):
    raw = bytearray(CONTROL_BYTES)
    raw[:8] = b"GPOBSR00"
    cursor = 0 if state is None else struct.unpack_from("<Q", state, 16)[0]
    sequence = 0 if state is None else struct.unpack_from("<Q", state, 80)[0]
    struct.pack_into("<5Q", raw, 8, 1, cursor, observation, GENERATION, sequence)
    raw[48:80] = model[32:64]
    if state is not None:
        raw[80:112] = hashlib.sha256(state).digest()
    return bytes(raw)


def marker_output():
    raw = bytearray([0xA5]) * FRAME_BYTES
    struct.pack_into("<Q", raw, 120, 1)
    return bytes(raw)


def change_word(raw, offset, value):
    result = bytearray(raw)
    struct.pack_into("<Q", result, offset, value)
    return bytes(result)


def frame_values(raw):
    require(len(raw) == FRAME_BYTES, "complete output frame required")
    return struct.unpack_from("<2178d", raw, 160)


def validate_frame(raw, model, previous, cursor, history):
    require(raw[:8] == b"GPSTATR0", "state tag differs")
    require(struct.unpack_from("<3Q", raw, 8) == (1, cursor, 64), "state ABI/cursor/horizon differs")
    require(raw[32:64] == model[32:64], "model identity differs")
    require(struct.unpack_from("<3Q", raw, 64) == (history, GENERATION, cursor),
            "history/generation/sequence differs")
    require(raw[88:120] == (bytes(32) if previous is None else hashlib.sha256(previous).digest()),
            "input-state complete digest differs")
    require(struct.unpack_from("<Q", raw, 120)[0] == 1 and raw[152:160] == bytes(8),
            "commit marker or reserved word differs")
    evidence, forecast, initial_sum = struct.unpack_from("<3d", raw, 128)
    require(all(math.isfinite(x) and x > 0 for x in (evidence, forecast, initial_sum)),
            "positive finite metadata required")
    require(evidence <= 1 + 2.0 ** -38 and forecast <= 1 + 2.0 ** -38,
            "metadata numerical envelope differs")
    if previous is None:
        require((evidence, forecast) == (1.0, 0.5), "genesis evidence/forecast differs")
    else:
        require(raw[144:152] == previous[144:152], "initial weight sum changed")
    values = frame_values(raw)
    lower = 2.0 ** (-64 - 14 * cursor)
    require(all(math.isfinite(x) and lower <= x <= 1 for x in values), "mass domain differs")
    require(abs(math.fsum(values) - 1.0) <= 2.0 ** -40, "mass normalization envelope differs")
    return values, evidence, forecast


class NativeCalls:
    """Use the fixed explicit pointer/length ABI with live disjoint allocations."""
    def __init__(self, artifact):
        require(sha(Path(artifact).read_bytes()) == ARTIFACT_SHA, "compiled ELF identity differs")
        self.library = ctypes.CDLL(str(artifact), mode=os.RTLD_LOCAL | os.RTLD_NOW)
        self.calls = 0
        self.last_observation = None
        self.by_function = {"gp_seed": 0, "gp_step": 0}
        for name, count in (("gp_seed", 3), ("gp_step", 4)):
            function = getattr(self.library, name)
            function.argtypes = [item for _ in range(count) for item in (ctypes.c_void_p, ctypes.c_uint64)]
            function.restype = ctypes.c_uint64

    def invoke(self, function, snapshots, *, alias_output=False):
        prefix, suffix = bytes([0x39]) * 32, bytes([0xC7]) * 32
        buffers = [ctypes.create_string_buffer(prefix + raw + suffix, len(raw) + 64) for raw in snapshots]
        addresses = [ctypes.addressof(buf) + 32 for buf in buffers]
        if alias_output:
            require(function == "gp_seed" and len(snapshots[0]) >= FRAME_BYTES,
                    "alias probe needs one live complete backing allocation")
            addresses[-1] = addresses[0]
        arguments = []
        for index, (address, raw) in enumerate(zip(addresses, snapshots)):
            size = MODEL_BYTES if alias_output and index == 0 else len(raw)
            arguments.extend((ctypes.c_void_p(address), size))
        self.calls += 1
        self.by_function[function] += 1
        packed = int(getattr(self.library, function)(*arguments))
        whole_buffers = tuple(bytes(buf) for buf in buffers)
        self.last_observation = {"function": function, "abi": packed >> 32,
                                 "core": packed & 0xFFFFFFFF, "inputs": tuple(snapshots),
                                 "guarded_allocations": whole_buffers}
        observed = []
        for index, (raw, whole) in enumerate(zip(snapshots, whole_buffers)):
            require(whole[:32] == prefix and whole[-32:] == suffix, "native red-zone corruption")
            data = whole[32:-32]
            if index < len(snapshots) - 1:
                require(data == raw, "native modified a read-only argument")
            observed.append(data)
        return packed >> 32, packed & 0xFFFFFFFF, tuple(observed)


def exact_error(actual, pair, relative=False):
    target = Fraction(int(pair[0]), int(pair[1]))
    delta = abs(Fraction.from_float(actual) - target)
    if relative:
        require(target != 0, "relative comparison needs nonzero target")
        delta /= abs(target)
        limit = Fraction(1, 50_000_000_000)
    else:
        limit = Fraction(1, 500_000_000_000)
    return float(delta), delta <= limit
