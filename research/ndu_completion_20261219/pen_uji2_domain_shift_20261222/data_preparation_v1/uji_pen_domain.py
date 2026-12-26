"""UCI UJIpenchars2 -> fixed PEN-byte domain profile, source-only proposal.

Reads supplied bytes only. No network, files, model, training, labels in inference,
or claim of exact equivalence to the historical Pendigits preprocessor.
"""
import hashlib
import json
import re
from decimal import (Decimal, Context, localcontext, ROUND_HALF_EVEN,
                     InvalidOperation, DivisionByZero, Overflow)

TEXT_CAP = 16 * 1024 * 1024
LINE_CAP = 2 * 1024 * 1024
POINTS_PER_STROKE = 65536
TOTAL_POINTS_CAP = 2000000
PROFILE = "UJI2-PEN8-D80-YUP-DRAWN-ARC-V1"
PAIR_DOMAIN = b"hepta-uji2-tst-digit-pairs-v1\x00"
SESSION = re.compile(r"(trn|tst)_(UJI|UPV)_W([0-9]{1,2})-(01|02)\Z")
INTEGER = re.compile(r"[+-]?[0-9]{1,10}\Z")


def need(ok, label):
    if not ok:
        raise ValueError(label)


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")


def pin(raw, expected):
    need(type(expected) is dict and set(expected) == {"bytes", "sha256"},
         "explicit_complete_member_pin")
    need(type(expected["bytes"]) is int and 0 < expected["bytes"] <= TEXT_CAP
         and type(expected["sha256"]) is str
         and re.fullmatch(r"[0-9a-f]{64}", expected["sha256"]) is not None,
         "nonempty_frozen_member_identity")
    need(type(raw) is bytes and len(raw) == expected["bytes"]
         and hashlib.sha256(raw).hexdigest() == expected["sha256"], "member_bytes_SHA")


def _integer(token):
    need(INTEGER.fullmatch(token) is not None, "signed_integer_coordinate")
    value = int(token)
    need(-(1 << 31) <= value < (1 << 31), "bounded_coordinate")
    return value


def records(raw, checkpoint, work):
    """Grammar-only stream. The production admission below enforces the whole roster."""
    need(type(raw) is bytes and 0 < len(raw) <= TEXT_CAP, "bounded_UTF8_member")
    body = raw[3:] if raw.startswith(b"\xef\xbb\xbf") else raw
    work["UTF8_BOM"] = len(raw) != len(body)
    lines = body.decode("utf-8", errors="strict").splitlines()
    need(all(len(s.encode("utf-8")) <= LINE_CAP for s in lines), "bounded_line")
    clean = [(i + 1, s.strip()) for i, s in enumerate(lines)
             if s.strip() and not s.lstrip().startswith("//")]
    at = ordinal = 0
    while at < len(clean):
        checkpoint()
        line, head = clean[at]
        fields = head.split()
        need(len(fields) == 3 and fields[0] == "WORD" and len(fields[1]) == 1,
             "literal_character_header")
        match = SESSION.fullmatch(fields[2])
        need(match is not None and 1 <= int(match[3]) <= 60, "writer_session_identity")
        need(at + 1 < len(clean), "complete_stroke_count")
        count = clean[at + 1][1].split()
        need(len(count) == 2 and count[0] == "NUMSTROKES"
             and count[1].isascii() and count[1].isdecimal()
             and len(count[1]) == 1, "stroke_count_syntax")
        nstroke = int(count[1])
        need(1 <= nstroke <= 5 and at + 2 + nstroke <= len(clean), "complete_strokes")
        strokes = []
        for offset in range(nstroke):
            checkpoint()
            tokens = clean[at + 2 + offset][1].split()
            need(len(tokens) >= 3 and tokens[0] == "POINTS" and tokens[2] == "#"
                 and tokens[1].isascii() and tokens[1].isdecimal()
                 and len(tokens[1]) <= 5, "point_count_syntax")
            n = int(tokens[1])
            need(1 <= n <= POINTS_PER_STROKE and len(tokens) == 3 + 2*n,
                 "complete_declared_points")
            need(work["points"] + n <= TOTAL_POINTS_CAP, "global_point_cap")
            work["points"] += n
            points = [(_integer(tokens[3 + 2*j]), _integer(tokens[4 + 2*j]))
                      for j in range(n)]
            strokes.append(points)
        work["samples"] += 1
        need(work["samples"] <= 11640, "global_sample_cap")
        yield dict(ordinal=ordinal, line=line, character=fields[1], session=fields[2],
                   partition=match[1], site=match[2], writer=int(match[3]),
                   repetition=int(match[4]), strokes=strokes)
        ordinal += 1
        at += 2 + nstroke


