"""State geometry only; exact rational statistics for stored F32 words."""
from collections.abc import Mapping
from dataclasses import fields, is_dataclass
from fractions import Fraction as F
import hashlib
import math
import numpy as np

CONTEXTS = tuple(range(8, 16))


def pack(value):
    if isinstance(value, np.ndarray):
        if not np.isfinite(value).all():
            raise ArithmeticError("Nonfinite retained array")
        raw = value.tobytes(order="C")
        return dict(dtype=value.dtype.str, shape=list(value.shape),
                    words_hex=raw.hex(), sha256=hashlib.sha256(raw).hexdigest())
    if is_dataclass(value):
        return dict(type=type(value).__name__, fields={
            f.name: pack(getattr(value, f.name)) for f in fields(value)
            if f.name not in ("owner", "engine")})
    if isinstance(value, Mapping):
        return {str(k): pack(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [pack(v) for v in value]
    if isinstance(value, np.generic):
        return pack(value.item())
    if type(value) is float and not math.isfinite(value):
        raise ArithmeticError("Nonfinite retained scalar")
    if value is None or type(value) in (str, int, float, bool):
        return value
    raise TypeError("No implicit serialization of model objects")


def pair(q):
    return [str(q.numerator), str(q.denominator)]


def compare_words(actual, historical):
    a = np.asarray(actual)
    h = np.asarray(historical)
    if a.dtype != np.float32 or h.dtype != np.float32 or a.shape != h.shape:
        raise ValueError("Comparable F32 layouts required")
    aw, hw = a.astype("<f4", copy=False).tobytes(), h.astype("<f4", copy=False).tobytes()
    x = np.frombuffer(aw, "<u4")
    y = np.frombuffer(hw, "<u4")
    return dict(words_equal=aw == hw, total_words=len(x),
                differing_word_indices=np.flatnonzero(x != y).tolist(),
                actual_sha256=hashlib.sha256(aw).hexdigest(),
                historical_sha256=hashlib.sha256(hw).hexdigest(),
                max_absolute_difference=float(np.max(np.abs(a.astype(np.float64)-h.astype(np.float64)))),
                original_words_replaced=False)


def numeric_geometry(matrix):
    z = np.asarray(matrix, np.float64)
    if z.shape != (8, 16) or not np.isfinite(z).all():
        raise ValueError("Eight fixed contexts and sixteen finite coordinates required")
    mean = z.mean(axis=0)
    centered = z-mean
    augmented = np.column_stack((z, np.ones(8)))
    records = []
    for i in range(8):
        for j in range(i+1, 8):
            delta = z[i]-z[j]
            l1 = float(np.sum(np.abs(delta)))
            l2_squared = float(delta @ delta)
            records.append(dict(contexts=[CONTEXTS[i], CONTEXTS[j]], l1=l1,
                l2_squared=l2_squared, l2=math.sqrt(l2_squared),
                box4_pair_margin_necessary_upper=4*l1))
    energy = float(np.sum(centered*centered)/8)
    return dict(arithmetic="binary64 numerical reductions; not exact-real certificates",
                matrix=pack(z), mean=pack(mean),
                augmented_gram=pack(augmented.T @ augmented),
                centered_energy_per_context=energy, pairs=records)


def exact_f32_geometry(matrix):
    z = np.asarray(matrix)
    if z.dtype != np.float32 or z.shape != (8, 16) or not np.isfinite(z).all():
        raise ValueError("Exact geometry requires the actual finite F32 words")
    rows = [[F.from_float(float(v)) for v in row] for row in z]
    mean = [sum(row[k] for row in rows)/8 for k in range(16)]
    augmented = [row+[F(1)] for row in rows]
    gram = [[sum(row[k]*row[l] for row in augmented)
             for l in range(17)] for k in range(17)]
    energy = sum((row[k]-mean[k])**2 for row in rows for k in range(16))/8
    records = []
    for i in range(8):
        for j in range(i+1, 8):
            delta = [a-b for a, b in zip(rows[i], rows[j])]
            l1 = sum(abs(v) for v in delta)
            l2_squared = sum(v*v for v in delta)
            records.append(dict(contexts=[CONTEXTS[i], CONTEXTS[j]],
                l1=pair(l1), l2_squared=pair(l2_squared),
                l2_numerical=math.sqrt(float(l2_squared)),
                box4_pair_margin_necessary_upper=pair(4*l1)))
    return dict(arithmetic="exact rational values of retained F32 words",
                matrix=pack(z), mean=[pair(v) for v in mean],
                augmented_gram=[[pair(v) for v in row] for row in gram],
                centered_energy_per_context=pair(energy), pairs=records)


def geometry_record(name, matrix, root):
    if np.asarray(matrix).dtype == np.float32:
        result = exact_f32_geometry(matrix)
        root_result = exact_f32_geometry(root)
        energy = F(*map(int, result["centered_energy_per_context"]))
        root_energy = F(*map(int, root_result["centered_energy_per_context"]))
        ratio = None if root_energy == 0 else pair(energy/root_energy)
    else:
        result = numeric_geometry(matrix)
        root_result = numeric_geometry(root)
        energy = result["centered_energy_per_context"]
        root_energy = root_result["centered_energy_per_context"]
        ratio = None if root_energy == 0 else energy/root_energy
    result.update(name=name, context_order=list(CONTEXTS),
                  ratio_to_same_new_root_centered_energy=ratio,
                  zero_root_energy=root_energy == 0,
                  pair_margin_scope="ideal real affine head with box 4, different labels; no label or head evaluated",
                  semantic_quality_claimed=False)
    return result
