"""Exact integer routing only; no model, float conversion, file or network I/O."""
import hashlib
import struct

DIM = 128
TEACHERS = 12
PROTECTORS = 64
QMAX = 1 << 24
DISTMAX = 1 << 57
RMAX = 1 << 55
PATCH_SHA = "3b02be7c8a3504e9b51f84e45128973757061883c976f5b83a06f52c9b62d4a7"
RULE_SHA = "4d408add4bf6764dd6daeea5272c6fe1ca68f3900f3ee6f39b815ea152acad01"
BODY_BYTES = 7776


class GateError(ValueError):
    def __init__(self, code, detail=None):
        super().__init__(code)
        self.code, self.detail = code, detail


def need(condition, code, detail=None):
    if not condition:
        raise GateError(code, detail)


def identity(raw):
    need(type(raw) is bytes, "BYTES_REQUIRED")
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def begin(trace, phase):
    need(type(trace) is dict and not trace, "EMPTY_TRACE_REQUIRED")
    need(phase in ("construct", "replay"), "PHASE")
    trace.update(schema="pft.cell-gate.integer-trace.v1", phase=phase,
                 status="entered", f32_words_attempted=0, f32_words_decoded=0,
                 f32_words_quantized=0, vectors_attempted=0,
                 vectors_quantized=0, distance_pairs_attempted=0,
                 distance_pairs_completed=0, distance_coordinates_attempted=0,
                 distance_coordinates_completed=0, explicit_distance_arithmetic=0,
                 radius_divisions=0, minimum_comparisons=0, query_ball_comparisons=0, queries_attempted=0, queries_returned=0,
                 finite_fallbacks=0, domain_fallbacks=0, rounding_branches={},
                 maximum_distance_integer_bit_length=0, model_calls=0,
                 floating_point_arithmetic=0, native_gated_module_executed=False)


def bump(trace, key, amount=1, cap=None):
    value = trace.get(key, 0) + amount
    need(type(amount) is int and amount >= 0 and
         (cap is None or value <= cap), "WORK_CAP", {"counter": key})
    trace[key] = value


def branch(trace, name):
    counts = trace["rounding_branches"]
    counts[name] = counts.get(name, 0) + 1


def quantize_vector(raw, trace):
    need(type(raw) is bytes and len(raw) == 512, "HIDDEN_RAW_SHAPE")
    bump(trace, "vectors_attempted", cap=76)
    answer = []
    for index in range(DIM):
        bump(trace, "f32_words_attempted", cap=9728)
        word = int.from_bytes(raw[4*index:4*index+4], "little", signed=False)
        bump(trace, "f32_words_decoded")
        magnitude = word & 0x7fffffff
        if magnitude >= 0x7f800000:
            return None, {"reason": "nonfinite", "index": index,
                          "raw_word_hex": format(word, "08x")}
        if magnitude > 0x43800000:
            return None, {"reason": "outside_abs_256", "index": index,
                          "raw_word_hex": format(word, "08x")}
        exponent, fraction = (word >> 23) & 255, word & 0x7fffff
        if exponent == 0:
            rounded = 0
            branch(trace, "signed_zero" if fraction == 0 else "subnormal_zero")
        else:
            significand, shift = (1 << 23) + fraction, exponent - 134
            if shift >= 0:
                need(shift <= 1, "LEFT_SHIFT_BOUND")
                rounded = significand << shift
                branch(trace, "exact_left_or_zero_shift")
            else:
                n = -shift
                if n >= 25:
                    rounded = 0
                    branch(trace, "right_shift_at_least25_zero")
                else:
                    need(1 <= n <= 24, "RIGHT_SHIFT_BOUND")
                    rounded = significand >> n
                    remainder = significand - (rounded << n)
                    half = 1 << (n-1)
                    increment = remainder > half or (remainder == half and rounded & 1)
                    if increment:
                        rounded += 1
                    branch(trace, "half_even_up" if remainder == half and increment else
                           "half_even_down" if remainder == half else
                           "above_half" if increment else "below_half")
        value = -rounded if word >> 31 else rounded
        need(-QMAX <= value <= QMAX, "QUANTIZED_RANGE")
        answer.append(value)
        bump(trace, "f32_words_quantized")
    bump(trace, "vectors_quantized")
    return tuple(answer), None


