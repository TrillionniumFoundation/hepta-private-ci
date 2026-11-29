"""Exact necessary softmax confidence bounds for stored dyadic galleries.

New V2 authored after the old scratch draft became inaccessible. This is
not the old unexecuted draft and does not inherit its source identity.
Jensen over predeclared norm-ordered prefixes plus individual Cauchy bounds:
  sum_j exp(beta*(t_j-t_y).u)
  >= k*exp(-beta*||mean_S(t_j-t_y)||)
     + sum_{j outside S,y} exp(-beta*||t_j-t_y||), ||u||<=1.
Each retained denominator is a lower bound, so Q/denominator is an upper
bound on p_y. No target labels or editable model parameters are optimized.
"""
from __future__ import annotations
import hashlib
import io
import json
import math
import os
import signal
import sys
import time
import zipfile
from fractions import Fraction
from pathlib import Path

Q = 1 << 256
NQ = 1 << 96
BETA = 12
MAX_RESULT_BYTES = 1048576
MAX_DYADIC_EXPONENT = 256
EXPECTED = {
    "137": (2319209, "af7f96eaf1e3de6cb997678fea34be8d05e77ac2d0f4fc6074d9daeb6c93cfd2"),
    "311": (2319870, "d2e905d67b336ba3091825076d91986db9e50bc2f84b0bf491f7d3c69d05ba5b"),
    "557": (2320694, "18ea07d54ef3788ef4ca7b393c087cba7447a84e69061a28e496a9ec0b19e772"),
}
OLD_GALLERY_SHA = {
    "137": "17dbb7b0ec1d71f586eb693ac7d7b0d8cc33c4fd746caf9b0c16d8c6630723b3",
    "311": "c9117c2434ec33f6683916790e9eac5f58e6704f1664b9570ed918180c26aecc",
    "557": "10a0788942edb2bf1c2f8d3262894f62046d610bff831b6ca0716b9cea845955",
}

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def ceiling_div(a, b):
    if a < 0 or b <= 0:
        raise ValueError("positive fixed point domain")
    return (a + b - 1) // b

