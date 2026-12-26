"""Eight-row exact score preparation from already generated/scored records.

No bank access or generation. The external adapter binds the actual owner,
all eight completed emissions, target-opening order and fixed tariff. Plain
Row objects alone do not establish any of those provenance facts.
"""
from dataclasses import dataclass
from fractions import Fraction as Q
from hashlib import sha256
from text_replace_distance import ASCII, MAX_BYTES, replacement_table


@dataclass(frozen=True)
class Row:
    observed: bytes
    current: bytes
    target: bytes
    text_q: Q
    other_q: tuple
    fee: Q


def _fraction(value):
    if type(value) is not Q:
        raise TypeError("Exact Fraction score and fee")
    if not 0 <= value <= 1:
        raise ValueError("Score or fixed fee outside [0,1]")
    if max(abs(value.numerator).bit_length(),
           value.denominator.bit_length()) > 256:
        raise ValueError("Input Fraction exceeds256 bits")


def _word(value):
    return str(value.numerator) + "/" + str(value.denominator)


def observed_missing(raw):
    """Input-only Unicode damage positions mapped to actual byte offsets."""
    if type(raw) is not bytes or len(raw) > MAX_BYTES:
        raise TypeError("Bounded observed bytes")
    text = raw.decode("utf-8", "strict")
    offset, missing = 0, []
    for position, character in enumerate(text):
        if position % 2 and not character.isspace():
            if character != "_":
                raise ValueError("Odd nonspace observation must be underscore")
            missing.append(offset)
        offset += len(character.encode("utf-8"))
    if offset != len(raw):
        raise ValueError("Observed UTF-8 byte accounting")
    return tuple(missing)


def admit_rows(rows, position):
    if type(rows) is not tuple or len(rows) != 8:
        raise ValueError("Exactly eight ordered completed training rows")
    if type(position) is not int or not 0 <= position < MAX_BYTES:
        raise ValueError("One explicit pre-frozen byte position")
    masks = []
    for row in rows:
        if type(row) is not Row:
            raise TypeError("Exact Row, not a subclass or mapping")
        if type(row.other_q) is not tuple or len(row.other_q) != 3:
            raise TypeError("Image, audio, video exact qualities in order")
        for raw in (row.observed, row.current, row.target):
            if type(raw) is not bytes or len(raw) > MAX_BYTES:
                raise TypeError("Canonical bounded immutable text bytes")
            raw.decode("utf-8", "strict")
        if len(row.current) != len(row.observed):
            raise ValueError("Input-derived generated extent changed")
        missing = observed_missing(row.observed)
        if position not in missing:
            raise ValueError("Fixed position must be missing in every row")
        hidden = frozenset(missing)
        if any(row.current[k] != byte for k, byte in enumerate(row.observed)
               if k not in hidden):
            raise ValueError("Generated text changed a visible byte")
        if any(row.current[k] not in ASCII for k in missing):
            raise ValueError("Consumed missing text must be ASCII33..126")
        target_text = row.target.decode("utf-8", "strict")
        damaged = "".join(c if c.isspace() or k % 2 == 0 else "_"
                          for k, c in enumerate(target_text))
        if damaged.encode("utf-8") != row.observed:
            raise ValueError("Post-generation target corruption check differs")
        for value in (row.text_q, *row.other_q, row.fee):
            _fraction(value)
        masks.append(missing)
    return tuple(masks)


def _binding(rows):
    return tuple({
        "row": index,
        "observed_sha256": sha256(row.observed).hexdigest(),
        "current_sha256": sha256(row.current).hexdigest(),
        "target_sha256": sha256(row.target).hexdigest(),
        "text_q": _word(row.text_q),
        "other_q": tuple(_word(q) for q in row.other_q),
        "fixed_external_total_fee": _word(row.fee),
    } for index, row in enumerate(rows))


def prepare_scores(rows, position, *, retain):
    """Eight tables, incumbent+94 complete exact score returns; no exp/log.

    retain(tag, data) synchronously preserves complete data before returning.
    Failure propagates without trying another position or target. This API
    cannot authenticate the caller's sink or the original source records.
    """
    if not callable(retain):
        raise TypeError("Explicit retaining callback required")
    retain("cohort_request", {"rows": rows, "position": position})
    masks = admit_rows(rows, position)
    tables = []
    for index, row in enumerate(rows):
        retain("levenshtein_request", {"row": index, "source": row.current,
                "target": row.target, "position": position})
        table = replacement_table(row.current, row.target, position)
        retain("levenshtein_return", {"row": index, "returned": table})
        denominator = max(1, len(row.current), len(row.target))
        if row.text_q != 1 - Q(table["incumbent_distance"], denominator):
            raise ValueError("Saved incumbent text quality differs from raw bytes")
        tables.append(table)
    scores = []
    for ordinal, code in enumerate((None, *ASCII)):
        exact_rows = []
        for index, (row, table) in enumerate(zip(rows, tables)):
            distance = (table["incumbent_distance"] if code is None else
                        table["distances"][code - ASCII[0]])
            payload = (row.current if code is None else
                       row.current[:position] + bytes((code,)) +
                       row.current[position + 1:])
            quality = 1 - Q(distance, max(1, len(payload), len(row.target)))
            all_q = (quality, *row.other_q)
            gross = sum(all_q, Q()) / 8 + min(all_q) / 2
            exact_rows.append({
                "row": index, "text_payload": payload,
                "text_payload_sha256": sha256(payload).hexdigest(),
                "text_distance": distance, "text_q": quality,
                "other_q": row.other_q, "joint": gross, "fee": row.fee,
                "net": gross - row.fee,
                "exp_argument_exact": -4 * (gross - row.fee),
                "old_code": row.current[position], "new_code": code,
            })
        returned = {"ordinal": ordinal, "code": code,
                    "exact_rows": tuple(exact_rows)}
        retain("exact_candidate_return", returned)
        scores.append(returned)
    result = {
        "schema": "natural400.fixed-text-coordinate.exact-cohort.v1",
        "position": position, "rows_binding": _binding(rows),
        "input_only_missing": masks, "tables": tuple(tables),
        "scores": tuple(scores), "context_weight": Q(1, 8), "eta": 4,
        "table_returns": len(tables), "candidate_returns": len(scores),
        "exact_scored_rows": sum(len(s["exact_rows"]) for s in scores),
        "dp_cells": sum(t["work"]["dp_cells"] for t in tables),
        "position_search_performed": False,
        "model_or_codec_calls": 0, "head_edits": 0,
    }
    retain("exact_cohort_return", result)
    return result
