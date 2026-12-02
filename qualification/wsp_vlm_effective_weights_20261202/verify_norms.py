"""Independent decoded-word norms and explicit rank-one approximation diagnostics."""
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path
import struct
import sys
import tarfile
import time
import traceback

CPU0 = time.process_time()
WALL0 = time.monotonic()

import numpy as np
PINS = {
    "effective_words_v1/RESULT.json": "3db61fa856770db62c78541bf77e44fc126f6c86344ffb4e8bc6252a6fee221e",
    "bundle_inventory_continue_v1/RESULT.json": "d7fe43e2ac7ab1ee2616b19b33c89b6a71c6a2f4e2dcc3da18724549e7a0e9d7",
    "last_bundle_retrieval_v1/RESULT.json": "f6c1f7c4d12b06aa91c807fa29c35aa0617f266037305a6f1365dac1ec94e737",
}


def check():
    assert time.process_time() - CPU0 < 180
    assert time.monotonic() - WALL0 < 240


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path, expected):
    before = path.lstat()
    assert path.is_file() and not path.is_symlink() and before.st_nlink == 1
    raw = path.read_bytes()
    after = path.lstat()
    assert (before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) == (
        after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns)
    assert sha(raw) == expected
    return raw


def f64(words):
    return (np.asarray(words, dtype="<u2").astype("<u4") << 16).view("<f4").astype("<f8")


def bf16(words):
    bits = np.asarray(words, dtype="<u4")
    assert np.all((bits & 0x7F800000) != 0x7F800000)
    return ((bits.astype("<u8") + 32767 + ((bits >> 16) & 1)) >> 16).astype("<u2")


def explicit_rank_one(delta, path=None):
    """A concrete approximation, not an optimality or approximation-error lower bound."""
    energy = float(np.sum(delta * delta, dtype=np.float64))
    if energy == 0:
        return {"delta_squared": 0.0, "relative_residual": 0.0, "zero_delta": True}
    # Fixed deterministic starting column and eight alternating products.
    column = int(np.argmax(np.sum(delta * delta, axis=0, dtype=np.float64)))
    left = delta[:, column].copy()
    left /= np.linalg.norm(left)
    for _ in range(8):
        right = delta.T @ left
        length = np.linalg.norm(right)
        assert math.isfinite(float(length)) and length > 0
        right /= length
        left = delta @ right
        left /= np.linalg.norm(left)
    right = delta.T @ left
    residual = delta - left[:, None] * right[None, :]
    residual_energy = float(np.sum(residual * residual, dtype=np.float64))
    assert 0 <= residual_energy <= energy * (1 + 1e-12)
    if path is not None:
        with path.open("xb") as stream:
            np.savez_compressed(stream, left=left.astype("<f8"), right=right.astype("<f8"))
            stream.flush(); os.fsync(stream.fileno())
    return {"delta_squared": energy, "residual_squared": residual_energy,
            "relative_residual": math.sqrt(residual_energy / energy),
            "initial_column": column, "alternations": 8,
            "left_f64_sha256": sha(left.astype("<f8").tobytes()),
            "right_f64_sha256": sha(right.astype("<f8").tobytes()),
            "approximation_optimality_claimed": False}


def controls():
    rank_one = np.outer(np.arange(1., 8.), np.arange(-3., 5.))
    r = explicit_rank_one(rank_one)
    assert r["relative_residual"] < 1e-14
    diagonal = np.diag([3., 2., 1.])
    r = explicit_rank_one(diagonal)
    assert abs(r["residual_squared"] - 5.) < 1e-12
    words = np.array([0, 0x8000, 1, 0x007F, 0x0080, 0x3F80, 0xBF80, 0x7F7F], dtype="<u2")
    decoded = f64(words)
    for word, value in zip(words, decoded):
        assert float(value) == struct.unpack("<f", struct.pack("<I", int(word) << 16))[0]
    return {"explicit_rank_one_and_diagonal_controls": True, "independent_scalar_decode_controls": True}


