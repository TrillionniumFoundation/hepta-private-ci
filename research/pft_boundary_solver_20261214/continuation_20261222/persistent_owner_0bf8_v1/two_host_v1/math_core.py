"""Portable F64 scalar-row kernel and ASCII envelope, using only stdlib."""
import base64
import hashlib
import json
import math
import struct

PREFIX = "PFT2 "
MAX_LINE = 2 * 1024 * 1024


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def matrix_payload(matrix):
    rows, cols = len(matrix), len(matrix[0])
    if any(len(row) != cols for row in matrix):
        raise ValueError("RAGGED_MATRIX")
    flat = [float(x) for row in matrix for x in row]
    if not all(math.isfinite(x) for x in flat):
        raise ValueError("NONFINITE_MATRIX")
    raw = struct.pack("<" + "d" * len(flat), *flat)
    return {"shape": [rows, cols], "f64le": base64.b64encode(raw).decode("ascii"), "sha256": digest(raw)}


def matrix_values(payload):
    rows, cols = payload["shape"]
    if type(rows) is not int or type(cols) is not int or rows < 1 or cols < 1 or rows * cols > 131072:
        raise ValueError("MATRIX_SIZE")
    raw = base64.b64decode(payload["f64le"], validate=True)
    if len(raw) != rows * cols * 8 or digest(raw) != payload["sha256"]:
        raise ValueError("MATRIX_IDENTITY")
    flat = [x[0] for x in struct.iter_unpack("<d", raw)]
    if not all(math.isfinite(x) for x in flat):
        raise ValueError("NONFINITE_MATRIX")
    return [flat[i * cols:(i + 1) * cols] for i in range(rows)]


def encode(value):
    raw = json.dumps(value, separators=(",", ":"), sort_keys=True, allow_nan=False).encode("ascii")
    line = PREFIX + str(len(raw)) + " " + digest(raw) + " " + base64.b64encode(raw).decode("ascii") + "\n"
    if len(line) > MAX_LINE:
        raise ValueError("FRAME_TOO_LARGE")
    return line


def decode(line):
    if not line.startswith(PREFIX) or not line.endswith("\n") or "\r" in line or len(line) > MAX_LINE:
        raise ValueError("BAD_ASCII_FRAME")
    prefix, length, expected, encoded = line[:-1].split(" ")
    if prefix != "PFT2":
        raise ValueError("BAD_PREFIX")
    raw = base64.b64decode(encoded, validate=True)
    if len(raw) != int(length) or digest(raw) != expected:
        raise ValueError("FRAME_IDENTITY")
    return json.loads(raw)


def softmax_log(z):
    maximum = max(z)
    shifted = [v - maximum for v in z]
    exps = [math.exp(v) for v in shifted]
    total = math.fsum(exps)
    return [v / total for v in exps], [v - math.log(total) for v in shifted]


def validate(data, shape):
    classes, dim = shape
    for prefix in ("", "anchor_"):
        phi, base, weights = data[prefix + "phi"], data[prefix + "base"], data[prefix + "weights"]
        if not phi or len(phi) != len(base) or len(phi) != len(weights):
            raise ValueError("ROW_COUNTS")
        for feature, logits, weight in zip(phi, base, weights):
            if len(feature) != dim or len(logits) != classes or weight < 0:
                raise ValueError("ROW_SHAPE_OR_WEIGHT")
            if not all(math.isfinite(x) for x in feature + logits + [weight]):
                raise ValueError("NONFINITE_DATA")
    if len(data["labels"]) != len(data["phi"]) or any(type(x) is not int or not 0 <= x < classes for x in data["labels"]):
        raise ValueError("LABELS")
    if len(data["anchor_probs"]) != len(data["anchor_phi"]):
        raise ValueError("ANCHOR_ROWS")
    for q, logits in zip(data["anchor_probs"], data["anchor_base"]):
        p, _ = softmax_log(logits)
        if len(q) != classes or any(not math.isfinite(x) or x < 0 for x in q) or max(abs(a - b) for a, b in zip(p, q)) > 1e-13:
            raise ValueError("ANCHOR_PARENT")


def evaluate(b, data, mu=0.):
    classes, dim = len(b), len(b[0])
    gradient = [[mu * value for value in row] for row in b]
    loss = mu * math.fsum(value * value for row in b for value in row) / 2
    for prefix in ("", "anchor_"):
        for i, (phi, base, weight) in enumerate(zip(data[prefix + "phi"], data[prefix + "base"], data[prefix + "weights"])):
            logits = [base[c] + math.fsum(b[c][k] * phi[k] for k in range(dim)) for c in range(classes)]
            p, lp = softmax_log(logits)
            if prefix:
                target = data["anchor_probs"][i]
                loss += weight * math.fsum(q * (math.log(q) - logp) for q, logp in zip(target, lp) if q > 0)
            else:
                target = [float(c == data["labels"][i]) for c in range(classes)]
                loss -= weight * lp[data["labels"][i]]
            for c in range(classes):
                scale = weight * (p[c] - target[c])
                for k in range(dim):
                    gradient[c][k] += scale * phi[k]
    if not math.isfinite(loss) or not all(math.isfinite(x) for row in gradient for x in row):
        raise ValueError("NONFINITE_KERNEL")
    return loss, gradient
