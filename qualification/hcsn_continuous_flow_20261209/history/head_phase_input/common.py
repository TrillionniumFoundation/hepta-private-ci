"""File formats, exact calibration rounding and actual-native head evaluation."""
from fractions import Fraction
from pathlib import Path
import hashlib
import json
import math
import os
import struct
import subprocess
import time
import numpy as np

MODEL_SHA = "2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74"
ARCHIVE_SHA = "1e02bea023613c2b11c9492f6f34caf975420455934f3527d270cee9a1f03b64"
TEST_INPUT_SHA = "6d1a47dcee9ee65376e3b46b621250de4ea71ae548405531311ab67ee82eca81"
TEST_LABEL_SHA = "d7e93d40cd885e86e38e52c18499fb2395f5eb870f49e91b56ab48a0e73c6bb1"
DTYPE = np.dtype([("raw", "u1", (16,)), ("spike", "<u2"),
                  ("h", "<f4", (48,)), ("q", "<f4", (48,)),
                  ("parent", "<f4", (10,))], align=False)
assert DTYPE.itemsize == 442


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def pin(path):
    raw = Path(path).read_bytes()
    return {"path": str(path), "bytes": len(raw), "sha256": digest(raw)}


def create(path, raw):
    path = Path(path)
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    fd = os.open(path.parent, os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def save(path, obj):
    create(path, (json.dumps(obj, indent=2, sort_keys=True, allow_nan=False) + "\n").encode())


def read_features(path, expected_rows):
    raw = Path(path).read_bytes()
    assert raw[:8] == b"HCPHQF01"
    n, = struct.unpack_from("<I", raw, 8)
    assert n == expected_rows and len(raw) == 12 + 442 * n
    arr = np.frombuffer(raw, dtype=DTYPE, offset=12).copy()
    for key in ("h", "q", "parent"):
        assert np.isfinite(arr[key]).all()
    assert (arr["raw"] <= 100).all()
    return arr


def head_bytes(weights, bias):
    weights = np.asarray(weights, dtype="<f4", order="C")
    bias = np.asarray(bias, dtype="<f4", order="C")
    assert weights.shape in ((10, 48), (10, 96)) and bias.shape == (10,)
    assert np.isfinite(weights).all() and np.isfinite(bias).all()
    return b"HCPHEAD1" + struct.pack("<I", weights.shape[1]) + weights.tobytes() + bias.tobytes()


def parent_parameters(model):
    raw = Path(model).read_bytes()
    assert len(raw) == 10664 and digest(raw) == MODEL_SHA
    values = np.frombuffer(raw, dtype="<f4", offset=8)
    return values[2174:2654].copy().reshape(10, 48), values[2654:2664].copy()


def head_parameters(raw):
    assert raw[:8] == b"HCPHEAD1"
    dim, = struct.unpack_from("<I", raw, 8)
    assert dim in (48, 96) and len(raw) == 12 + 4 * (10 * dim + 10)
    values = np.frombuffer(raw, dtype="<f4", offset=12).copy()
    assert np.isfinite(values).all()
    return values[:10 * dim].reshape(10, dim), values[10 * dim:]


def read_logits(path, n):
    raw = Path(path).read_bytes()
    assert raw[:8] == b"HCPLOG01" and struct.unpack_from("<I", raw, 8)[0] == n
    assert len(raw) == 12 + n * 40
    arr = np.frombuffer(raw, dtype="<f4", offset=12).reshape(n, 10).copy()
    assert np.isfinite(arr).all()
    return arr


def native(binary, mode, inputs, head, output, n, expected_binary_sha):
    start = time.monotonic()
    before = pin(binary)
    assert before["sha256"] == expected_binary_sha
    result = subprocess.run([str(binary), mode, str(inputs), str(head), str(output)],
                            capture_output=True, timeout=180, check=False)
    record = {"returncode": result.returncode, "wall_seconds": time.monotonic() - start,
              "stdout": result.stdout.decode("utf-8", "replace"),
              "stderr": result.stderr.decode("utf-8", "replace"),
              "binary": pin(binary), "input": pin(inputs), "head": pin(head)}
    assert record["binary"]["sha256"] == expected_binary_sha
    save(str(output) + ".receipt.json", record)
    assert result.returncode == 0, record
    record["native"] = json.loads(record["stdout"])
    return read_logits(output, n), record


def metrics(logits, labels):
    x = np.asarray(logits, dtype=np.float64)
    y = np.asarray(labels, dtype=np.int64)
    assert x.shape == (len(y), 10) and np.isfinite(x).all()
    shifted = x - x.max(axis=1, keepdims=True)
    exp = np.exp(shifted)
    p = exp / exp.sum(axis=1, keepdims=True)
    nll = np.log(exp.sum(axis=1)) - shifted[np.arange(len(y)), y]
    brier = np.square(p).sum(axis=1) - 2 * p[np.arange(len(y)), y] + 1
    predicted = np.argmax(x, axis=1)
    conf = np.zeros((10, 10), dtype=np.int64)
    np.add.at(conf, (y, predicted), 1)
    return {"rows": len(y), "nll": float(nll.mean()), "brier": float(brier.mean()),
            "correct": int(np.equal(predicted, y).sum()),
            "accuracy": float(np.equal(predicted, y).mean()),
            "confusion": conf.tolist(), "prediction_counts": np.bincount(predicted, minlength=10).tolist(),
            "max_abs_logit": float(np.abs(x).max()), "ties": int((np.equal(x, x.max(axis=1, keepdims=True)).sum(axis=1) > 1).sum())}


def rounded_product_bits(alpha, bits):
    """Exact product of represented F64 positive alpha and F32, one RNE."""
    assert math.isfinite(alpha) and alpha > 0
    assert (bits >> 23) & 255 != 255
    if bits & 0x7fffffff == 0:
        return bits
    value, = struct.unpack("<f", struct.pack("<I", bits))
    exact = Fraction.from_float(alpha) * Fraction.from_float(abs(value))
    numerator, denominator = exact.numerator, exact.denominator
    exponent = numerator.bit_length() - denominator.bit_length()
    if exponent >= 0:
        if numerator < denominator << exponent:
            exponent -= 1
    elif numerator << -exponent < denominator:
        exponent -= 1
    shift = 149 if exponent < -126 else 23 - exponent
    if shift >= 0:
        numerator <<= shift
    else:
        denominator <<= -shift
    quotient, remainder = divmod(numerator, denominator)
    if 2 * remainder > denominator or (2 * remainder == denominator and quotient % 2):
        quotient += 1
    sign = bits & 0x80000000
    if exponent < -126:
        assert quotient <= 1 << 23
        return sign | quotient
    if quotient == 1 << 24:
        exponent += 1
        quotient >>= 1
    if exponent > 127:
        raise OverflowError("calibrated F32 product overflow")
    assert 1 << 23 <= quotient < 1 << 24
    return sign | ((exponent + 127) << 23) | (quotient - (1 << 23))


def calibrated_head(raw, alpha):
    weights, bias = head_parameters(raw)
    combined = np.concatenate((weights.ravel(), bias)).astype("<f4")
    bits = combined.view("<u4")
    result = np.array([rounded_product_bits(alpha, int(b)) for b in bits], dtype="<u4").view("<f4")
    return head_bytes(result[:weights.size].reshape(weights.shape), result[weights.size:])


def calibrate(logits, labels):
    start = time.monotonic()
    x = np.asarray(logits, dtype=np.float64)
    y = np.asarray(labels, dtype=np.int64)
    calls = 0
    log_lower, log_upper = math.log(0.01), math.log(100)

    def alpha_at(log_alpha):
        if log_alpha <= log_lower:
            return 0.01
        if log_alpha >= log_upper:
            return 100.0
        return min(100.0, max(0.01, math.exp(log_alpha)))

    def objective(log_alpha):
        nonlocal calls
        calls += 1
        values = alpha_at(log_alpha) * x
        shifted = values - values.max(axis=1, keepdims=True)
        return float((np.log(np.exp(shifted).sum(axis=1)) - shifted[np.arange(len(y)), y]).mean())

    lower, upper = log_lower, log_upper
    ratio = (math.sqrt(5) - 1) / 2
    left, right = upper - ratio * (upper - lower), lower + ratio * (upper - lower)
    fl, fr = objective(left), objective(right)
    for _ in range(64):
        if fl <= fr:
            upper, right, fr = right, left, fl
            left = upper - ratio * (upper - lower)
            fl = objective(left)
        else:
            lower, left, fl = left, right, fr
            right = lower + ratio * (upper - lower)
            fr = objective(right)
    fixed_lo, fixed_hi = log_lower, log_upper
    choices = [(objective(fixed_lo), fixed_lo), (objective(fixed_hi), fixed_hi), (fl, left), (fr, right)]
    best, log_alpha = min(choices)
    return alpha_at(log_alpha), {"fit_surrogate_nll": best, "evaluations": calls,
                                 "updates": 64, "wall_seconds": time.monotonic() - start}
