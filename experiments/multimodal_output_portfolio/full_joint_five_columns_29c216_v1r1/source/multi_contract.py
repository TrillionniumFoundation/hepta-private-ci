"""Five fixed gradient columns; metadata validation never grants scientific access."""
import hashlib
import math
import re
import numpy as np
from h2_calls import keep, call
from natural400_common import checked, owned

COLUMNS = ("J", "H_T", "H_I", "H_A", "H_V")
MODES = ("boundary", "active", "age", "escape")
SHAPES = ((64, 257), (3072,), (16000,), (12288,))
STATE_SHAPES = ((1, 8), (1, 8, 40), (1, 8, 8), (1, 8))
TERMINALS = (("static", 15),) + tuple(("paid", m, s)
    for m in range(4) for s in (-1, 1))
R1_MANIFEST = "a293a7dc5233ed8d21eb196d7de9b07366ed5496bf2db4ea1b9c602701f055e4"
SCHEMA = "ndu.full-joint-five-columns.source.v1"


def sha(value, label):
    if (type(value) is not str or value == "0"*64
            or re.fullmatch(r"[0-9a-f]{64}", value) is None):
        raise ValueError(label + ": complete SHA256")
    return value


def scalar(value, label, bound=2.0**20):
    if type(value) not in (float, int) or not math.isfinite(value) or abs(value) > bound:
        raise ValueError(label + ": finite bounded scalar")
    return float(value)


def bars(values, shapes, label):
    if type(values) is not tuple or len(values) != len(shapes):
        raise ValueError(label + ": full fixed tuple")
    out = []
    for value, shape in zip(values, shapes):
        checked(value, shape, label)
        if np.max(np.abs(value), initial=0.0) > 2.0**20:
            raise ValueError(label + ": seed bound")
        out.append(owned(value))
    return tuple(out)


def boundary_seed(value, forward_identity):
    if type(value) is not dict or set(value) != {
            "forward_identity", "definition_identity", "output", "raw", "state"}:
        raise ValueError("Explicit output/raw/physical boundary seed")
    if value["forward_identity"] != forward_identity:
        raise ValueError("Seed belongs to another forward")
    sha(value["definition_identity"], "seed definition")
    if type(value["state"]) is not dict or set(value["state"]) != set(MODES):
        raise ValueError("All physical-state cotangents")
    return dict(value, output=bars(value["output"], SHAPES, "fresh output bar"),
        raw=bars(value["raw"], SHAPES, "already-raw bar"),
        state=dict(zip(MODES, bars(tuple(value["state"][k] for k in MODES),
                                  STATE_SHAPES, "physical bar"))))


def array_sha(a):
    """Lossless word/shape identity; not a numerical admission."""
    if type(a) is not np.ndarray:
        raise TypeError("Array word identity")
    h = hashlib.sha256()
    h.update(repr((a.dtype.str, a.shape)).encode("ascii"))
    h.update(a.tobytes(order="C"))
    return h.hexdigest()


def manifest_guard(source_root):
    """Read-only full R1 recheck; bootstrap verifies it before candidate imports."""
    from pathlib import Path
    import json
    root = Path(source_root)
    raw = (root / "SOURCE_MANIFEST.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != R1_MANIFEST:
        raise ValueError("Exact published Joint R1 source")
    manifest = json.loads(raw)
    for name, expected in manifest["files"].items():
        parts = Path(name).parts
        if Path(name).is_absolute() or ".." in parts:
            raise ValueError("Relative inherited member")
        value = (root / name).read_bytes()
        if len(value) != expected["bytes"] or hashlib.sha256(value).hexdigest() != expected["sha256"]:
            raise ValueError("Inherited source differs: " + name)
    return {"source_manifest_sha256": R1_MANIFEST,
            "payload_members": len(manifest["files"]), "candidate_calls": 0}


def failure(retain, label, exc, prefix):
    try:
        keep(retain, label, dict(prefix, error={"type": type(exc).__name__,
                                              "message": str(exc)}))
    except BaseException as secondary:
        exc.add_note("Failure retention also failed: " + repr(secondary))


def acknowledged(retain):
    """Adapt legacy direct retain calls to the same strict durable ACK contract."""
    if not callable(retain):
        raise TypeError("Complete raw-return sink")
    def wrapped(label, value):
        return keep(retain, label, value)
    return wrapped
