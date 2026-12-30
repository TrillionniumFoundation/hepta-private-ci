"""Independent single-event field reader. Treat upstream files only as data."""
import ast
import base64
from hashlib import sha256
import json
import math
from pathlib import Path
from typing import NamedTuple
import zlib
import numpy as np

REF = json.loads(Path(__file__).with_name("REFERENCE.json").read_bytes())
ROLES = ("point", "traverse", "mark", "write", "focus", "vision", "android")
SCALES = ("0.1B", "0.5B", "1B")
LOW, HIGH = -12288, 4096
ORDER = 32


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def profile(role):
    check(type(role) is str and role in ROLES, "role")
    if role == "android":
        return (1, 100, 100) + (1,)*7 + (3, 1, 1, 92)
    return (1,)*15 + (63, 1, 1)


class Field(NamedTuple):
    gram: np.ndarray
    h: np.ndarray
    b: np.ndarray
    g: np.ndarray
    eps: float


def verify(payloads):
    check(payloads.keys() == REF["sha256"].keys(), "missing source")
    for name, target in REF["sha256"].items():
        check(sha256(payloads[name]).hexdigest() == target, "source identity " + name)
    sidecar = payloads["action_fields.sha256"].decode("ascii").split()
    check(sidecar == [REF["sha256"]["action_fields.json"], "action_fields.json"], "sidecar")
    spec = json.loads(payloads["weights.json"])
    labels = spec["inputs"]
    check(len(labels) == len(set(labels)) == len(spec["mother"]) == 18, "inputs")
    check(tuple(spec["children"]) == ROLES[:-1], "children")
    rows = {k: tuple(s + delta.get(name, 0) for s, name in zip(spec["mother"], labels))
            for k, delta in spec["children"].items()}
    # Parse the one public constant without importing any upstream modules.
    assignments = [node for node in ast.parse(payloads["pixel_policy.py"]).body
                   if isinstance(node, ast.Assign) and len(node.targets) == 1 and
                   isinstance(node.targets[0], ast.Name) and node.targets[0].id == "WEIGHTS"]
    check(len(assignments) == 1 and isinstance(assignments[0].value, ast.Tuple), "android row")
    rows["android"] = ast.literal_eval(assignments[0].value)
    for role, row in rows.items():
        check(len(row) == len(profile(role)) and all(type(x) is int for x in row), "integer row")
    action = json.loads(payloads["action_fields.json"])
    parents = json.loads(payloads["physical_ui_results.json"])["scales"]
    check(action["profile"] == "hepta.research.act-isometry-single-event.v1" and
          tuple(action["roles"]) == ROLES and set(action["fields"]) == set(SCALES), "profile")
    out = {}
    for scale in SCALES:
        source, blob = parents[scale], action["fields"][scale]
        check((source["template_sha256"], source["act0_f32_sha256"]) ==
              (blob["trunk"], blob["heads"]), "declared parent pointers")
        check((blob["dtype"], blob["scalars"], blob["bytes"]) == ("<f8", 1263, 10104), "size")
        dec = zlib.decompressobj()
        raw = dec.decompress(base64.b64decode(blob["packed"], validate=True), 10105)
        check(dec.eof and not dec.unused_data and not dec.unconsumed_tail and len(raw) == 10104
              and sha256(raw).hexdigest() == blob["sha256"], "field identity")
        a = np.frombuffer(raw, dtype="<f8")
        mat = a[:1024].reshape(32, 32)
        check(np.isfinite(a).all() and a[-1] > 0 and np.array_equal(mat, mat.T), "Gram symmetry")
        out[scale] = Field(mat, a[1024:1248].reshape(7, 32), a[1248:1255], a[1255:-1], float(a[-1]))
    return rows, out, json.loads(payloads["compact_check_results.json"])["check"]


def source_files(path):
    root = Path(path)
    if (root / REF["directory"]).is_dir():
        root /= REF["directory"]
    return {name: (root/name).read_bytes() for name in REF["sha256"]}


def encode(role, rows):
    caps = profile(role)
    check(type(rows) in (list, tuple) and len(rows) > 0, "nonempty batch")
    for row in rows:
        check(type(row) in (list, tuple) and len(row) == len(caps), "width")
        check(all(type(x) is int and 0 <= x <= cap for x, cap in zip(row, caps)), "feature")
    z = np.zeros((len(rows), 32), dtype=np.float64)
    z[:, :len(caps)] = np.asarray(rows, dtype=np.float64)/(5*np.array(caps))
    z[:, -1] = np.sqrt(1.0 - (z*z).sum(axis=1))
    return z.astype(np.float32).astype(np.float64)


def series(t, shift, cn):
    """Horner for sum(t**j / (j+shift)!) with shift 0 or 1."""
    s = cn(1, math.factorial(ORDER+shift))
    for j in reversed(range(ORDER)):
        s = s*t + cn(1, math.factorial(j+shift))
    return s.with_tail(t) if hasattr(t, "with_tail") else s


def response(d, cn=lambda p, q: p/q, observe=None):
    """B(d)-3/8 on the certified compact interval. Same DAG as the proof."""
    t = cn(33, 40) - d
    z = series(-t, 0, cn)
    z2 = z*z
    dz = 1 - z
    c = dz*dz*(cn(469, 2474)*(2+z) + cn(2944, 11133)*(3+2*z+z2))
    c = c + cn(640, 3711)*(t*z2*z2-dz)
    p = (1+3*t)*z2*z
    h = (cn(5, 8)+cn(1, 2)*t)*z2
    delta = cn(21, 40)
    equilibrium = cn(1, 2)/(cn(1, 2)+h)
    steady = (3*c + 9*p + 4*equilibrium*h)/16
    slow = series(cn(-63, 160), 0, cn)
    v = (cn(1, 4)-h)*delta
    ratio = series(v, 1, cn)
    transfer = cn(3, 16)*h*delta*slow*ratio
    state = slow*cn(1, 2) + (1-slow)*steady + transfer*(cn(1, 2)-equilibrium)
    if observe:
        observe(c, p, h, state)
    return state - cn(3, 8)


class Decode:
    def __init__(self):
        v = 3/10 + (13/327680)*np.arange(LOW, HIGH+1, dtype=np.float64)
        self.table = 3*response(v)
        self.half = (self.table[1:]+self.table[:-1])/2
        self.step = float(np.diff(self.table).min())
        check(self.step > 0, "nonmonotone")
        self.tolerance = self.step*0.45

    def invert(self, signal):
        finite = np.isfinite(signal)
        idx = np.searchsorted(self.half, signal)
        residual = np.abs(signal - self.table[idx])
        return idx+LOW, residual, finite & (residual < self.tolerance)

    def measure(self, field, k, x):
        denom = np.sqrt(((x @ field.gram)*x).sum(axis=1) + field.eps)
        drive = (x @ field.h[k])/denom + field.b[k]
        valid = (drive >= -0.20) & (drive <= 0.50)
        y = np.full_like(drive, np.nan)
        y[valid] = field.g[k]*response(drive[valid])
        scores, dist, ok = self.invert(y)
        return scores, dist, ok, valid, y

    def predict(self, field, role, rows):
        x = encode(role, rows)
        score, _, ok, _, _ = self.measure(field, ROLES.index(role), x)
        check(ok.all(), "unresolved readout")
        return score
