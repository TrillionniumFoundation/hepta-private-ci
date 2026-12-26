"""Exact declared-integer counterfactual quality tables; source-only candidate.

No Gaussian/PDF, model, payload composition/serialization or acceptance occurs.
Text admission performs two UTF-8 decodes, explicitly reported in its work row.
The caller must admit retained observed/target/output identities separately.
"""
from fractions import Fraction as F

LENGTHS = (64, 3072, 16000, 12288)
SPANS = (None, 255, 65535, 255)


def _qualities(values):
    if (type(values) is not tuple or len(values) != 4
            or any(type(q) is not F or not 0 <= q <= 1 for q in values)):
        raise ValueError("Four exact admitted quality summaries in [0,1]")
    return values


def _joint(values):
    return sum(values, F()) / 8 + min(values) / 2


def _position(missing, index, size):
    if (type(missing) is not tuple
            or any(type(i) is not int or not 0 <= i < size for i in missing)
            or len(set(missing)) != len(missing)
            or type(index) is not int or index not in missing):
        raise ValueError("One explicitly missing legal index")


def _words(values, size, low, high):
    if (type(values) is not tuple or len(values) != size
            or any(type(x) is not int or not low <= x <= high for x in values)):
        raise ValueError("Complete bounded integer words")


def _codes(codes, low, high):
    if (type(codes) is not tuple or not codes or len(codes) > high - low + 1
            or any(type(code) is not int or not low <= code <= high for code in codes)
            or len(set(codes)) != len(codes)):
        raise ValueError("Explicit distinct legal generated codes")


def numeric_table(qualities, *, mode, values, target, missing, index, codes):
    qualities = _qualities(qualities)
    if type(mode) is not int or mode not in (1, 2, 3):
        raise ValueError("Numeric modality required")
    n, span = LENGTHS[mode], SPANS[mode]
    low, high = (-32768, 32767) if mode == 2 else (0, 255)
    generated_low = -32767 if mode == 2 else 0
    _words(values, n, low, high)
    _words(target, n, low, high)
    _position(missing, index, n)
    if any(not generated_low <= values[j] <= high for j in missing):
        raise ValueError("Missing background word is outside actual generator range")
    _codes(codes, generated_low, high)
    sse = sum((a - b) ** 2 for a, b in zip(values, target))
    if qualities[mode] != 1 - F(sse, n * span * span):
        raise ValueError("Retained numeric quality and declared complete words differ")
    old_error = (values[index] - target[index]) ** 2
    rows = []
    for code in codes:
        new_sse = sse - old_error + (code - target[index]) ** 2
        q = 1 - F(new_sse, n * span * span)
        if not 0 <= q <= 1:
            raise ValueError("Counterfactual quality outside codec range")
        updated = qualities[:mode] + (q,) + qualities[mode + 1:]
        rows.append({"code": code, "quality": q, "gross_quality": _joint(updated),
                     "quality_delta": q - qualities[mode]})
    return {"scope": "declared_integer_counterfactual_not_byte_provenance",
            "mode": mode, "index": index,
            "mode_background_exact": (mode, index, missing, values),
            "baseline_quality": qualities,
            "baseline_gross": _joint(qualities), "rows": tuple(rows),
            "work": {"baseline_sse_samples": n, "counterfactual_scores": len(codes),
                     "model": 0, "media_payload_compositions": 0,
                     "media_serializations": 0, "media_decodes": 0,
                     "utf8_admission_decodes": 0, "exp": 0},
            "hard_acceptance_performed": False}


def _edit_distance(a, b):
    previous = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        row = [i]
        for j, y in enumerate(b, 1):
            row.append(min(row[-1] + 1, previous[j] + 1, previous[j - 1] + (x != y)))
        previous = row
    return previous[-1]


