"""Exact parameter-only audit for the already frozen FC scaling candidates.

No NumPy, Torch, checkpoint forward, cache, label, task or environment is loaded.
The no-ReLU offset is diagnostic only; the actual circuit has a post-LN ReLU.
"""
from __future__ import annotations

import argparse
import ast
from fractions import Fraction
import hashlib
import io
import json
import math
import os
from pathlib import Path
import resource
import stat
import struct
import sys
import time
import zipfile

INPUTS = {
    "published": (4612300, "ff813b2d2e245706129f855970dcb7317a2a2d2476a9efd32f8be99aa9348bf8"),
    "gauge": (4612300, "c5a6bf071e0227244b049c2a796ea0725c9c3091714cc4fcb82de230f97561ce"),
    "fc": (4235632, "7d62914c2cdad4829c859eaf8a1b268074c6f2f3dd9173021bf1cd950b3c2f86"),
}
NAMES = (
    "obj_emb.weight", "col_emb.weight", "state_emb.weight", "word_emb.weight",
    "instr.weight", "instr.bias", "conv1.weight", "conv1.bias", "film1.weight",
    "film1.bias", "conv2.weight", "conv2.bias", "film2.weight", "film2.bias",
    "fc.weight", "fc.bias", "ln.weight", "ln.bias", "head.weight", "head.bias",
)
TAIL = {"ln.weight": (256,), "ln.bias": (256,), "head.weight": (7, 256), "head.bias": (7,)}
POLICY_SHA = "599385fa07fb1b323be7c35fa45495d6b1ce8ab3bbb4ebc8dcaf910ec94e39ce"
POLICY_BYTES = 21247
MODEL_LINE = "u = F.relu(self.ln(self.fc(z.reshape(n, -1))))"
HEAD_LINE = "return self.head(u)"
START_WALL = time.monotonic()
START_CPU = time.process_time()
OUT_OWNED = False
OUT = None


def guard(condition, message):
    if not condition:
        raise RuntimeError(message)


def deadline():
    guard(time.monotonic() - START_WALL <= 60.0, "static audit wall budget exceeded")
    guard(time.process_time() - START_CPU <= 30.0, "static audit CPU budget exceeded")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read_regular(path, expected_bytes, expected_sha):
    guard(type(expected_bytes) is int and 0 < expected_bytes <= 8 * 1024 * 1024,
          "invalid bounded input size")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        first = os.fstat(fd)
        guard(stat.S_ISREG(first.st_mode) and first.st_nlink == 1, "not single-link regular file")
        guard(first.st_size == expected_bytes, "input size mismatch")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            data = stream.read(expected_bytes + 1)
        last = os.fstat(fd)
        guard((first.st_dev, first.st_ino, first.st_size, first.st_mtime_ns, first.st_ctime_ns)
              == (last.st_dev, last.st_ino, last.st_size, last.st_mtime_ns, last.st_ctime_ns),
              "input changed during bounded read")
    finally:
        os.close(fd)
    guard(len(data) == expected_bytes and sha(data) == expected_sha, "input hash mismatch")
    return data


def put(name, value):
    encoded = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with (OUT / name).open("xb") as stream:
        stream.write(encoded)
        stream.flush()
        os.fsync(stream.fileno())
    return {"bytes": len(encoded), "sha256": sha(encoded)}


def exact_f32(word):
    sign = -1 if word >> 31 else 1
    exponent = (word >> 23) & 255
    fraction = word & 0x7fffff
    guard(exponent != 255, "nonfinite represented F32 tail")
    if exponent == 0:
        numerator, shift = sign * fraction, -149
    else:
        numerator, shift = sign * ((1 << 23) | fraction), exponent - 150
    return Fraction(numerator << shift, 1) if shift >= 0 else Fraction(numerator, 1 << (-shift))