def pen8(strokes, checkpoint, work):
    """Declared D80 conversion, not a learned projection or old-processor bit proof.

    Pen-up gaps have zero arc measure. Zero-length strokes add no sample positions.
    At an arc boundary the preceding positive segment is used. Y is explicitly flipped.
    """
    need(type(strokes) is list and 1 <= len(strokes) <= 5, "bounded_stroke_sequence")
    flat = []
    for stroke in strokes:
        need(type(stroke) is list and 1 <= len(stroke) <= POINTS_PER_STROKE,
             "nonempty_stroke")
        need(all(type(p) in (tuple, list) and len(p) == 2
                 and all(type(v) is int and -(1 << 31) <= v < (1 << 31) for v in p)
                 for p in stroke), "integer_points")
        flat.extend(stroke)
    xmin = min(x for x, _ in flat); xmax = max(x for x, _ in flat)
    ymin = min(y for _, y in flat); ymax = max(y for _, y in flat)
    diameter = max(xmax - xmin, ymax - ymin)
    need(diameter > 0, "positive_bbox_extent")
    fixed_context = Context(prec=80, rounding=ROUND_HALF_EVEN,
                            Emin=-999999, Emax=999999, capitals=1, clamp=0,
                            flags=[], traps=[InvalidOperation, DivisionByZero, Overflow])
    with localcontext(fixed_context):
        segments = []
        total = Decimal(0)
        for stroke in strokes:
            for a, b in zip(stroke, stroke[1:]):
                checkpoint()
                work["edge_checks"] += 1
                dx, dy = b[0] - a[0], b[1] - a[1]
                squared = dx*dx + dy*dy
                if squared == 0:
                    work["zero_edges"] += 1
                    continue
                work["sqrt_calls"] += 1
                length = Decimal(squared).sqrt()
                start = total
                work["arc_additions"] += 1
                total = total + length
                need(length.is_finite() and length > 0 and total.is_finite() and total > start,
                     "finite_positive_arc")
                segments.append((a, b, start, total, length))
        need(bool(segments) and total > 0, "positive_drawn_arc")
        out = []
        segment_index = 0
        sampled_segments = []
        for j in range(8):
            checkpoint()
            target = (Decimal(0) if j == 0 else total if j == 7
                      else total * Decimal(j) / Decimal(7))
            while segment_index + 1 < len(segments) and target > segments[segment_index][3]:
                segment_index += 1
            a, b, start, end, length = segments[segment_index]
            fraction = (target - start) / (end - start)
            need(Decimal(0) <= fraction <= Decimal(1), "sample_within_positive_segment")
            x = Decimal(a[0]) + fraction * Decimal(b[0] - a[0])
            y = Decimal(a[1]) + fraction * Decimal(b[1] - a[1])
            # Same scale for both axes; no centering padding or site-trained scale.
            xn = Decimal(100) * (x - Decimal(xmin)) / Decimal(diameter)
            yn = Decimal(100) * (Decimal(ymax) - y) / Decimal(diameter)
            for value in (xn, yn):
                need(value.is_finite(), "finite_normalized_coordinate")
                q = int(value.to_integral_value(rounding=ROUND_HALF_EVEN))
                need(0 <= q <= 100, "quantized_coordinate_range_no_saturation")
                out.append(q)
                work["quantized_coordinates"] += 1
            sampled_segments.append(segment_index)
            work["sampled_positions"] += 1
        return bytes(out), dict(bbox=[xmin, ymin, xmax, ymax], scale_denominator=diameter,
                                positive_segments=len(segments), drawn_arc=str(total),
                                sampled_segments=sampled_segments)