def text_table(qualities, *, values, target, missing, index, codes):
    qualities = _qualities(qualities)
    if type(values) is not tuple or type(target) is not tuple or max(len(values), len(target)) > 63:
        raise ValueError("Actual canonical text extents are at most 63 bytes")
    _words(values, len(values), 0, 255)
    _words(target, len(target), 0, 255)
    bytes(values).decode("utf-8", "strict")
    bytes(target).decode("utf-8", "strict")
    _position(missing, index, len(values))
    if any(not 33 <= values[j] <= 126 for j in missing):
        raise ValueError("Actual missing ASCII background")
    _codes(codes, 33, 126)
    denominator = max(1, len(values), len(target))
    if qualities[0] != 1 - F(_edit_distance(values, target), denominator):
        raise ValueError("Retained text quality differs from declared complete words")
    rows = []
    for code in codes:
        changed = values[:index] + (code,) + values[index + 1:]
        q = 1 - F(_edit_distance(changed, target), denominator)
        updated = (q,) + qualities[1:]
        rows.append({"code": code, "quality": q, "gross_quality": _joint(updated),
                     "quality_delta": q - qualities[0]})
    return {"scope": "declared_integer_counterfactual_not_byte_provenance",
            "mode": 0, "index": index,
            "mode_background_exact": (0, index, missing, values),
            "baseline_quality": qualities,
            "baseline_gross": _joint(qualities), "rows": tuple(rows),
            "work": {"edit_distance_calls": 1 + len(codes),
                     "edit_distance_cells": (1 + len(codes)) * len(values) * len(target),
                     "counterfactual_scores": len(codes), "model": 0,
                     "media_payload_compositions": 0, "media_serializations": 0,
                     "media_decodes": 0, "utf8_admission_decodes": 2, "exp": 0},
            "hard_acceptance_performed": False}


def finite_target_inputs(tables, probabilities, fee):
    if (type(tables) is not tuple or not tables or type(probabilities) is not tuple
            or len(tables) != len(probabilities)
            or any(type(p) is not F or p < 0 for p in probabilities)
            or sum(probabilities, F()) != 1
            or type(fee) is not F or not 0 <= fee <= 1):
        raise ValueError("Explicit fixed joint target law and exact unchanged fee")
    if any(type(table) is not dict
           or table.get("scope") != "declared_integer_counterfactual_not_byte_provenance"
           or type(table.get("rows")) is not tuple or not table["rows"]
           or type(table.get("mode_background_exact")) is not tuple
           for table in tables):
        raise ValueError("Explicit counterfactual table records")
    background = tables[0]["mode_background_exact"]
    if (len(background) != 4
            or any(table["mode_background_exact"] != background for table in tables)):
        raise ValueError("Same declared changed-modality background for every target")
    codes = tuple(row["code"] for row in tables[0]["rows"])
    if any(tuple(row["code"] for row in table["rows"]) != codes for table in tables):
        raise ValueError("Same emitted candidate codes across all target atoms")
    rows = []
    for column, code in enumerate(codes):
        gross = tuple(table["rows"][column]["gross_quality"] for table in tables)
        if any(type(g) is not F or not 0 <= g <= 1 for g in gross):
            raise ValueError("Exact target-conditioned gross quality")
        rows.append({"code": code, "gross_quality_mean_exact":
                     sum((p * g for p, g in zip(probabilities, gross)), F()),
                     "target_net_rewards_exact": tuple(g - fee for g in gross)})
    return {"probabilities_exact": probabilities, "fee_exact": fee, "eta_exact": F(4),
            "mode_background_exact": background, "rows": tuple(rows),
            "work": {"weighted_gross_terms": len(tables) * len(codes),
                     "target_net_subtractions": len(tables) * len(codes),
                     "exp": 0, "model": 0, "media_payload_compositions": 0},
            "external_moment_not_evaluated": True,
            "required_moment_order": "sum_target p*exp(-eta*target_net_reward), never exp of mean",
            "provenance_admission_performed": False}
