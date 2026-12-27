"""Lossless bounded encoding of the exact compiler's per-state traces.

4096-byte shared header plus256 bytes per nonempty family. Duplicated dyadic
H, prefix and denominator fields are reconstructed from the stored shared H,
cache and fixed geometry; numerator bits and every interval remain original.
This is only serialization/word validation, not a new inverse computation.
"""
import struct
from planning_contracts import need, MAX_RANK

MAGIC = b"S147STA1"
SHARED_BYTES, FAMILY_BYTES, ACTIVE = 4096, 256, 95
STATE_BYTES = SHARED_BYTES + ACTIVE * FAMILY_BYTES
NONE_RANK = (1 << 32) - 1
KINDS = {"variable_product": 1, "zero_hidden": 2, "variable_bias_direct": 3,
         "target_illegal": 4, "only_target_legal": 5}
NAMES = {value: key for key, value in KINDS.items()}


def _word(value):
    need(type(value) is int and 0 <= value < 1 << 64 and ((value >> 52) & 2047) != 2047,
         "finite literal binary64 word")
    return value


def _units(word):
    _word(word)
    exponent, fraction = (word >> 52) & 2047, word & ((1 << 52) - 1)
    absolute = fraction if exponent == 0 else ((1 << 52) | fraction) << (exponent - 1)
    return -absolute if word >> 63 else absolute


def _mask(actions):
    need(type(actions) is tuple and actions and list(actions) == sorted(set(actions)) and
         all(type(a) is int and 0 <= a < 6 for a in actions), "original ordered action set")
    return sum(1 << a for a in actions)


def _actions(mask):
    need(type(mask) is int and 1 <= mask <= 63, "nonempty six-bit action set")
    return tuple(a for a in range(6) if mask & (1 << a))


def _put_interval(raw, offset, interval):
    if interval is None:
        pair = NONE_RANK, NONE_RANK
    else:
        need(type(interval) is list and len(interval) == 2 and
             all(type(v) is int for v in interval) and 0 <= interval[0] <= interval[1] <= MAX_RANK,
             "nonempty finite numeric rank interval")
        pair = tuple(interval)
    struct.pack_into("<II", raw, offset, *pair)


def _get_interval(raw, offset):
    lo, hi = struct.unpack_from("<II", raw, offset)
    if (lo, hi) == (NONE_RANK, NONE_RANK):
        return None
    need(0 <= lo <= hi <= MAX_RANK, "canonical finite interval or exact empty sentinel")
    return [lo, hi]


def _geometry(geometry_rows):
    need(type(geometry_rows) is list and len(geometry_rows) == 147,
         "full original geometric declaration")
    result = {}
    for coordinate, row in enumerate(geometry_rows):
        need(row["coordinate"] == coordinate, "original geometry axis")
        if row["original_rank_interval"] is not None:
            result[coordinate] = row["original_rank_interval"]
    need(len(result) == ACTIVE, "95 original nonempty domains")
    return result


