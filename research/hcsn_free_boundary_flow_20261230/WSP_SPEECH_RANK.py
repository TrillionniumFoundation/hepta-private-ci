"""Fixed-prime exact rank diagnostic of frozen binary64 train features only.

No targets, parameter fit, target score, or checkpoint update is performed.
The archive is hashed as opaque bytes; only train_H.npy is decoded.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import platform
import resource
import sys
import time
import zipfile

BOOT_WALL, BOOT_CPU = time.perf_counter(), time.process_time()
import numpy as np

PRIME = 65521
CACHE_SHA = "107cdf99d7271091256b23d65f25c85cd44422311078da270e82d5f079552a5c"
FEATURE_SHA = "5ec8b6b9628f6e42272ae564215b35a24ffed77565a657889cb99fa3c964e41a"
SPEC = {
    "schema": "hepta.wsp.speech-exact-rank-protocol.v1",
    "cache_alias": "NDU_SPEECH_CACHE_V1",
    "cache_sha256": CACHE_SHA,
    "decoded_array": "train_H",
    "array_shape": [64, 64],
    "array_dtype": "float64",
    "array_sha256": FEATURE_SHA,
    "matrix": "X=[train_H,constant_one_column]",
    "matrix_shape": [64, 65],
    "integer_lift": "float.as_integer_ratio; common denominator 2^E; M=2^E*X",
    "prime": PRIME,
    "prime_verification": "trial division by every integer 2 through isqrt(p)",
    "rank_algorithm": "exact modular Gaussian elimination; first nonzero pivot",
    "minor_columns": "zero-based increasing pivot columns; only when rank=64",
    "determinant_algorithm_1": "Gaussian pivot product with row-swap sign",
    "determinant_algorithm_2": "Faddeev-LeVerrier over F_p; bounded int64 products",
    "alternative_prime_attempts": 0,
    "rank_less_than_64": "INCONCLUSIVE; no claim of real rank deficiency",
    "algorithm_disagreement": "FAILED; no claim of full real rank",
    "targets_decoded": False,
    "fits_or_target_scores": 0,
    "checkpoint_writes": 0,
}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode()


def file_sha(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def prime_check(p):
    divisors = range(2, math.isqrt(p) + 1)
    prime = p >= 2 and all(p % d != 0 for d in divisors)
    return {"prime": prime, "method": SPEC["prime_verification"],
            "divisors_checked": len(divisors),
            "maximum_trial_divisor": math.isqrt(p)}


def read_features(cache):
    require(file_sha(cache) == CACHE_SHA, "frozen cache identity mismatch")
    with zipfile.ZipFile(cache, "r") as archive:
        entries = [v for v in archive.infolist() if v.filename == "train_H.npy"]
        require(len(entries) == 1 and entries[0].file_size <= 65536,
                "one bounded train_H.npy entry required")
        with archive.open(entries[0], "r") as handle:
            h = np.load(handle, allow_pickle=False)
    require(h.shape == (64, 64) and h.dtype == np.dtype("float64"),
            "fixed 64-by-64 native binary64 features required")
    require(bool(np.isfinite(h).all()), "nonfinite feature")
    h = np.ascontiguousarray(h)
    require(hashlib.sha256(h.tobytes()).hexdigest() == FEATURE_SHA,
            "fixed train_H array identity mismatch")
    return h


def integer_lift(h):
    ratios = []
    exponent = 0
    for row in h:
        lifted_row = []
        for value in row:
            numerator, denominator = float(value).as_integer_ratio()
            require(denominator > 0 and denominator & (denominator - 1) == 0,
                    "binary64 denominator must be a power of two")
            shift = denominator.bit_length() - 1
            exponent = max(exponent, shift)
            lifted_row.append((numerator, shift))
        lifted_row.append((1, 0))
        ratios.append(lifted_row)
    matrix = [[numerator << (exponent - shift) for numerator, shift in row]
              for row in ratios]
    require(len(matrix) == 64 and all(len(row) == 65 for row in matrix),
            "integer lift shape")
    digest = hashlib.sha256(canonical({
        "common_denominator_power_of_two": exponent, "integer_rows": matrix
    })).hexdigest()
    return matrix, exponent, digest


def gaussian_rank(matrix, p):
    a = [[int(value) % p for value in row] for row in matrix]
    rows, columns = len(a), len(a[0])
    rank, swaps, pivot_product, pivots = 0, 0, 1, []
    for column in range(columns):
        selected = next((i for i in range(rank, rows) if a[i][column]), None)
        if selected is None:
            continue
        if selected != rank:
            a[rank], a[selected] = a[selected], a[rank]
            swaps += 1
        pivot = a[rank][column]
        pivot_product = pivot_product * pivot % p
        inverse = pow(pivot, -1, p)
        for i in range(rank + 1, rows):
            factor = a[i][column] * inverse % p
            if factor:
                for j in range(column, columns):
                    a[i][j] = (a[i][j] - factor * a[rank][j]) % p
        pivots.append(column)
        rank += 1
        if rank == rows:
            break
    determinant = ((-1 if swaps % 2 else 1) * pivot_product) % p
    return {"rank_mod_p": rank, "pivot_columns_zero_based": pivots,
            "row_swaps": swaps,
            "selected_64_minor_det_mod_p": determinant if rank == 64 else None}


def faddeev_leverrier_det(minor, p):
    n = len(minor)
    require(n == 64 and all(len(row) == n for row in minor) and p > n,
            "fixed 64-by-64 minor and p>64 required")
    bound = n * (p - 1) ** 2
    require(bound < 2**63, "int64 matrix-product bound")
    a = np.asarray([[value % p for value in row] for row in minor],
                   dtype=np.int64)
    b = np.eye(n, dtype=np.int64)
    diagonal = np.arange(n)
    coefficient = None
    for k in range(1, n + 1):
        product = (a @ b) % p
        coefficient = (-int(np.trace(product)) * pow(k, -1, p)) % p
        product[diagonal, diagonal] = (
            product[diagonal, diagonal] + coefficient) % p
        b = product
    determinant = coefficient if n % 2 == 0 else (-coefficient) % p
    return {"det_mod_p": int(determinant), "recurrences": n,
            "int64_dot_product_upper_bound": bound,
            "trace_after_mod_upper_bound": n * (p - 1),
            "diagonal_addition_upper_bound": 2 * (p - 1),
            "final_characteristic_matrix_zero_mod_p": bool((b == 0).all())}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("cache", "protocol", "output", "receipt"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    require(not args.output.exists() and not args.receipt.exists(),
            "output and receipt must be new files")
    source_sha = file_sha(__file__)
    protocol = json.loads(args.protocol.read_text())
    require(protocol == dict(SPEC, script_sha256=source_sha),
            "frozen protocol or script identity mismatch")
    result = {
        "schema": "hepta.wsp.speech-exact-rank-result.v1",
        "status": "STARTED", "script_sha256": source_sha,
        "protocol_sha256": file_sha(args.protocol), "cache_sha256": CACHE_SHA,
        "prime": PRIME, "alternative_primes_tried": 0,
        "decoded_arrays": ["train_H"], "targets_decoded": False,
        "target_score_calls": 0, "parameter_fit_calls": 0,
        "parameter_edits": 0, "checkpoint_writes": 0,
        "environment": {"python": platform.python_version(),
                        "numpy": np.__version__, "platform": platform.platform()},
    }
    exit_code = 1
    try:
        result["primality"] = prime_check(PRIME)
        require(result["primality"]["prime"], "predeclared modulus is not prime")
        h = read_features(args.cache)
        result["train_H"] = {
            "shape": list(h.shape), "dtype": str(h.dtype),
            "byte_count": h.nbytes,
            "sha256": hashlib.sha256(h.tobytes()).hexdigest(),
        }
        matrix, exponent, digest = integer_lift(h)
        result["integer_lift"] = {
            "shape": [64, 65], "common_denominator_power_of_two": exponent,
            "maximum_integer_bit_length": max(abs(x).bit_length()
                                             for row in matrix for x in row),
            "canonical_integer_matrix_sha256": digest,
        }
        result["gaussian"] = gaussian_rank(matrix, PRIME)
        if result["gaussian"]["rank_mod_p"] < 64:
            result["status"] = "INCONCLUSIVE"
            result["full_real_row_rank_certified"] = False
            result["independent_minor_check"] = "NOT_APPLICABLE_NO_64_PIVOTS"
            exit_code = 2
        else:
            columns = result["gaussian"]["pivot_columns_zero_based"]
            minor = [[row[j] for j in columns] for row in matrix]
            independent = faddeev_leverrier_det(minor, PRIME)
            result["independent_minor_check"] = independent
            det = result["gaussian"]["selected_64_minor_det_mod_p"]
            require(det != 0 and independent["det_mod_p"] == det
                    and independent["final_characteristic_matrix_zero_mod_p"],
                    "independent determinant verification failed")
            result["status"] = "CERTIFIED_FULL_REAL_ROW_RANK"
            result["full_real_row_rank_certified"] = True
            result["exact_real_rank_of_stored_X"] = 64
            result["every_row_subset_has_full_row_rank"] = True
            exit_code = 0
    except Exception as error:
        result["status"] = "FAILED"
        result["full_real_row_rank_certified"] = False
        message = str(error)
        for key, value in vars(args).items():
            message = message.replace(str(value), "<" + key + ">")
        result["failure"] = {"type": type(error).__name__, "message": message}
    result["cost"] = {
        "wall_seconds_before_result_write": time.perf_counter() - BOOT_WALL,
        "cpu_seconds_before_result_write": time.process_time() - BOOT_CPU,
        "process_peak_RSS_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        * (1 if sys.platform == "darwin" else 1024),
    }
    payload = canonical(result) + b"\n"
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("xb") as handle:
        handle.write(payload)
    receipt = {"schema": "hepta.wsp.speech-exact-rank-receipt.v1",
               "script_sha256": source_sha,
               "protocol_sha256": result["protocol_sha256"],
               "result_sha256": file_sha(args.output),
               "result_bytes": len(payload), "exit_code": exit_code,
               "result_status": result["status"]}
    with args.receipt.open("xb") as handle:
        handle.write(canonical(receipt) + b"\n")
    print(canonical(receipt).decode())
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
