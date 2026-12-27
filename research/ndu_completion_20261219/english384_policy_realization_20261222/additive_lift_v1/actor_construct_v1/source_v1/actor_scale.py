"""One common positive dyadic scale; no Reader candidate search."""
import math
from english_pair_math import Q24, f64words, need
from english_pair_fit import quantized_critic
from actor_gram import dyadic

MAX_SCALE_EXPONENT = 63


class ReadOnlyColumns:
    def __init__(self, columns):
        need(len(columns) == 4 and all(len(c) == 801 for c in columns),
             "four complete affine columns")
        self.columns = columns

    def __getitem__(self, key):
        span, action = key
        need(type(span) is slice and type(action) is int and 0 <= action < 4,
             "original quantizer column access")
        return self.columns[action][span]


def constraints(column):
    p, d = dyadic(column)
    side = [sum(v * v for v in p[s * 384:(s + 1) * 384]) for s in range(2)]
    l1, bias = sum(abs(v) for v in p[768:800]), abs(p[800])
    return {"side_squared_numerators": [str(v) for v in side],
            "denominator_squared": str(d * d), "control_l1_numerator": str(l1),
            "bias_abs_numerator": str(bias), "denominator": str(d),
            "passed": all(64 * v <= d * d for v in side)
                      and 2 * l1 <= d and 8 * bias <= d}


def select_scale(raw_columns, rows, tick, record):
    need(len(rows) == 240 and not record, "one fixed scale selection")
    grids = [dyadic(c) for c in raw_columns]
    sums = [sum(abs(v) for v in row["x"]) for row in rows]
    affine = []
    for row in rows:
        tick()
        affine.append([sum(p[j] * row["x"][j] for j in range(800))
                       + p[800] * Q24 for p, _ in grids])
    record.update(complete=False, attempts=[], chosen_exponent=None,
                  exact_affine_multiplications=240 * 800 * 4,
                  native_reader_trials=0, shared_positive_scale=True)
    for exponent in range(MAX_SCALE_EXPONENT + 1):
        tick()
        columns = [[0.0 if v == 0.0 else math.ldexp(v, -exponent) for v in col]
                   for col in raw_columns]
        common_exact = True
        for old, new in zip(raw_columns, columns):
            for x, y in zip(old, new):
                xn, xd = x.as_integer_ratio()
                yn, yd = y.as_integer_ratio()
                common_exact &= yn * xd * (1 << exponent) == xn * yd
        checked = [constraints(c) for c in columns]
        clip_safe = all(
            2 * Q24 * abs(affine[i][a])
            <= (Q24 * Q24 // 8 - 4 * Q24 - sums[i]) * (grids[a][1] << exponent)
            for i in range(240) for a in range(4))
        attempt = {"exponent": exponent, "exact_common_scale": common_exact,
                   "master_C": checked, "strict_clip_geometry": clip_safe,
                   "quantizer_passed": False, "quantizer_error": None}
        record["attempts"].append(attempt)
        if not common_exact or not all(c["passed"] for c in checked) or not clip_safe:
            continue
        try:
            model = quantized_critic(ReadOnlyColumns(columns), [c[800] for c in columns])
        except ValueError as exc:
            attempt["quantizer_error"] = str(exc)
            continue
        attempt["quantizer_passed"] = True
        record.update(complete=True, chosen_exponent=exponent,
                      master_columns_f64_le=[f64words(c) for c in columns],
                      ideal_affine_tick_numerators=[[str(v) for v in row] for row in affine],
                      ideal_affine_tick_denominators=[str(d << exponent) for _, d in grids],
                      maximum_error_ticks={"numerator": str(max(sums) + 4 * Q24),
                                           "denominator": str(2 * Q24)})
        return columns, model
    raise ValueError("bounded positive scaling exhausted; native feasibility remains unknown")