def prepare(raw, expected_pin, checkpoint, work):
    """All official tst digits, exactly400; no train/cal, no outcome-based exclusion."""
    need(type(work) is dict and not work and callable(checkpoint), "fresh_data_work")
    work.update(samples=0, points=0, selected_digits=0, edge_checks=0, zero_edges=0,
                sqrt_calls=0, arc_additions=0, sampled_positions=0,
                quantized_coordinates=0, model_calls=0, fit_calls=0, exp_calls=0,
                complete=False, first_error=None)
    try:
        pin(raw, expected_pin)
        seen = set()
        writers = {}
        groups = {}
        for record in records(raw, checkpoint, work):
            writer = (record["partition"], record["site"], record["writer"])
            canonical_session = (writer, record["repetition"])
            sample = (canonical_session, record["character"])
            need(sample not in seen, "unique_session_character")
            seen.add(sample)
            w = writers.setdefault(writer, {1: set(), 2: set()})
            w[record["repetition"]].add(record["character"])
            if record["partition"] == "tst" and record["character"] in "0123456789":
                payload, geometry = pen8(record["strokes"], checkpoint, work)
                order_key = hashlib.sha256(PAIR_DOMAIN + record["session"].encode("ascii")
                                           + b"\x00" + record["ordinal"].to_bytes(4, "little")).digest()
                groups.setdefault(canonical_session, []).append(
                    dict(key=order_key, payload=payload, label=int(record["character"]),
                         ordinal=record["ordinal"], line=record["line"],
                         session=record["session"], geometry=geometry))
                work["selected_digits"] += 1
        need(work["samples"] == 11640 and len(writers) == 60
             and {w[2] for w in writers} == set(range(1, 61)), "complete_declared_roster")
        basic = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789")
        lexicons = []
        for repetitions in writers.values():
            for lexicon in repetitions.values():
                need(len(lexicon) == 97 and basic <= lexicon, "complete_session_lexicon")
                lexicons.append(lexicon)
        need(all(x == lexicons[0] for x in lexicons), "same_global_lexicon")
        site_counts = {(part, site): sum(w[:2] == (part, site) for w in writers)
                       for part in ("trn", "tst") for site in ("UJI", "UPV")}
        need(site_counts == {("trn", "UJI"): 11, ("trn", "UPV"): 29,
                             ("tst", "UJI"): 5, ("tst", "UPV"): 15},
             "fixed_official_writer_partition")
        need(len(groups) == 40 and work["selected_digits"] == 400,
             "all_tst_digit_sessions")
        inference, scoring, identities = [], [], []
        for session in sorted(groups):
            rows = sorted(groups[session], key=lambda x: (x["key"], x["ordinal"]))
            need(len(rows) == 10 and {r["label"] for r in rows} == set(range(10)),
                 "one_each_digit_per_selected_session")
            for at in range(0, 10, 2):
                pair = rows[at:at + 2]
                inference.append([list(r["payload"]) for r in pair])
                scoring.append([r["label"] for r in pair])
                identities.append([dict(session=r["session"], ordinal=r["ordinal"],
                                        source_line=r["line"],
                                        payload_sha256=hashlib.sha256(r["payload"]).hexdigest(),
                                        geometry=r["geometry"]) for r in pair])
        need(len(inference) == len(scoring) == len(identities) == 200, "fixed_pairs")
        work["complete"] = True
        receipt = dict(schema="hepta.uji2.pen-domain.v1", profile=PROFILE,
                       source_member=expected_pin.copy(), pairs=200, digit_rows=400,
                       identities=identities,
                       inference_sha256=hashlib.sha256(canonical(inference)).hexdigest(),
                       scoring_sha256=hashlib.sha256(canonical(scoring)).hexdigest(),
                       new_model_calls=0, new_fit_calls=0, new_exp_calls=0,
                       labels_in_inference=False, real_acquisition_timing=False,
                       original_PEN_preprocessor_exact_equivalence=False,
                       original_PEN_payload_collisions=None,
                       HEADS=None, RISK=None, independent_generalization_passed=None)
        return dict(inference=inference, scoring=scoring, receipt=receipt)
    except Exception as error:
        work["first_error"] = dict(type=type(error).__name__, message=str(error))
        raise
