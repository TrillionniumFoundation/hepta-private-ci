"""Exact finite-word arithmetic for F32 edits applied to BF16 models."""
from fractions import Fraction
import hashlib
import math
import numpy as np

PRIME = 65521
assert all(PRIME % d for d in range(2, math.isqrt(PRIME) + 1))


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def round_bf16(words):
    words = np.asarray(words, dtype="<u4")
    assert np.all((words & 0x7F800000) != 0x7F800000)
    return ((words.astype(np.uint64) + 0x7FFF + ((words >> 16) & 1)) >> 16).astype("<u2")


def finite_bf16(words):
    return bool(np.all((np.asarray(words, dtype="<u2") & 0x7F80) != 0x7F80))


def numeric_difference(left, right, bits):
    left, right = np.asarray(left), np.asarray(right)
    assert left.shape == right.shape
    mask = (1 << (bits - 1)) - 1
    both_zero = ((left & mask) == 0) & ((right & mask) == 0)
    return (left != right) & ~both_zero


def bf16_components(words):
    words = np.asarray(words, dtype="<u2").reshape(-1)
    assert finite_bf16(words)
    exponent = ((words >> 7) & 255).astype(np.int64)
    mantissa = (words & 127).astype(np.int64) + 128 * (exponent != 0)
    mantissa = np.where((words & 0x8000) != 0, -mantissa, mantissa)
    return mantissa, np.maximum(exponent, 1) - 134


def exact_bf16_inner(left, right):
    """Exact dyadic dot; all signed integer bucket sums stay below 2**53."""
    lm, le = bf16_components(left)
    rm, re = bf16_components(right)
    assert lm.shape == rm.shape and len(lm) * 255 * 255 < 2**53
    exponents = le + re
    minimum = int(exponents.min()) if len(exponents) else 0
    buckets = np.bincount(exponents - minimum, weights=(lm * rm).astype(np.float64))
    accumulator = 0
    for i, bucket in enumerate(buckets):
        assert math.isfinite(float(bucket)) and bucket == int(bucket)
        accumulator += int(bucket) << i
    return Fraction(accumulator << minimum) if minimum >= 0 else Fraction(accumulator, 1 << -minimum)


def exact_distance(base, candidate):
    base_squared = exact_bf16_inner(base, base)
    candidate_squared = exact_bf16_inner(candidate, candidate)
    cross = exact_bf16_inner(base, candidate)
    delta_squared = base_squared + candidate_squared - 2 * cross
    assert base_squared > 0 and delta_squared >= 0
    ratio_squared = delta_squared / base_squared
    return {"base_squared_exact":str(base_squared), "candidate_squared_exact":str(candidate_squared),
            "delta_squared_exact":str(delta_squared), "relative_squared_exact":str(ratio_squared),
            "relative_frobenius_approx":math.sqrt(float(ratio_squared))}


def word_mod(words, width):
    words = np.asarray(words)
    if width == 16:
        frac_bits, bias, emask, smask = 7, 127, 255, 0x8000
    else:
        assert width == 32
        frac_bits, bias, emask, smask = 23, 127, 255, 0x80000000
    e = ((words >> frac_bits) & emask).astype(np.int64)
    assert np.all(e != emask)
    mant = (words & ((1 << frac_bits) - 1)).astype(np.int64) + (1 << frac_bits) * (e != 0)
    mant = np.where((words & smask) != 0, -mant, mant)
    exponent = np.maximum(e, 1) - bias - frac_bits
    powers = {int(x):pow(2, int(x), PRIME) for x in np.unique(exponent)}
    factors = np.asarray([powers[int(x)] for x in exponent.reshape(-1)],dtype=np.int64).reshape(words.shape)
    assert (1 << (frac_bits + 1)) * PRIME < 2**63
    return (mant * factors) % PRIME


def rank_and_pivots(matrix):
    a = np.asarray(matrix, dtype=np.int64).copy() % PRIME
    assert a.ndim == 2 and max(a.shape,default=0) <= 64
    identities = list(range(len(a)))
    selected_rows, selected_cols = [], []
    rank = 0
    for col in range(a.shape[1]):
        available = np.flatnonzero(a[rank:, col])
        if not len(available):
            continue
        pivot = rank + int(available[0])
        a[[rank,pivot]] = a[[pivot,rank]]
        identities[rank],identities[pivot] = identities[pivot],identities[rank]
        selected_rows.append(identities[rank]); selected_cols.append(col)
        a[rank] = a[rank] * pow(int(a[rank,col]), -1, PRIME) % PRIME
        if rank + 1 < len(a):
            a[rank+1:] = (a[rank+1:] - a[rank+1:,col,None] * a[rank]) % PRIME
        rank += 1
        if rank == len(a):
            break
    return rank, selected_rows, selected_cols


def determinant(matrix):
    a = np.asarray(matrix,dtype=np.int64).copy() % PRIME
    assert a.ndim == 2 and a.shape[0] == a.shape[1] and a.shape[0] <= 64
    det = 1
    for j in range(len(a)):
        available = np.flatnonzero(a[j:,j])
        if not len(available): return 0
        pivot = j + int(available[0])
        if pivot != j:
            a[[j,pivot]] = a[[pivot,j]]
            det = -det
        value = int(a[j,j]);det = det * value % PRIME
        a[j] = a[j] * pow(value,-1,PRIME) % PRIME
        if j + 1 < len(a):
            a[j+1:] = (a[j+1:] - a[j+1:,j,None] * a[j]) % PRIME
    return det % PRIME


def rank_certificate(base, raw, cast):
    assert base.shape == raw.shape == cast.shape and base.ndim == 2
    changed = numeric_difference(base,cast,16)
    rows = np.flatnonzero(np.any(changed,axis=1))[:64]
    cols = np.flatnonzero(np.any(changed,axis=0))[:64]
    ix = np.ix_(rows,cols)
    base_minor,raw_minor,cast_minor = base[ix],raw[ix],cast[ix]
    reference = word_mod(base_minor,16)
    arrays = {"row_indices":rows,"column_indices":cols,"base_bf16":base_minor,
              "published_f32":raw_minor,"effective_bf16":cast_minor}
    result = {"prime":PRIME,"minor_selection":"first at most64 nonzero effective-update rows and columns in original order",
              "minor_shape":[len(rows),len(cols)],"rank_bound_scope":"exact dyadic matrix over Q, hence over R; a lower bound only"}
    for name,words,width in (("published_F32_minus_base",raw_minor,32),("effective_BF16_minus_base",cast_minor,16)):
        matrix = (word_mod(words,width)-reference) % PRIME
        rank,r,c = rank_and_pivots(matrix)
        square = matrix[np.ix_(r,c)]
        det = determinant(square)
        assert det != 0
        arrays[name+"_mod_prime"] = matrix
        arrays[name+"_pivot_rows"] = np.asarray(r,dtype="<i8")
        arrays[name+"_pivot_columns"] = np.asarray(c,dtype="<i8")
        result[name] = {"certified_rank_at_least":rank,"witness_determinant_mod_prime":det,
                       "matrix_mod_prime_sha256":sha(matrix.astype("<i8").tobytes())}
    return result,arrays