def read_npy(data, shape):
    guard(data[:6] == b"\x93NUMPY", "NPY magic")
    version = tuple(data[6:8])
    guard(version in ((1, 0), (2, 0)), "unsupported NPY version")
    width = 2 if version == (1, 0) else 4
    header_size = int.from_bytes(data[8:8 + width], "little")
    guard(0 < header_size <= 4096, "NPY header bound")
    offset = 8 + width + header_size
    guard(offset <= len(data), "truncated NPY header")
    header = ast.literal_eval(data[8 + width:offset].decode("latin1"))
    guard(type(header) is dict and set(header) == {"descr", "fortran_order", "shape"},
          "unexpected NPY header schema")
    guard(header["descr"] == "<f4" and header["fortran_order"] is False
          and header["shape"] == shape, "NPY dtype/shape/order")
    count = math.prod(shape)
    guard(len(data) == offset + 4 * count, "NPY exact payload length")
    words = struct.unpack("<" + str(count) + "I", data[offset:])
    values = tuple(exact_f32(word) for word in words)
    return {
        "values": values, "words": words, "member_sha256": sha(data),
        "payload_sha256": sha(data[offset:]), "shape": list(shape), "count": count,
    }


def parse_tail(data):
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        infos = archive.infolist()
        guard(len(infos) == len(NAMES), "NPZ member count")
        names = [entry.filename for entry in infos]
        guard(len(names) == len(set(names)) and set(names) == {name + ".npy" for name in NAMES},
              "NPZ member identity")
        guard(sum(entry.file_size for entry in infos) <= 8 * 1024 * 1024,
              "NPZ expanded bytes bound")
        for entry in infos:
            guard(not entry.is_dir() and not entry.flag_bits & 1, "NPZ directory/encryption")
            guard(0 <= entry.file_size <= 5 * 1024 * 1024, "NPZ member bound")
            guard(entry.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED),
                  "NPZ compression")
        guard(archive.testzip() is None, "NPZ member CRC")
        return {name: read_npy(archive.read(name + ".npy"), shape) for name, shape in TAIL.items()}


def fraction_record(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator)}


def summarize(name, tail):
    beta = tail["ln.bias"]["values"]
    head = tail["head.weight"]["values"]
    bias = tail["head.bias"]["values"]
    weight = tuple(head[256 * action:256 * (action + 1)] for action in range(7))
    nonzero_beta = [j for j in range(256) if beta[j] != 0]
    noncommon_columns = [j for j in nonzero_beta
                         if any(weight[action][j] != weight[0][j] for action in range(1, 7))]
    common_bias = all(value == bias[0] for value in bias)
    offsets = tuple(bias[action] + sum((weight[action][j] * beta[j] for j in range(256)), Fraction())
                    for action in range(7))
    pairs = []
    for left in range(7):
        for right in range(left + 1, 7):
            products = tuple((weight[left][j] - weight[right][j]) * beta[j] for j in range(256))
            delta_bias = bias[left] - bias[right]
            lower = delta_bias + sum((min(value, 0) for value in products), Fraction())
            upper = delta_bias + sum((max(value, 0) for value in products), Fraction())
            symmetric = abs(delta_bias) + sum((abs(value) for value in products), Fraction())
            pairs.append({
                "left_action": left, "right_action": right,
                "delta_head_bias": fraction_record(delta_bias),
                "L_left_right": fraction_record(lower), "U_left_right": fraction_record(upper),
                "C_left_right": fraction_record(symmetric),
                "reverse_rule": "L_right_left=-U_left_right; U_right_left=-L_left_right",
            })
    return {
        "checkpoint": name,
        "members": {key: {k: v for k, v in item.items() if k not in ("values", "words")}
                    for key, item in tail.items()},
        "ln_bias_nonzero_values": len(nonzero_beta),
        "ln_bias_negative_zero_words": sum(word == 0x80000000 for word in tail["ln.bias"]["words"]),
        "head_bias_exactly_common": common_bias,
        "head_bias_word_identical": len(set(tail["head.bias"]["words"])) == 1,
        "nonzero_beta_columns_with_action_contrast": noncommon_columns,
        "global_real_action_invariance_sufficient_condition": common_bias and not noncommon_columns,
        "no_relu_offsets_exact": [fraction_record(value) for value in offsets],
        "no_relu_offsets_exactly_common": len(set(offsets)) == 1,
        "no_relu_offset_claim": "diagnostic only; omitting the actual ReLU is not a valid circuit proof",
        "pairwise_real_residual_enclosures": pairs,
    }