def squared_distance(a, b, trace):
    need(type(a) is tuple and type(b) is tuple and len(a) == len(b) == DIM,
         "QUANTIZED_VECTOR_SHAPE")
    bump(trace, "distance_pairs_attempted", cap=768)
    total = 0
    for left, right in zip(a, b):
        need(type(left) is int and type(right) is int and
             -QMAX <= left <= QMAX and -QMAX <= right <= QMAX, "Q_COORDINATE")
        bump(trace, "distance_coordinates_attempted", cap=98304)
        delta = left - right
        square = delta * delta
        total += square
        bump(trace, "explicit_distance_arithmetic", 3, 294912)
        need(abs(delta) <= (1 << 25) and square <= (1 << 50) and
             0 <= total <= DISTMAX, "SIGNED64_DISTANCE_BOUND")
        trace["maximum_distance_integer_bit_length"] = max(
            trace["maximum_distance_integer_bit_length"], total.bit_length())
        bump(trace, "distance_coordinates_completed")
    bump(trace, "distance_pairs_completed")
    return total


def construct(teacher_raw, protection_raw, patch_raw, trace):
    """One complete construction. Invalid old anchors or any collision reject it."""
    begin(trace, "construct")
    report = {"schema": "pft.cell-gated-head.construction.v1", "completed": False,
              "rule_sha256": RULE_SHA, "distance_rows_decimal": [], "anchors": [],
              "numeric_body": None, "native_gated_module_executed": False,
              "new64_data_used": False, "model_calls": 0, "new_rounding_of_patch": 0}
    try:
        need(type(teacher_raw) is bytes and len(teacher_raw) == 6144, "TEACHER_BYTES")
        need(type(protection_raw) is bytes and len(protection_raw) == 32768,
             "PROTECTION_BYTES")
        need(type(patch_raw) is bytes and len(patch_raw) == 1536 and
             identity(patch_raw)["sha256"] == PATCH_SHA, "CANDIDATE_PATCH_IDENTITY")
        teacher, protect = [], []
        for role, raw, count, result in (
                ("teacher", teacher_raw, TEACHERS, teacher),
                ("development_protection", protection_raw, PROTECTORS, protect)):
            for index in range(count):
                row = raw[index*512:(index+1)*512]
                quantized, invalid = quantize_vector(row, trace)
                report["anchors"].append({"role": role, "index": index,
                    "raw": identity(row), "valid": invalid is None, "invalid": invalid})
                need(invalid is None, "OLD_ANCHOR_INVALID",
                     {"role": role, "index": index, "invalid": invalid})
                result.append(quantized)
        minima, nearest = [], []
        for center in teacher:
            distances = [squared_distance(center, point, trace) for point in protect]
            minimum, nearest_index = distances[0], 0
            for index in range(1, PROTECTORS):
                bump(trace, "minimum_comparisons", cap=756)
                if distances[index] < minimum:
                    minimum, nearest_index = distances[index], index
            minima.append(minimum)
            nearest.append(nearest_index)
            report["distance_rows_decimal"].append([str(v) for v in distances])
        collisions = [i for i, value in enumerate(minima) if value == 0]
        report["minimum_distances_decimal"] = [str(v) for v in minima]
        report["nearest_protection_index"] = nearest
        report["collision_teacher_indices"] = collisions
        need(not collisions, "QUANTIZED_TEACHER_PROTECTION_COLLISION",
             {"teacher_indices": collisions})
        radii = []
        for value in minima:
            radius = value // 4
            bump(trace, "radius_divisions", cap=12)
            need(0 <= radius <= RMAX and radius < value, "RADIUS_BOUND")
            radii.append(radius)
        body = b"".join(struct.pack("<i", value) for row in teacher for value in row)
        body += b"".join(struct.pack("<Q", value) for value in radii)
        body += patch_raw
        need(len(body) == BODY_BYTES, "BODY_LAYOUT")
        need(trace["f32_words_quantized"] == 9728 and
             trace["distance_coordinates_completed"] == 98304 and
             trace["distance_pairs_completed"] == 768 and
             trace["explicit_distance_arithmetic"] == 294912 and
             trace["minimum_comparisons"] == 756, "CONSTRUCTION_COUNTS")
        report.update(completed=True, radii_decimal=[str(v) for v in radii],
                      numeric_body=identity(body),
                      old_teacher_route_one_by_self_distance=True,
                      old_protection_route_zero_by_minimum_separation=True,
                      separation_scope="integer proof applied to these complete distances")
        trace["status"] = "completed"
        report["trace"] = dict(trace)
        return body, report
    except BaseException as exc:
        trace["status"] = "rejected" if isinstance(exc, GateError) else "failed"
        trace["error_type"] = type(exc).__name__
        trace["error_code"] = getattr(exc, "code", None)
        trace["error_detail"] = getattr(exc, "detail", None)
        report["trace"] = dict(trace)
        # The caller keeps this partial report even when construction raises.
        trace["partial_construction_report"] = report
        raise


