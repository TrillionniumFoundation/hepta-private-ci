"""Read-only exact storage-gap norms for an already constructed fixed-family point."""
import math
import struct
from fractions import Fraction

import numpy as np

MAX_DIM, MAX_LINES, MAX_BITS, SQRT_BITS = 768, 43, 16384, 96
FLOOR, STORE_EXP = 6, 149


class LimitError(ValueError):
    pass


class _Context:
    def __init__(self, trace):
        if trace is not None and (type(trace) is not dict or trace):
            raise ValueError("trace must be None or an empty ordinary dict")
        self.trace = {} if trace is None else trace
        keys = ("arrays_validated", "f64_values_attempted", "f64_values_decoded",
                "f32_values_attempted", "f32_values_decoded", "dyadic_normalizations",
                "constraint_lines_attempted", "constraint_lines_completed",
                "body_entries_attempted", "body_entries_completed", "selected_body_entries",
                "head_entries_attempted", "head_entries_completed", "selected_head_entries",
                "integer_values_checked", "maximum_integer_bits_observed",
                "maximum_integer_bits_completed", "fraction_results_attempted",
                "fraction_results_completed", "sqrt_intervals_attempted", "sqrt_intervals_completed")
        self.work = dict.fromkeys(keys, 0)
        self.trace.update(api="audit_storage_gap", status="running", completed=False,
                          error_type=None, error=None, work=self.work)

    def integer(self, x):
        if type(x) is not int:
            raise ValueError("internal integer representation required")
        self.work["integer_values_checked"] += 1
        bits = abs(x).bit_length()
        self.work["maximum_integer_bits_observed"] = max(
            self.work["maximum_integer_bits_observed"], bits)
        if bits > MAX_BITS:
            raise LimitError("integer representation exceeds 16384 bits")
        self.work["maximum_integer_bits_completed"] = max(
            self.work["maximum_integer_bits_completed"], bits)
        return x

    def rational(self, q):
        self.work["fraction_results_attempted"] += 1
        if type(q) is not Fraction:
            raise ValueError("exact Fraction required")
        self.integer(q.numerator)
        self.integer(q.denominator)
        self.work["fraction_results_completed"] += 1
        return q

    def ratio(self, numerator, denominator):
        self.integer(numerator)
        self.integer(denominator)
        if denominator <= 0:
            raise ValueError("positive exact denominator required")
        return self.rational(Fraction(numerator, denominator))

    def array(self, value, shape, dtype, name):
        if not isinstance(value, np.ndarray) or value.dtype != np.dtype(dtype):
            raise ValueError(name + ": exact stored dtype required")
        if value.shape != shape:
            raise ValueError(name + ": unexpected shape")
        self.work["arrays_validated"] += 1
        return value

    def f64(self, bits):
        self.work["f64_values_attempted"] += 1
        exponent, significand = (bits >> 52) & 2047, bits & ((1 << 52) - 1)
        if exponent == 2047:
            raise ValueError("nonfinite binary64 input")
        power = -1074 if exponent == 0 else exponent - 1075
        if exponent:
            significand |= 1 << 52
        if not significand:
            out = (0, 0)
        elif power >= 0:
            out = (significand << power, 0)
        else:
            denominator_exp = -power
            trailing = (significand & -significand).bit_length() - 1
            shift = min(trailing, denominator_exp)
            out = (significand >> shift, denominator_exp - shift)
        numerator, exponent = out
        numerator = -numerator if bits >> 63 else numerator
        self.integer(numerator)
        self.work["f64_values_decoded"] += 1
        return numerator, exponent

    def f32_units(self, bits):
        self.work["f32_values_attempted"] += 1
        exponent, significand = (bits >> 23) & 255, bits & ((1 << 23) - 1)
        if exponent == 255:
            raise ValueError("nonfinite binary32 input")
        if exponent:
            significand = ((1 << 23) | significand) << (exponent - 1)
        numerator = -significand if bits >> 31 else significand
        self.integer(numerator)
        self.work["f32_values_decoded"] += 1
        return numerator

    def vector64(self, array):
        values = [self.f64(int(bits)) for bits in array.view(np.uint64).flat]
        exponent = max((e for _, e in values), default=0)
        return [self.integer(n << (exponent - e)) for n, e in values], exponent

    def renormalize(self, numbers, exponent):
        nonzero = [abs(n) for n in numbers if n]
        shift = min(exponent, min(((n & -n).bit_length() - 1 for n in nonzero), default=exponent))
        self.work["dyadic_normalizations"] += 1
        return [n >> shift for n in numbers], exponent - shift

    def sqrt_interval(self, q):
        self.work["sqrt_intervals_attempted"] += 1
        if q < 0:
            raise ValueError("negative squared norm")
        scaled = self.integer(q.numerator << (2 * SQRT_BITS))
        k = math.isqrt(scaled // q.denominator)
        exact = self.integer(k * k * q.denominator) == scaled
        low = self.ratio(k, 1 << SQRT_BITS)
        high = low if exact else self.ratio(k + 1, 1 << SQRT_BITS)
        self.work["sqrt_intervals_completed"] += 1
        return low, high


def _validate(ctx, a0, a1, v, w, C, D, u, old_w1, new_w1, old_w3, new_w3, rows):
    if not isinstance(a0, np.ndarray) or a0.ndim != 1 or not 1 <= a0.size <= MAX_DIM:
        raise LimitError("feature dimension must be 1..768")
    d = a0.size
    if not isinstance(w, np.ndarray) or w.ndim != 1 or not 1 <= w.size <= d:
        raise LimitError("selected dimension must be 1..feature dimension")
    m = w.size
    if not isinstance(C, np.ndarray) or C.ndim != 2 or not 0 <= C.shape[0] <= MAX_LINES:
        raise LimitError("constraint count must be 0..43")
    n = C.shape[0]
    for name, value in (("a0", a0), ("a1", a1), ("v", v)):
        ctx.array(value, (d,), "<f8", name)
    ctx.array(w, (m,), "<f8", "w")
    ctx.array(C, (n, m), "<f8", "C")
    ctx.array(D, (n, m), "<f8", "D")
    ctx.array(rows, (m,), "<i8", "rows")
    selected = [int(x) for x in rows]
    if any(x < 0 or x >= d for x in selected) or any(x >= y for x, y in zip(selected, selected[1:])):
        raise ValueError("rows must be unique, sorted, and within the matrix")
    ctx.array(old_w1, (d, d), "<f4", "old_w1")
    ctx.array(new_w1, (d, d), "<f4", "new_w1")
    ctx.array(old_w3, (d,), "<f4", "old_w3")
    ctx.array(new_w3, (d,), "<f4", "new_w3")
    if type(u) not in (float, np.float64):
        raise ValueError("u must be stored binary64")
    un, ue = ctx.f64(struct.unpack("<Q", struct.pack("<d", u))[0])
    if not 0 < un <= 1 << ue:
        raise ValueError("u must satisfy 0 < u <= 1")
    return d, m, n, selected, un, ue


def _ideal_vectors(ctx, a0, a1, v, w, C, D, un, ue, m, n):
    a0n, e0 = ctx.vector64(a0)
    a1n, e1 = ctx.vector64(a1)
    vn, ev = ctx.vector64(v)
    wn, ew = ctx.vector64(w)
    cn, ec = ctx.vector64(C)
    dn, ed = ctx.vector64(D)
    if not any(wn):
        raise ValueError("exact head norm must be positive")
    ea = max(e0, e1 + ue)
    an = [ctx.integer((x << (ea - e0)) + ((un * y) << (ea - e1 - ue)))
          for x, y in zip(a0n, a1n)]
    an, ea = ctx.renormalize(an, ea)
    ek = max(ec, ed + ue)
    floor = ctx.integer(FLOOR << ek)
    kn = [0] * m
    for i in range(n):
        for j in range(m):
            ctx.work["constraint_lines_attempted"] += 1
            value = ctx.integer(floor - (cn[i*m+j] << (ek - ec))
                                - ((un * dn[i*m+j]) << (ek - ed - ue)))
            kn[j] = max(kn[j], value)
            ctx.work["constraint_lines_completed"] += 1
    kn, ek = ctx.renormalize(kn, ek)
    return an, ea, vn, ev, wn, ew, kn, ek


def _body(ctx, old, new, selected, vectors):
    an, ea, vn, ev, wn, ew, kn, ek = vectors
    exponent = max(ea + ew, ev + ek, STORE_EXP)
    ctx.integer(1 << (2 * exponent))
    aw_shift, vk_shift = exponent - ea - ew, exponent - ev - ek
    stored, ideal, gap, outside = 0, 0, 0, 0
    unchanged = True
    indices = {row: j for j, row in enumerate(selected)}
    old_bits, new_bits = old.view(np.uint32), new.view(np.uint32)
    for row in range(old.shape[0]):
        j = indices.get(row)
        for i in range(old.shape[1]):
            ctx.work["body_entries_attempted"] += 1
            ob, nb = int(old_bits[row, i]), int(new_bits[row, i])
            delta = ctx.integer(ctx.f32_units(nb) - ctx.f32_units(ob))
            target = 0 if j is None else ctx.integer(
                ((an[i] * wn[j]) << aw_shift) + ((vn[i] * kn[j]) << vk_shift))
            error = ctx.integer((delta << (exponent - STORE_EXP)) - target)
            delta_sq = ctx.integer(delta * delta)
            stored = ctx.integer(stored + delta_sq)
            ideal = ctx.integer(ideal + target * target)
            gap = ctx.integer(gap + error * error)
            if j is None:
                outside = ctx.integer(outside + delta_sq)
                unchanged = unchanged and ob == nb
            else:
                ctx.work["selected_body_entries"] += 1
            ctx.work["body_entries_completed"] += 1
    return {"stored_update_sq": ctx.ratio(stored, 1 << (2 * STORE_EXP)),
            "ideal_update_sq": ctx.ratio(ideal, 1 << (2 * exponent)),
            "storage_gap_sq": ctx.ratio(gap, 1 << (2 * exponent)),
            "unselected_update_sq": ctx.ratio(outside, 1 << (2 * STORE_EXP)),
            "unselected_bitwise_unchanged": unchanged,
            "ideal_and_gap_denominator_exponent": exponent}


def _head(ctx, old, new, selected, wn, ew, un, ue):
    exponent = max(ew, STORE_EXP)
    denominator = ctx.integer(un << exponent)
    denominator_sq = ctx.integer(denominator * denominator)
    scale_numerator = ctx.integer((1 << ue) - un)
    targets = {row: ctx.integer((wn[j] * scale_numerator) << (exponent - ew))
               for j, row in enumerate(selected)}
    stored, ideal, gap, outside = 0, 0, 0, 0
    unchanged = True
    old_bits, new_bits = old.view(np.uint32), new.view(np.uint32)
    for row in range(old.size):
        ctx.work["head_entries_attempted"] += 1
        ob, nb = int(old_bits[row]), int(new_bits[row])
        delta = ctx.integer(ctx.f32_units(nb) - ctx.f32_units(ob))
        target = targets.get(row, 0)
        error = ctx.integer(((delta * un) << (exponent - STORE_EXP)) - target)
        delta_sq = ctx.integer(delta * delta)
        stored = ctx.integer(stored + delta_sq)
        ideal = ctx.integer(ideal + target * target)
        gap = ctx.integer(gap + error * error)
        if row not in targets:
            outside = ctx.integer(outside + delta_sq)
            unchanged = unchanged and ob == nb
        else:
            ctx.work["selected_head_entries"] += 1
        ctx.work["head_entries_completed"] += 1
    return {"stored_update_sq": ctx.ratio(stored, 1 << (2 * STORE_EXP)),
            "ideal_update_sq": ctx.ratio(ideal, denominator_sq),
            "storage_gap_sq": ctx.ratio(gap, denominator_sq),
            "unselected_update_sq": ctx.ratio(outside, 1 << (2 * STORE_EXP)),
            "unselected_bitwise_unchanged": unchanged,
            "common_denominator": denominator}


def _bounds(ctx, stored, ideal, gap):
    norm_s, norm_i, norm_g = [ctx.sqrt_interval(x) for x in (stored, ideal, gap)]
    cross_twice = ctx.rational(stored + ideal - gap)
    if ctx.rational(cross_twice * cross_twice) > ctx.rational(4 * stored * ideal):
        raise ValueError("exact Cauchy/reverse-triangle invariant failed")
    difference = ctx.rational(stored - ideal)
    asymmetric = ctx.rational(2 * norm_i[1] * norm_g[1] + gap)
    symmetric = ctx.rational(norm_g[1] * (norm_s[1] + norm_i[1]))
    energy_bound = min(asymmetric, symmetric)
    if abs(difference) > energy_bound:
        raise ValueError("exact energy-distance invariant failed")
    lower = ctx.rational(max(Fraction(0), norm_i[0] - norm_g[1]) ** 2)
    upper = ctx.rational((norm_i[1] + norm_g[1]) ** 2)
    if not lower <= stored <= upper:
        raise ValueError("stored-energy interval invariant failed")
    return {"stored_norm_interval": norm_s, "ideal_norm_interval": norm_i,
            "gap_norm_interval": norm_g, "norm_distance_upper": norm_g[1],
            "signed_energy_difference": difference,
            "absolute_energy_difference_upper": energy_bound,
            "stored_energy_interval_from_ideal_and_gap": (lower, upper),
            "reverse_triangle_and_cauchy_checked": True, "sqrt_fraction_bits": SQRT_BITS}


def audit_storage_gap(a0, a1, v, w, C, D, u, old_w1, new_w1, old_w3, new_w3, rows,
                      *, expected_proxy_sq=None, trace=None):
    """Read supplied arrays only; never construct a candidate or open model files."""
    ctx = _Context(trace)
    try:
        d, m, n, selected, un, ue = _validate(
            ctx, a0, a1, v, w, C, D, u, old_w1, new_w1, old_w3, new_w3, rows)
        if expected_proxy_sq is not None:
            ctx.rational(expected_proxy_sq)
            if expected_proxy_sq < 0:
                raise ValueError("expected proxy must be nonnegative")
        vectors = _ideal_vectors(ctx, a0, a1, v, w, C, D, un, ue, m, n)
        body = _body(ctx, old_w1, new_w1, selected, vectors)
        head = _head(ctx, old_w3, new_w3, selected, vectors[4], vectors[5], un, ue)
        total = {key: ctx.rational(body[key] + head[key])
                 for key in ("stored_update_sq", "ideal_update_sq", "storage_gap_sq")}
        if expected_proxy_sq is not None and total["ideal_update_sq"] != expected_proxy_sq:
            raise ValueError("exact ideal energy differs from the supplied proxy")
        bounds = _bounds(ctx, total["stored_update_sq"], total["ideal_update_sq"], total["storage_gap_sq"])
        result = {"status": "exact_readonly_storage_gap", "body": body, "head": head,
                  "total": total, "bounds": bounds, "dimensions": {"feature": d, "selected": m, "constraints": n},
                  "u_exact": ctx.ratio(un, 1 << ue), "floor": FLOOR,
                  "audited_blocks": ["base_w1", "base_w3"],
                  "other_parameters_bound_unchanged_here": False,
                  "expected_proxy_checked": expected_proxy_sq is not None,
                  "stored_F32_global_optimality_claimed": False,
                  "caps": {"feature": MAX_DIM, "constraints": MAX_LINES, "integer_bits": MAX_BITS},
                  "work": dict(ctx.work)}
        ctx.trace["completed"] = True
        return result
    except BaseException as exc:
        ctx.trace["error_type"], ctx.trace["error"] = type(exc).__name__, str(exc)
        raise
    finally:
        ctx.trace["status"] = "completed" if ctx.trace["completed"] else "failed"