def main():
    os.umask(0o077)
    root = Path(sys.argv[1]).resolve()
    source = Path(__file__).resolve()
    source_raw = source.read_bytes()
    output = root / "norm_and_approximation_v1"
    output.mkdir(mode=0o700, exist_ok=False)
    rows, captured = [], {}
    status, error = "INCOMPLETE", None
    result_raw = None
    try:
        control_result = controls()
        fixed = {}
        for name, digest in PINS.items():
            raw = read(root / name, digest)
            fixed[name] = json.loads(raw)
            captured[str(root / name)] = digest
        result = fixed["effective_words_v1/RESULT.json"]
        assert result["status"] == "ALL_RELEASED_EFFECTIVE_WEIGHT_HASHES_COUNTS_AND_EXACT_NORMS_AUDITED"
        result_raw = read(root / "effective_words_v1/RESULT.json", PINS["effective_words_v1/RESULT.json"])
        bundles = []
        for chunk in fixed["bundle_inventory_continue_v1/RESULT.json"]["chunks"]:
            raw = read(Path(chunk["path"]), chunk["sha256"])
            captured[chunk["path"]] = chunk["sha256"]
            bundles.extend(json.loads(raw))
        final = fixed["last_bundle_retrieval_v1/RESULT.json"]
        bundles = [final if b["path"] == final["path"] else b for b in bundles]
        mapping = {b["path"]: b for b in bundles}
        assert len(mapping) == 17
        bases = {}
        for name, item in result["base_tensors"].items():
            raw = read(Path(item["path"]), item["sha256"])
            captured[item["path"]] = item["sha256"]
            bases[name] = np.frombuffer(raw, dtype="<u2").reshape(item["shape"])
        for bundle in result["bundles"]:
            if not bundle["tensors"]:
                continue
            check()
            path = Path(mapping[bundle["bundle"]]["local_path"])
            read(path, bundle["sha256"])
            captured[str(path)] = bundle["sha256"]
            with tarfile.open(path, "r:gz") as archive:
                for original in bundle["tensors"]:
                    check()
                    name = original["name"]
                    raw = archive.extractfile("submission/tensors/" + name + ".safetensors").read()
                    assert sha(raw) == original["published_file_sha256"]
                    header = struct.unpack("<Q", raw[:8])[0]
                    words = np.frombuffer(raw[8+header:], dtype="<u4").reshape(original["shape"])
                    applied = bf16(words)
                    assert sha(applied.tobytes()) == original["effective_bf16_sha256"]
                    base_words = bases[name]
                    base, candidate = f64(base_words), f64(applied)
                    delta = candidate - base
                    exact = original["exact_norm"]
                    computed = {}
                    for key, values in (("base_squared_exact", base), ("candidate_squared_exact", candidate),
                                        ("delta_squared_exact", delta)):
                        squared = float(np.sum(values * values, dtype=np.float64))
                        expected = float(Fraction(exact[key]))
                        relative = abs(squared / expected - 1) if expected else abs(squared)
                        assert relative < 2e-13
                        computed[key] = {"decoded_f64_sum": squared, "exact_rational_as_f64": expected,
                                         "relative_discrepancy": relative}
                    ratio = math.sqrt(computed["delta_squared_exact"]["decoded_f64_sum"] /
                                      computed["base_squared_exact"]["decoded_f64_sum"])
                    assert abs(ratio / exact["relative_frobenius_approx"] - 1) < 2e-13
                    indices = np.linspace(0, base.size - 1, 257, dtype=np.int64)
                    sample_exact = Fraction(0)
                    sample_sum = []
                    for index in indices:
                        left = struct.unpack("<f", struct.pack("<I", int(base_words.flat[index]) << 16))[0]
                        right = struct.unpack("<f", struct.pack("<I", int(applied.flat[index]) << 16))[0]
                        sample_exact += (Fraction(right) - Fraction(left))**2
                        sample_sum.append((right-left)**2)
                    sample_fsum = math.fsum(sample_sum)
                    assert math.isclose(sample_fsum, float(sample_exact), rel_tol=2e-15, abs_tol=0)
                    raw_delta = words.view("<f4").astype("<f8") - base
                    raw_approx = explicit_rank_one(raw_delta, output / f"RANK1_{len(rows):02}_F32.npz")
                    applied_approx = explicit_rank_one(delta, output / f"RANK1_{len(rows):02}_BF16.npz")
                    rows.append({"bundle": bundle["bundle"], "tensor": name,
                        "exact_norm_readback": computed, "relative_frobenius_decoded_f64": ratio,
                        "historical_manifest_relative_norm": original["declared_relative_frobenius_rounded6"],
                        "historical_torch_version_and_reduction_not_reproduced": True,
                        "sample_count": len(indices), "sample_squared_exact": str(sample_exact),
                        "sample_squared_fsum": sample_fsum,
                        "published_f32_explicit_rank_one": raw_approx,
                        "effective_bf16_explicit_rank_one": applied_approx,
                        "new_model_forwards": 0})
        assert len(rows) == 15
        for path, digest in captured.items():
            read(Path(path), digest)
        assert source.read_bytes() == source_raw
        check()
        status = "INDEPENDENT_NORMS_AND_EXPLICIT_RANK_ONE_DIAGNOSTICS_COMPLETE"
    except BaseException as exc:
        error = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
    final = {"schema": "hepta.vlm.independent-norms-rank-one.v1", "status": status, "error": error,
        "source_sha256": sha(source_raw), "original_result_sha256": PINS["effective_words_v1/RESULT.json"],
        "original_model_forward_count_unchanged": 0, "new_model_forwards": 0, "optimizer_steps": 0,
        "quality_claimed": False, "optimal_rank_one_claimed": False, "historical_torch_reduction_reproduced": False,
        "control_result": locals().get("control_result"), "rows": rows,
        "input_pins": captured, "cpu_seconds": time.process_time()-CPU0, "wall_seconds": time.monotonic()-WALL0,
        "numpy_version": np.__version__, "python_version": sys.version}
    data = (json.dumps(final, indent=2, sort_keys=True, allow_nan=False)+"\n").encode()
    with (output/"RESULT.json").open("xb") as stream:
        stream.write(data); stream.flush(); os.fsync(stream.fileno())
    print(json.dumps({"status": status, "bytes": len(data), "sha256": sha(data),
                      "cpu_seconds": final["cpu_seconds"], "wall_seconds": final["wall_seconds"],
                      "rows": len(rows), "error": error}))
    return 0 if error is None else 1


if __name__ == "__main__":
    sys.exit(main())