def canonical_nonnegative(text, maximum):
    need(type(text) is str and 1 <= len(text) <= 18 and text.isascii() and
         text.isdecimal() and (len(text) == 1 or text[0] != "0"), "DECIMAL_INTEGER")
    value = int(text, 10)
    need(value <= maximum, "DECIMAL_INTEGER_BOUND")
    return value


def load_gate(body, expected_identity, construction):
    """Verify a separately pinned completed construction; never recompute its distances."""
    need(identity(body) == expected_identity and len(body) == BODY_BYTES, "GATE_BODY_IDENTITY")
    need(type(construction) is dict and construction.get("schema") ==
         "pft.cell-gated-head.construction.v1" and construction.get("completed") is True and
         construction.get("rule_sha256") == RULE_SHA and
         construction.get("numeric_body") == expected_identity, "CONSTRUCTION_IDENTITY")
    need(type(construction.get("radii_decimal")) is list and
         len(construction["radii_decimal"]) == TEACHERS and
         type(construction.get("minimum_distances_decimal")) is list and
         len(construction["minimum_distances_decimal"]) == TEACHERS, "CONSTRUCTION_RADII")
    centers = tuple(tuple(struct.unpack_from("<i", body, 4*(row*DIM+col))[0]
                          for col in range(DIM)) for row in range(TEACHERS))
    need(all(-QMAX <= v <= QMAX for row in centers for v in row), "GATE_CENTER_RANGE")
    radii = tuple(struct.unpack_from("<Q", body, 6144+8*i)[0] for i in range(TEACHERS))
    for index, radius in enumerate(radii):
        recorded = canonical_nonnegative(construction["radii_decimal"][index], RMAX)
        minimum = canonical_nonnegative(construction["minimum_distances_decimal"][index], DISTMAX)
        need(minimum > 0 and radius == recorded == minimum // 4, "GATE_RADIUS_BINDING")
    need(identity(body[6240:])["sha256"] == PATCH_SHA, "GATE_PATCH_BINDING")
    return centers, radii


def route(raw_hidden, gate, trace):
    """A caller begins one replay trace, then makes at most 64 queries."""
    need(type(trace) is dict and trace.get("phase") == "replay", "REPLAY_TRACE")
    need(type(gate) is tuple and len(gate) == 2, "GATE_SHAPE")
    centers, radii = gate
    need(type(centers) is tuple and type(radii) is tuple and
         len(centers) == len(radii) == TEACHERS and
         all(type(r) is int and 0 <= r <= RMAX for r in radii), "GATE_SHAPE")
    bump(trace, "queries_attempted", cap=64)
    quantized, invalid = quantize_vector(raw_hidden, trace)
    if invalid is not None:
        bump(trace, "finite_fallbacks" if invalid["reason"] == "nonfinite" else "domain_fallbacks")
        result = {"route": 0, "reason": invalid["reason"], "invalid": invalid,
                  "hit_centers": [], "distance_decimal": [], "hidden": identity(raw_hidden)}
    else:
        distances = [squared_distance(quantized, center, trace) for center in centers]
        hits = []
        for i, distance in enumerate(distances):
            bump(trace, "query_ball_comparisons", cap=768)
            if distance <= radii[i]:
                hits.append(i)
        result = {"route": int(bool(hits)), "reason": "inside_fixed_ball" if hits else "outside_all_fixed_balls",
                  "invalid": None, "hit_centers": hits,
                  "distance_decimal": [str(v) for v in distances], "hidden": identity(raw_hidden)}
    bump(trace, "queries_returned")
    return result