def norm_upper(squared_numerator, squared_denominator, counts):
    if squared_numerator < 0 or squared_denominator <= 0:
        raise ValueError("nonnegative exact norm")
    scaled = squared_numerator << 192
    low = math.isqrt(scaled // squared_denominator)
    answer = low if low * low * squared_denominator == scaled else low + 1
    if not (answer * answer * squared_denominator >= scaled
            and (answer == 0 or (answer - 1)**2 * squared_denominator < scaled)):
        raise ArithmeticError("exact ceiling root witness failed")
    counts["exact_norm_upper_calls"] += 1
    return answer

def exp_negative_interval(numerator, denominator, counts):
    """Q-scaled outward bounds for exp(-x), 0<=x<=32, no float exp."""
    if numerator < 0 or denominator <= 0 or numerator > 32 * denominator:
        raise ValueError("exponential profile 0<=x<=32")
    counts["exponential_intervals"] += 1
    # z=x/32<=1. Odd/even alternating Taylor sums bracket exp(-z).
    zden = denominator * 32
    term_low = term_high = Q
    partial_low = partial_high = Q
    odd_lower = None
    even_upper = None
    for n in range(1, 65):
        den = zden * n
        term_low = term_low * numerator // den
        term_high = ceiling_div(term_high * numerator, den)
        if n & 1:
            partial_low -= term_high
            partial_high -= term_low
        else:
            partial_low += term_low
            partial_high += term_high
        if n == 63:
            odd_lower = partial_low
        if n == 64:
            even_upper = partial_high
        counts["taylor_interval_terms"] += 1
    lower = max(0, odd_lower)
    upper = min(Q, even_upper)
    if not 0 <= lower <= upper <= Q:
        raise ArithmeticError("Taylor enclosure")
    for _ in range(5):
        lower = lower * lower // Q
        upper = ceiling_div(upper * upper, Q)
        counts["outward_interval_squarings"] += 1
    if not 0 < lower <= upper <= Q:
        raise ArithmeticError("positive final exponential enclosure")
    return lower, upper

def blank_counts():
    return {key: 0 for key in (
        "basis_files_read", "basis_bytes_read", "array_decodes",
        "gallery_matrix_products", "class_bounds", "pair_witnesses",
        "prefix_witnesses", "exact_norm_upper_calls",
        "exponential_intervals", "taylor_interval_terms",
        "outward_interval_squarings", "gallery_bytes_written",
        "label_array_decodes", "held_array_decodes", "model_forwards",
        "gradient_steps", "model_fits", "checkpoint_mutations")}

def dyadic_rows(gallery):
    if not 2 <= len(gallery) <= 72 or not 1 <= len(gallery[0]) <= 256:
        raise ValueError("finite gallery shape")
    width = len(gallery[0])
    ratios = []
    exponent = 0
    for row in gallery:
        if len(row) != width:
            raise ValueError("ragged gallery")
        converted = []
        for x in row:
            if type(x) is not float or not math.isfinite(x) or abs(x) > 2:
                raise ValueError("finite binary64 gallery component")
            a, b = x.as_integer_ratio()
            if b & (b - 1):
                raise ArithmeticError("non-dyadic binary64")
            e = b.bit_length() - 1
            exponent = max(exponent, e)
            converted.append((a, e))
        ratios.append(converted)
    if exponent > MAX_DYADIC_EXPONENT:
        raise ValueError("dyadic precision profile")
    rows = [[a << (exponent - e) for a, e in row] for row in ratios]
    return rows, exponent

def probability_upper(den):
    value = Fraction(Q, den)
    display = float(value)
    if Fraction.from_float(display) < value:
        display = math.nextafter(display, math.inf)
    if Fraction.from_float(display) < value:
        raise ArithmeticError("outward display conversion")
    return {
        "numerator": str(value.numerator),
        "denominator": str(value.denominator),
        "binary64_display_rounded_up": display,
    }

def bound_gallery(gallery, counts):
    rows, exponent = dyadic_rows(gallery)
    n, width = len(rows), len(rows[0])
    common_sqden = 1 << (2 * exponent)
    cache = {}
    for y in range(n):
        for j in range(y + 1, n):
            difference = [b - a for a, b in zip(rows[y], rows[j])]
            squared = sum(v*v for v in difference)
            root = norm_upper(squared, common_sqden, counts)
            lo, hi = exp_negative_interval(BETA * root, NQ, counts)
            cache[y, j] = (root, lo, hi)
            counts["pair_witnesses"] += 1

    results = []
    for y in range(n):
        def pair(j):
            return cache[min(y, j), max(y, j)]
        # Fixed deterministic order: exact norm-ceiling integer, then class id.
        order = sorted((j for j in range(n) if j != y),
                       key=lambda j: (pair(j)[0], j))
        pair_sum = sum(pair(j)[1] for j in order)
        pair_den = Q + pair_sum
        best_den = pair_den
        best = {"kind": "individual_pairs", "prefix_size": 0}
        running = [0] * width
        removed_pair_sum = 0
        for k, j in enumerate(order, start=1):
            for c in range(width):
                running[c] += rows[j][c] - rows[y][c]
            squared = sum(v*v for v in running)
            squared_den = k*k*common_sqden
            root = norm_upper(squared, squared_den, counts)
            lo, hi = exp_negative_interval(BETA * root, NQ, counts)
            removed_pair_sum += pair(j)[1]
            den = Q + k*lo + pair_sum - removed_pair_sum
            if den > best_den:
                best_den = den
                best = {
                    "kind": "jensen_prefix_plus_individual_remainder",
                    "prefix_size": k,
                    "classes": order[:k],
                    "mean_norm_squared_numerator": str(squared),
                    "mean_norm_squared_denominator": str(squared_den),
                    "mean_norm_upper_times_2pow96": str(root),
                    "exponential_lower_units": str(lo),
                    "exponential_upper_units": str(hi),
                    "remaining_pair_lower_units": str(pair_sum-removed_pair_sum),
                }
            counts["prefix_witnesses"] += 1
        if best_den < pair_den or best_den > n*Q:
            raise ArithmeticError("retained lower denominator profile")
        results.append({
            "class_index": y,
            "dyadic_exponent": exponent,
            "best_witness": best,
            "lower_denominator_units": str(best_den),
            "pair_lower_denominator_units": str(pair_den),
            "probability_upper": probability_upper(best_den),
            "pair_probability_upper": probability_upper(pair_den),
            "necessary_nll_lower_expression": "ln(%d/%d)" % (best_den, Q),
            "strictly_tighter_than_pairs": best_den > pair_den,
        })
        counts["class_bounds"] += 1
    thresholds = [(1,10), (1,4), (1,2), (3,4), (9,10)]
    fractions = [Fraction(Q, int(r["lower_denominator_units"])) for r in results]
    pair_fractions = [Fraction(Q, int(r["pair_lower_denominator_units"])) for r in results]
    summary = {
        "classes": n,
        "strictly_tighter_classes": sum(r["strictly_tighter_than_pairs"] for r in results),
        "minimum_upper": probability_upper(max(int(r["lower_denominator_units"]) for r in results)),
        "maximum_upper": probability_upper(min(int(r["lower_denominator_units"]) for r in results)),
        "pair_minimum_upper": probability_upper(max(int(r["pair_lower_denominator_units"]) for r in results)),
        "pair_maximum_upper": probability_upper(min(int(r["pair_lower_denominator_units"]) for r in results)),
        "strict_upper_below_threshold_counts": {
            "%d/%d" % (a,b): sum(x < Fraction(a,b) for x in fractions)
            for a,b in thresholds
        },
        "all_bounds_positive_and_at_most_one": all(0 < x <= 1 for x in fractions),
        "no_bound_weaker_than_pairwise": all(a <= b for a,b in zip(fractions,pair_fractions)),
    }
    return {"summary": summary, "classes": results}

def create_bytes(path, raw):
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "wb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())

def main():
    if len(sys.argv) != 2:
        raise SystemExit("one sealed output directory argument required")
    signal.alarm(60)
    started = time.monotonic()
    for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
        if os.environ.get(name) != "1":
            raise RuntimeError("single-thread numeric environment must be fixed before import")
    import numpy as np
    output_dir = Path(sys.argv[1])
    if not output_dir.is_dir() or (output_dir / "RESULT.json").exists():
        raise RuntimeError("supervisor-owned empty result location required")
    counts = blank_counts()
    result = {
        "schema": "hepta.fixed_gallery.jensen_confidence_bound.v2",
        "status": "IN_PROGRESS",
        "scope": "Ideal real arithmetic logits beta*t_j.dot(u) using exactly the saved binary64 gallery, beta=12, ||u||_2<=1.",
        "not_certified": [
            "Floating backend rounding or original FP32 encoder",
            "Changes to gallery/shared W or original free-C experiment",
            "Attainability, global nonlinear parameter optimality or model efficacy",
            "Any individual label, unseen accuracy, economic profit or global NDU optimum",
        ],
        "source_sha256": sha(Path(__file__).read_bytes()),
        "python": sys.version,
        "numpy": np.__version__,
        "cpu_threads_requested": 1,
        "arithmetic": {
            "probability_scale_bits": 256, "norm_upper_scale_bits": 96,
            "taylor_last_odd": 63, "taylor_last_even": 64,
            "range_reduction_power": 32,
            "prefix_selection": "Maximum exact lower denominator among all 71 norm-ceiling ordered prefixes plus individual-pair baseline; strict comparison preserves smallest prefix on ties.",
        },
        "parents": {},
    }
    for seed, (size, expected_sha) in EXPECTED.items():
        input_path = Path("/home/qq/.local/share/hepta-research/hcsn-rls-edit-1140569/run") / seed / "basis.npz"
        raw = input_path.read_bytes()
        if len(raw) != size or sha(raw) != expected_sha:
            raise RuntimeError("actual parent basis identity differs: " + seed)
        counts["basis_files_read"] += 1
        counts["basis_bytes_read"] += len(raw)
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            names = archive.namelist()
            if len(names) != len(set(names)) or not {"text.npy", "W0.npy"} <= set(names):
                raise RuntimeError("unique original NumPy input members required")
        with np.load(io.BytesIO(raw), allow_pickle=False) as arrays:
            text = arrays["text"]
            w0 = arrays["W0"]
            counts["array_decodes"] += 2
        if (text.shape != (72,96) or w0.shape != (96,256)
                or text.dtype.str != "<f4" or w0.dtype.str != "<f4"
                or not np.isfinite(text).all() or not np.isfinite(w0).all()):
            raise RuntimeError("two fixed actual arrays differ")
        raw_gallery = text.astype(np.float64) @ w0.astype(np.float64)
        counts["gallery_matrix_products"] += 1
        norms = np.sqrt(np.sum(raw_gallery*raw_gallery, axis=1))
        if not np.isfinite(norms).all() or not np.all(norms > 1e-12):
            raise RuntimeError("outside unclamped qualified gallery profile")
        gallery = np.asarray(raw_gallery / norms[:,None], dtype="<f8", order="C")
        gallery_raw = gallery.tobytes(order="C")
        if len(gallery_raw) != 147456:
            raise RuntimeError("complete gallery bytes")
        gallery_name = "GALLERY_" + seed + "_F64_LE.bin"
        create_bytes(output_dir / gallery_name, gallery_raw)
        counts["gallery_bytes_written"] += len(gallery_raw)
        calculated = bound_gallery(gallery.tolist(), counts)
        result["parents"][seed] = {
            "basis_path": str(input_path), "basis_bytes": len(raw),
            "basis_sha256": expected_sha,
            "gallery_file": gallery_name, "gallery_bytes": len(gallery_raw),
            "gallery_sha256": sha(gallery_raw),
            "previous_environment_gallery_sha256": OLD_GALLERY_SHA[seed],
            "matches_previous_environment_gallery": sha(gallery_raw) == OLD_GALLERY_SHA[seed],
            "previous_environment_result_not_inherited": True,
            "pre_normalization_norm_minimum": float(norms.min()),
            **calculated,
        }
    expected_counts = {
        "basis_files_read":3, "basis_bytes_read":6959773, "array_decodes":6,
        "gallery_matrix_products":3, "class_bounds":216, "pair_witnesses":7668,
        "prefix_witnesses":15336, "exact_norm_upper_calls":23004,
        "exponential_intervals":23004, "taylor_interval_terms":1472256,
        "outward_interval_squarings":115020, "gallery_bytes_written":442368,
    }
    for key, expected in expected_counts.items():
        if counts[key] != expected:
            raise RuntimeError("exact finite work count differs: " + key)
    for key in ("label_array_decodes", "held_array_decodes", "model_forwards",
                "gradient_steps", "model_fits", "checkpoint_mutations"):
        if counts[key] != 0:
            raise RuntimeError("forbidden work counter")
    elapsed = time.monotonic() - started
    if elapsed > 60:
        raise RuntimeError("original child wall bound exceeded")
    result.update(status="PASS_FINITE_IDEAL_LOGIT_NECESSARY_BOUNDS",
                  counts=counts, wall_seconds=elapsed)
    encoded = (json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    if len(encoded) > MAX_RESULT_BYTES:
        raise RuntimeError("complete result byte budget")
    create_bytes(output_dir / "RESULT.json", encoded)
    print(json.dumps({"status":result["status"],"result_bytes":len(encoded),
                      "result_sha256":sha(encoded),"wall_seconds":elapsed,
                      "summaries":{s:r["summary"] for s,r in result["parents"].items()},
                      "counts":counts}, sort_keys=True))
    signal.alarm(0)

if __name__ == "__main__":
    main()