def main():
    global OUT, OUT_OWNED
    parser = argparse.ArgumentParser()
    parser.add_argument("--weights-dir", required=True, type=Path)
    parser.add_argument("--policy-source", required=True, type=Path)
    parser.add_argument("--source-sha256", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    OUT = args.output
    OUT.mkdir(parents=False, exist_ok=False)
    OUT_OWNED = True
    source = Path(__file__).read_bytes()
    guard(len(source) <= 64 * 1024 and sha(source) == args.source_sha256, "audit source pin")
    policy = read_regular(args.policy_source, POLICY_BYTES, POLICY_SHA)
    decoded = policy.decode("utf-8")
    guard(MODEL_LINE in decoded and HEAD_LINE in decoded, "pinned actual LN-ReLU-head connection")
    captured = {}
    for name, (size, digest) in INPUTS.items():
        deadline()
        captured[name] = read_regular(args.weights_dir / (name + ".npz"), size, digest)
    with (OUT / "AUDIT_SOURCE.py").open("xb") as stream:
        stream.write(source)
        stream.flush()
        os.fsync(stream.fileno())
    put("INPUT_SEAL.json", {
        "schema": "hepta.babyai.ln_tail_static.input_seal.v1",
        "source_sha256": sha(source), "policy_source_sha256": sha(policy),
        "captured_inputs": {name: {"bytes": len(data), "sha256": sha(data)}
                            for name, data in captured.items()},
        "captured_before_exact_parameter_analysis": True,
        "new_model_forward_calls": 0, "new_worlds": 0, "new_fit_calls": 0,
        "final1024_accessed": False,
    })
    tails = {name: parse_tail(data) for name, data in captured.items()}
    summaries = [summarize(name, tail) for name, tail in tails.items()]
    equal_members = {
        member: all(tails[name][member]["words"] == tails["published"][member]["words"]
                    for name in ("gauge", "fc")) for member in TAIL
    }
    guard(all(equal_members.values()), "LN/head tail differs across the three frozen checkpoints")
    deadline()
    result = {
        "schema": "hepta.babyai.ln_tail_static.result.v1",
        "status": "EXACT_DYADIC_PARAMETER_AUDIT_COMPLETE",
        "source_sha256": sha(source), "policy_source_sha256": POLICY_SHA,
        "tail_words_identical_across_published_gauge_fc": equal_members,
        "checkpoints": summaries,
        "actual_architecture": "FC -> LayerNorm affine -> ReLU -> linear head",
        "scope": "exact represented F32 parameters treated as dyadic reals; no state or floating forward",
        "condition_failure_semantics": "sufficient certificate unavailable; no inferred action drift",
        "new_model_forward_calls": 0, "new_activation_calculations": 0,
        "new_worlds": 0, "new_fit_calls": 0, "final1024_accessed": False,
        "changes_final_protocol_or_gate": False,
        "cost": {"cpu_seconds": time.process_time() - START_CPU,
                 "wall_seconds": time.monotonic() - START_WALL,
                 "ru_maxrss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                 "checkpoint_input_bytes": sum(len(data) for data in captured.values())},
    }
    pin = put("RESULT.json", result)
    print(json.dumps({"status": result["status"], "result": pin,
                      "new_model_forward_calls": 0, "final1024_accessed": False}), flush=True)


if __name__ == "__main__":
    try:
        main()
    except BaseException as exc:
        if OUT_OWNED:
            put("FAILURE.json", {
                "schema": "hepta.babyai.ln_tail_static.failure.v1",
                "error_type": type(exc).__name__, "error": str(exc),
                "cpu_seconds": time.process_time() - START_CPU,
                "wall_seconds": time.monotonic() - START_WALL,
                "new_model_forward_calls": 0, "new_worlds": 0, "new_fit_calls": 0,
                "final1024_accessed": False,
            })
        raise