def encode_state(record, hidden_words, geometry_rows, geometry_sha256):
    domains = _geometry(geometry_rows)
    need(type(geometry_sha256) is str and len(geometry_sha256) == 64 and
         all(c in "0123456789abcdef" for c in geometry_sha256), "complete geometry byte commitment")
    state = record["state"]
    need(type(state) is int and 0 <= state < 319 and len(hidden_words) == 48,
         "one original state and complete H48")
    inner, outer, legal = _mask(record["inner_actions"]), _mask(record["outer_actions"]), record["mask"]
    need(type(legal) is int and 1 <= legal <= 63 and inner & outer == inner and outer & legal == outer,
         "action-set containment on the original legal mask")
    raw = bytearray(STATE_BYTES)
    struct.pack_into("<8sHHHBBB15x32s", raw, 0, MAGIC, 1, state, ACTIVE,
                     legal, inner, outer, bytes.fromhex(geometry_sha256))
    need(len(record["parent_score_words"]) == 6, "all six literal fixed-parent scores")
    struct.pack_into("<6Q", raw, 64, *(_word(w) for w in record["parent_score_words"]))
    struct.pack_into("<48Q", raw, 112, *(_word(w) for w in hidden_words))
    need(len(record["shared_rows"]) == 3, "complete three-row cache")
    for row, item in enumerate(record["shared_rows"]):
        need(item["row"] == row and item["target"] == row + 1 and
             type(item["target_legal"]) is bool, "original Q-row and action axis")
        winner = item["fixed_winner"]
        need(winner is None or (type(winner) is int and 0 <= winner < 6 and winner != row + 1),
             "fixed competitor or absent")
        products, prefixes, suffix = item["products"], item["prefixes"], item["suffix_thresholds_1_through48"]
        need(len(products) == 48 and len(prefixes) == 49 and
             (suffix is None or len(suffix) == 48), "complete unchanged caches")
        threshold = item["threshold_word"]
        offset = 496 + row * 1176
        struct.pack_into("<8B", raw, offset, row, row + 1, 255 if winner is None else winner,
                         int(item["target_legal"]), int(threshold is not None), int(suffix is not None), 0, 0)
        struct.pack_into("<Q", raw, offset+8, 0 if threshold is None else _word(threshold))
        struct.pack_into("<48Q", raw, offset+16, *(_word(w) for w in products))
        struct.pack_into("<49Q", raw, offset+400, *(_word(w) for w in prefixes))
        struct.pack_into("<48Q", raw, offset+792, *((0,) * 48 if suffix is None else tuple(_word(w) for w in suffix)))
    need([item["coordinate"] for item in record["families"]] == list(domains),
         "all95 families in original coordinate order")
    for number, item in enumerate(record["families"]):
        coordinate, trace = item["coordinate"], item["inverse_trace"]
        need(item["original_domain"] == domains[coordinate], "unchanged geometric range")
        kind = KINDS[trace["kind"]]
        feature = coordinate % 49
        offset = SHARED_BYTES + number * FAMILY_BYTES
        flags, prefix, threshold, numerator = 0, 0, 0, 0
        if kind in (1, 2):
            need(trace["feature"] == feature < 48 and
                 trace["hidden_signed_units1074"] == _units(hidden_words[feature]),
                 "trace H is the original shared H word")
            prefix, threshold = _word(trace["prefix_word"]), _word(trace["product_threshold_word"])
            need(prefix == record["shared_rows"][coordinate // 49]["prefixes"][feature],
                 "trace fixed prefix is the shared original cache")
            if kind == 2:
                need(trace["hidden_signed_units1074"] == 0 and type(trace["accepts"]) is bool,
                     "zero-hidden constant branch")
                flags = int(trace["accepts"]) << 2
            else:
                h = trace["hidden_signed_units1074"]
                need(h != 0 and trace["denominator"] == 2 * abs(h) and
                     trace["direction"] == ("GE" if h > 0 else "LE"),
                     "lossless variable-product denominator and direction")
        elif kind == 3:
            need(feature == 48 and trace["denominator"] == 1 << 1075 and
                 trace["direction"] == "GE", "direct bias cut, not rounded inverse-add replacement")
            prefix, threshold = _word(trace["prefix_word"]), _word(trace["threshold_word"])
            need(prefix == record["shared_rows"][coordinate // 49]["prefixes"][48] and
                 threshold == record["shared_rows"][coordinate // 49]["threshold_word"],
                 "bias trace references the retained shared cache")
        if kind in (1, 3):
            numerator = trace["numerator"]
            need(type(numerator) is int and abs(numerator).bit_length() <= 1617 and
                 type(trace["closed"]) is bool, "complete bounded numerator and open/closed cut")
            flags = int(trace["closed"]) | (int(trace["direction"] == "LE") << 1)
        struct.pack_into("<HBB", raw, offset, coordinate, kind, flags)
        for j, name in enumerate(("target_winning_interval", "inner", "outer")):
            _put_interval(raw, offset+4+8*j, item[name])
        struct.pack_into("<QQ", raw, offset+28, prefix, threshold)
        raw[offset+44:offset+247] = abs(numerator).to_bytes(203, "little")
        raw[offset+247] = int(numerator < 0)
    result = bytes(raw)
    # Independent reverse byte mapping checks every retained field. It does not
    # redo the arithmetic that produced a threshold, numerator or interval.
    decoded, decoded_h = decode_state(result, geometry_rows, geometry_sha256)
    need(decoded == record and decoded_h == tuple(hidden_words),
         "complete trace and shared-H round trip, including signs and all failed intervals")
    return result


def decode_state(raw, geometry_rows, geometry_sha256):
    domains = _geometry(geometry_rows)
    need(type(raw) is bytes and len(raw) == STATE_BYTES, "one complete fixed-size state record")
    magic, version, state, active, legal, inner, outer, digest = struct.unpack_from("<8sHHHBBB15x32s", raw, 0)
    need(magic == MAGIC and version == 1 and active == ACTIVE and state < 319 and
         digest.hex() == geometry_sha256 and raw[17:32] == b"\0" * 15,
         "exact state version, geometry commitment and zero reserved header")
    need(1 <= legal <= 63 and inner & outer == inner and outer & legal == outer,
         "original contained action masks")
    scores = struct.unpack_from("<6Q", raw, 64)
    hidden = struct.unpack_from("<48Q", raw, 112)
    for w in scores + hidden:
        _word(w)
    row_records = []
    for row in range(3):
        offset = 496 + row * 1176
        axis, target, winner, target_legal, has_threshold, has_suffix, r0, r1 = struct.unpack_from("<8B", raw, offset)
        need(axis == row and target == row + 1 and winner in tuple(range(6)) + (255,) and
             winner != target and target_legal in (0, 1) and has_threshold in (0, 1) and
             has_suffix in (0, 1) and r0 == r1 == 0, "canonical cache header")
        threshold = struct.unpack_from("<Q", raw, offset+8)[0]
        products = struct.unpack_from("<48Q", raw, offset+16)
        prefixes = struct.unpack_from("<49Q", raw, offset+400)
        suffix = struct.unpack_from("<48Q", raw, offset+792)
        for w in (threshold,) + products + prefixes + suffix:
            _word(w)
        need(has_threshold or threshold == 0, "absent threshold has canonical zero padding")
        need(has_suffix or suffix == (0,) * 48, "absent suffix has canonical zero padding")
        row_records.append({"row": row, "target": target, "fixed_winner": None if winner == 255 else winner,
            "target_legal": bool(target_legal), "threshold_word": threshold if has_threshold else None,
            "products": products, "prefixes": prefixes,
            "suffix_thresholds_1_through48": suffix if has_suffix else None})
    need(raw[4024:SHARED_BYTES] == b"\0" * (SHARED_BYTES - 4024), "zero shared reserved tail")
    families = []
    for number, expected_coordinate in enumerate(domains):
        offset = SHARED_BYTES + number * FAMILY_BYTES
        coordinate, kind, flags = struct.unpack_from("<HBB", raw, offset)
        need(coordinate == expected_coordinate and kind in NAMES and
             flags <= 7 and raw[offset+248:offset+256] == b"\0" * 8, "canonical family record")
        intervals = [_get_interval(raw, offset+4+8*j) for j in range(3)]
        prefix, threshold = struct.unpack_from("<QQ", raw, offset+28)
        _word(prefix); _word(threshold)
        magnitude = int.from_bytes(raw[offset+44:offset+247], "little")
        sign = raw[offset+247]
        need(magnitude.bit_length() <= 1617 and sign in (0, 1) and (magnitude != 0 or sign == 0),
             "canonical signed integer magnitude without negative integer zero")
        numerator = -magnitude if sign else magnitude
        feature = coordinate % 49
        trace = {"kind": NAMES[kind]}
        if kind in (1, 2):
            need(feature < 48, "variable feature index")
            h = _units(hidden[feature])
            trace.update(feature=feature, prefix_word=prefix, product_threshold_word=threshold,
                         hidden_signed_units1074=h)
            need(prefix == row_records[coordinate // 49]["prefixes"][feature], "exact shared feature prefix")
            if kind == 2:
                need(h == 0 and flags in (0, 4) and numerator == 0, "canonical zero-hidden branch")
                trace["accepts"] = bool(flags & 4)
            else:
                need(h != 0 and flags <= 3 and bool(flags & 2) == (h < 0), "variable product sign")
                trace.update(direction="LE" if flags & 2 else "GE", numerator=numerator,
                             denominator=2*abs(h), closed=bool(flags & 1))
        elif kind == 3:
            need(feature == 48 and flags <= 1 and
                 prefix == row_records[coordinate // 49]["prefixes"][48] and
                 threshold == row_records[coordinate // 49]["threshold_word"], "direct bias record")
            trace.update(prefix_word=prefix, threshold_word=threshold, direction="GE",
                         numerator=numerator, denominator=1 << 1075, closed=bool(flags & 1))
        else:
            need((flags, prefix, threshold, numerator) == (0, 0, 0, 0), "constant branch zero payload")
        families.append({"coordinate": coordinate, "original_domain": list(domains[coordinate]),
            "target_winning_interval": intervals[0], "inner": intervals[1], "outer": intervals[2],
            "inverse_trace": trace})
    return {"state": state, "mask": legal, "inner_actions": _actions(inner), "outer_actions": _actions(outer),
        "parent_score_words": scores, "shared_rows": row_records, "families": families}, hidden
