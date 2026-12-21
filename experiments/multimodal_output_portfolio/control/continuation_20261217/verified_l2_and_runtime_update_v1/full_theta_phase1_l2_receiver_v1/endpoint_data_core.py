"""Data-only F32 endpoint and gate helpers, with norm failure reported as data.

Fork of the pinned Phase-I receiver core. The wrapper invokes only layout,
verify_endpoint, classify_actual_endpoint, choose_restoration and scalar helpers.
Legacy native-gradient/model helpers remain unchanged and are never invoked by
this task. No model, Torch, solver, codec, filesystem or subprocess is imported.
"""
from array import array
from fractions import Fraction as F
import hashlib
import math
import struct
import sys

CHECKS = 0
P = 827123
ROW_BYTES = 3308492
DIRECTION_BYTES = 6616984
LABELS = tuple((c, m, family) for c in range(8)
               for m in (1, 2, 3) for family in ("C", "L"))
SHAPES = (
    ("adapter_w", (4, 4, 768)), ("adapter_b", (4, 4)),
    ("flow1_w", (32, 44)), ("flow1_b", (32,)),
    ("flow2_w", (16, 32)), ("flow2_b", (16,)),
    ("policy_w", (5, 22)), ("policy_b", (5,)),
    ("head0_w", (16448, 16)), ("head0_b", (16448,)),
    ("head1_w", (3072, 16)), ("head1_b", (3072,)),
    ("head2_w", (16000, 16)), ("head2_b", (16000,)),
    ("head3_w", (12288, 16)), ("head3_b", (12288,)),
)
LAWS = ("continuous_q", "fine64_q", "legacy_hamilton16")
LAMBDAS = (1.0, 0.5, 0.25)


class DataMismatch(ValueError):
    pass


def need(ok, reason):
    global CHECKS
    CHECKS += 1
    if not ok:
        raise DataMismatch(reason)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def pair(value):
    value = F(value)
    return [str(value.numerator), str(value.denominator)]


def fraction(value):
    need(type(value) in (list, tuple) and len(value) == 2, "rational pair")
    need(all(type(x) is str and 1 <= len(x) <= 4096 for x in value), "bounded decimal rational components")
    return F(int(value[0]), int(value[1]))


def tick(callback, phase, count):
    if callback is not None:
        callback(phase, count)


def layout():
    result, offset = [], 0
    for name, shape in SHAPES:
        size = 4 * math.prod(shape)
        result.append({"name": name, "shape": list(shape), "offset": offset, "bytes": size})
        offset += size
    need(offset == ROW_BYTES, "original full sixteen-block layout")
    return result


def words(kind, raw):
    result = array(kind)
    result.frombytes(raw)
    need(result.itemsize == {"f": 4, "I": 4, "d": 8, "Q": 8}[kind], "word width")
    if sys.byteorder != "little":
        result.byteswap()
    return result


def doubles_raw(values):
    result = array("d", values)
    need(result.itemsize == 8, "binary64 width")
    if sys.byteorder != "little":
        result.byteswap()
    return result.tobytes()


def f32_units(word):
    exponent, mantissa = (word >> 23) & 255, word & 0x7fffff
    need(exponent != 255, "finite F32")
    value = mantissa if exponent == 0 else (0x800000 | mantissa) << (exponent - 1)
    return -value if word >> 31 else value


def rne_shift(value, shift):
    if shift <= 0:
        return value << -shift
    quotient, remainder = divmod(value, 1 << shift)
    half = 1 << (shift - 1)
    return quotient + int(remainder > half or (remainder == half and quotient & 1))


def rne_f32(value):
    need(math.isfinite(value), "finite pre-RNE value")
    numerator, denominator = value.as_integer_ratio()
    power = denominator.bit_length() - 1
    sign = (struct.unpack("<Q", struct.pack("<d", value))[0] >> 63) << 31
    integer = abs(numerator)
    if not integer:
        return sign
    shift = max(power - 149, integer.bit_length() - 24)
    significand = rne_shift(integer, shift)
    if not significand:
        return sign
    if significand == 1 << 24:
        significand >>= 1
        shift += 1
    if significand < 1 << 23:
        need(shift == power - 149, "F32 subnormal quantum")
        return sign | significand
    exponent = shift - power + 150
    need(1 <= exponent < 255, "finite F32 exponent")
    return sign | (exponent << 23) | (significand - (1 << 23))


def exact_f64_grid(raw):
    need(type(raw) is bytes and len(raw) == DIRECTION_BYTES, "complete F64 direction")
    encoded, power = words("Q", raw), 0
    for word in encoded:
        exponent, significand = (word >> 52) & 2047, word & ((1 << 52) - 1)
        need(exponent != 2047, "finite F64 direction")
        if exponent:
            significand |= 1 << 52
        if significand:
            shift = exponent - 1075 if exponent else -1074
            trailing = (significand & -significand).bit_length() - 1
            power = max(power, -(shift + trailing))
    result = []
    for word in encoded:
        exponent, significand = (word >> 52) & 2047, word & ((1 << 52) - 1)
        if exponent:
            significand |= 1 << 52
        shift = (exponent - 1075 if exponent else -1074) + power
        integer = significand << shift if shift >= 0 else significand >> -shift
        result.append(-integer if word >> 63 else integer)
    return result, power


def power_two_ceiling(value):
    need(math.isfinite(value) and value >= 1, "finite scale lower bound")
    mantissa, exponent = math.frexp(value)
    scale = math.ldexp(1.0, exponent - 1 if mantissa == 0.5 else exponent)
    need(math.isfinite(scale) and scale >= value, "ceiling power-two scale")
    return scale


def f32_value(word):
    exponent, significand = (word >> 23) & 255, word & 0x7fffff
    need(exponent != 255, "finite F32 conversion")
    if exponent:
        significand |= 1 << 23
    value = math.ldexp(float(significand), exponent - 150 if exponent else -149)
    return -value if word >> 31 else value


def native_origin(raw, declarations):
    """Verify full block bytes; computation provenance remains a separate gate."""
    need(type(declarations) in (tuple, list) and len(declarations) == 16, "sixteen native origins")
    returned, unused = 0, 0
    for block, item in zip(layout(), declarations):
        need(type(item) is dict and set(item) ==
             {"name", "shape", "kind", "returned_dtype", "sha256"}, "complete native declaration")
        need(item["name"] == block["name"] and item["shape"] == block["shape"], "native layout")
        data = raw[block["offset"]:block["offset"] + block["bytes"]]
        need(digest(data) == item["sha256"], "complete original gradient block")
        if item["kind"] == "returned_f32":
            need(item["returned_dtype"] == "torch.float32", "explicit returned tensor dtype")
            returned += 1
        else:
            need(item["kind"] == "unused_zero" and item["returned_dtype"] is None,
                 "explicit disconnected block provenance")
            need(not any(data), "unused block is exact positive F32 zeros")
            unused += 1
    return {"returned_f32_blocks": returned, "materialized_unused_zero_blocks": unused}


def scalar_inputs(baseline, baseline_sha, coefficient_raw, scale_raw):
    need(sys.float_info.radix == 2 and sys.float_info.mant_dig == 53
         and sys.float_info.rounds == 1, "binary64 nearest primitive operations")
    need(type(baseline) is bytes and len(baseline) == ROW_BYTES
         and digest(baseline) == baseline_sha, "complete baseline identity")
    need(type(coefficient_raw) is bytes and len(coefficient_raw) == 384
         and type(scale_raw) is bytes and len(scale_raw) == 384, "forty-eight scalar words")
    coefficients, scales = words("d", coefficient_raw), words("d", scale_raw)
    need(all(math.isfinite(x) for x in coefficients), "finite coefficient words")
    need(all(math.isfinite(x) and x >= 1 for x in scales), "finite scale words")
    coefficient_l1 = sum((F.from_float(abs(x)) for x in coefficients), F(0))
    need(coefficient_l1 <= 1, "exact represented coefficient L1 <= 1; no tolerance")
    base_words = words("I", baseline)
    h = array("d")
    for word in base_words:
        value = f32_value(word)
        need(abs(value) <= 4, "original box4")
        h.append(1.0 if abs(value) <= 3 else 4.0 - abs(value))
    return coefficients, scales, coefficient_l1, h


def fold_six_rows(start, before_raw, previous_receipt, baseline, baseline_sha,
                  coefficient_raw, scale_raw, row_pins, row_origins, row_loader, budget=None):
    """One fixed six-row segment of the ORIGINAL ordered 48-term accumulation.

    Eight segments are sequential. They must not be independently summed and
    combined: that would change the binary64 addition order. No segment runs
    another segment or launches a process. The caller supplies pinned bytes.
    """
    need(type(start) is int and start in range(0, 48, 6), "fixed six-row segment")
    need(type(before_raw) is bytes and len(before_raw) == DIRECTION_BYTES, "whole incoming state")
    need(len(row_pins) == len(row_origins) == 48, "complete original native menu")
    coefficients, scales, l1, h = scalar_inputs(baseline, baseline_sha, coefficient_raw, scale_raw)
    binding = {"baseline_sha256": baseline_sha,
               "coefficient_sha256": digest(coefficient_raw), "scale_sha256": digest(scale_raw)}
    if start == 0:
        need(previous_receipt is None and before_raw == bytes(DIRECTION_BYTES), "initial positive-zero state")
    else:
        need(type(previous_receipt) is dict and previous_receipt["normal"] is True
             and previous_receipt["completed_rows"] == start
             and previous_receipt["after_sha256"] == digest(before_raw)
             and previous_receipt["binding"] == binding, "prior normal segment and full state binding")
    total = words("d", before_raw)
    need(all(math.isfinite(x) for x in total), "finite incoming accumulator")
    audit = []
    for row in range(start, start + 6):
        tick(budget, "row", row)
        pin = row_pins[row]
        need(pin["index"] == row and tuple(pin["label"]) == LABELS[row]
             and pin["bytes"] == ROW_BYTES, "canonical context/modality/C,L row")
        raw = row_loader(row)
        need(type(raw) is bytes and len(raw) == ROW_BYTES and digest(raw) == pin["sha256"],
             "whole pinned native F32 VJP")
        origins = native_origin(raw, row_origins[row])
        encoded = words("I", raw)
        weighted = array("d", [0.0]) * P
        largest_g, largest_v, nonzero = 0.0, 0.0, 0
        for i, word in enumerate(encoded):
            value = f32_value(word)
            weighted_value = h[i] * value
            weighted[i] = weighted_value
            largest_g = max(largest_g, abs(value))
            largest_v = max(largest_v, abs(weighted_value))
            nonzero += int(value != 0.0)
            if i % 16384 == 0:
                tick(budget, "native_words", row * P + i)
        required = power_two_ceiling(max(1.0, largest_g, 8192.0 * largest_v))
        need(struct.pack("<d", required) == struct.pack("<d", scales[row]), "exact power-two normalization")
        partial_maximum = 0.0
        for i, value in enumerate(weighted):
            basis = value / required
            product = coefficients[row] * basis
            total[i] = total[i] + product
            partial_maximum = max(partial_maximum, abs(total[i]))
            if i % 16384 == 0:
                tick(budget, "separate_mul_add", row * P + i)
        if "basis_metadata" in pin:
            meta = pin["basis_metadata"]
            need(meta["row"] == row and meta["scale_f64_hex"] == struct.pack("<d", required).hex()
                 and meta["max_gradient_f64_hex"] == struct.pack("<d", largest_g).hex()
                 and meta["max_headroom_gradient_f64_hex"] == struct.pack("<d", largest_v).hex()
                 and meta["max_basis_f64_hex"] == struct.pack("<d", largest_v / required).hex(),
                 "saved basis metadata from complete native data")
        if "composition_trace" in pin:
            trace = pin["composition_trace"]
            need(trace["row"] == row and trace["separate_multiply_then_add"] is True
                 and trace["coefficient_f64_hex"] == struct.pack("<d", coefficients[row]).hex()
                 and trace["scale_f64_hex"] == struct.pack("<d", required).hex()
                 and trace["partial_max_abs_f64_hex"] == struct.pack("<d", partial_maximum).hex(),
                 "actual saved ordered composition trace")
        audit.append({"index": row, "label": list(LABELS[row]), "bytes": len(raw),
                      "sha256": pin["sha256"], "nonzero_numeric_words": nonzero,
                      "scale_f64_hex": struct.pack("<d", required).hex(),
                      "partial_max_abs_f64_hex": struct.pack("<d", partial_maximum).hex(), **origins})
    after = doubles_raw(total)
    need(all(math.isfinite(x) for x in total), "finite accumulated direction prefix")
    receipt = {"schema": "phase-I-subspace-six-row-fold.v1", "normal": True,
               "start_row": start, "completed_rows": start + 6, "binding": binding,
               "before_sha256": digest(before_raw), "after_sha256": digest(after),
               "after_bytes": len(after), "exact_coefficient_l1": pair(l1), "rows": audit,
               "verified_native_f32_words_in_this_segment": 6 * P,
               "producer_or_model_calls": 0, "native_VJP_recomputed": False}
    return after, receipt


def finish_fold(receipts, final_raw, saved_direction):
    need(type(receipts) in (list, tuple) and len(receipts) == 8, "all eight normal segments")
    need(type(final_raw) is bytes and final_raw == saved_direction
         and len(final_raw) == DIRECTION_BYTES, "entire original saved direction matches")
    binding, previous = receipts[0]["binding"], digest(bytes(DIRECTION_BYTES))
    row_pins = []
    for index, receipt in enumerate(receipts):
        need(receipt["schema"] == "phase-I-subspace-six-row-fold.v1" and receipt["normal"] is True
             and receipt["start_row"] == 6 * index and receipt["completed_rows"] == 6 * (index + 1)
             and receipt["binding"] == binding and receipt["before_sha256"] == previous
             and receipt["after_bytes"] == DIRECTION_BYTES, "complete ordered segment chain")
        need([item["index"] for item in receipt["rows"]] == list(range(6 * index, 6 * (index + 1))),
             "no repeated or omitted native row")
        previous = receipt["after_sha256"]
        row_pins.extend(receipt["rows"])
    need(previous == digest(final_raw), "final full accumulator identity")
    integer, power = exact_f64_grid(final_raw)
    squared, largest = sum(x * x for x in integer), max(abs(x) for x in integer)
    l2_squared = F(squared, 1 << (2 * power))
    need(l2_squared <= F(1, 64), "actual saved binary64 direction L2 cap")
    return {"schema": "phase-I-subspace-fold-complete.v1", "normal": True, "binding": binding,
            "rows": row_pins, "verified_native_f32_words": 48 * P,
            "verified_native_f32_bytes": 48 * ROW_BYTES, "direction_sha256": digest(final_raw),
            "ideal_real_span_l2_squared_bound": pair(F(P, 1 << 26)),
            "realized_direction_l2_squared": pair(l2_squared),
            "realized_direction_linf": pair(F(largest, 1 << power)),
            "rounded_direction_equals_ideal_real_span_claimed": False,
            "full_Gram_or_QP_optimality_verified": False, "native_VJP_recomputed": False}


def verify_endpoint(index, baseline, baseline_sha, direction_raw, candidate, candidate_sha, budget=None):
    need(type(index) is int and 0 <= index < 3, "fixed lambda index")
    need(type(baseline) is bytes and len(baseline) == ROW_BYTES and digest(baseline) == baseline_sha,
         "full baseline binding")
    need(type(candidate) is bytes and len(candidate) == ROW_BYTES and digest(candidate) == candidate_sha,
         "full endpoint binding")
    need(type(direction_raw) is bytes and len(direction_raw) == DIRECTION_BYTES, "whole realized direction")
    base_words, after_words, direction = words("I", baseline), words("I", candidate), words("d", direction_raw)
    step = LAMBDAS[index]
    blocks = []
    changed = nonzero = clipped = squared = largest = 0
    for block in layout():
        row_changed = row_nonzero = row_clipped = row_squared = row_largest = 0
        start, stop = block["offset"] // 4, (block["offset"] + block["bytes"]) // 4
        for i in range(start, stop):
            before_value = f32_value(base_words[i])
            need(abs(before_value) <= 4 and math.isfinite(direction[i]), "finite baseline/direction")
            product = step * direction[i]
            updated = before_value + product
            need(math.isfinite(updated), "finite separate binary64 update")
            was_clipped = updated > 4.0 or updated < -4.0
            projected = 4.0 if updated > 4.0 else -4.0 if updated < -4.0 else updated
            need(rne_f32(projected) == after_words[i], "exact software F32 RNE endpoint word")
            after_value = f32_value(after_words[i])
            need(abs(after_value) <= 4, "complete endpoint box4")
            difference = f32_units(after_words[i]) - f32_units(base_words[i])
            row_changed += int(after_words[i] != base_words[i])
            row_nonzero += int(difference != 0)
            row_clipped += int(was_clipped)
            row_squared += difference * difference
            row_largest = max(row_largest, abs(difference))
            if i % 16384 == 0:
                tick(budget, "endpoint_words", index * P + i)
        changed += row_changed
        nonzero += row_nonzero
        clipped += row_clipped
        squared += row_squared
        largest = max(largest, row_largest)
        blocks.append({**block, "changed_bit_words": row_changed, "nonzero_numeric_edits": row_nonzero,
                       "clipped_before_RNE_words": row_clipped,
                       "edit_l2_squared": pair(F(row_squared, 1 << 298)),
                       "edit_linf": pair(F(row_largest, 1 << 149))})
    actual_squared = F(squared, 1 << 298)
    actual_l2_pass = actual_squared <= F(1, 64)
    return {"schema": "phase-I-subspace-endpoint-bytes.v1", "normal": True, "index": index,
            "lambda_f64_hex": struct.pack("<d", step).hex(), "baseline_sha256": baseline_sha,
            "direction_sha256": digest(direction_raw), "checkpoint_sha256": candidate_sha,
            "verified_parameter_words": P, "changed_bit_words": changed, "nonzero_numeric_edits": nonzero,
            "clipped_before_RNE_words": clipped, "edit_l2_squared": pair(actual_squared),
            "actual_L2_at_most_one_eighth": actual_l2_pass,
            "edit_linf": pair(F(largest, 1 << 149)), "blocks": blocks,
            "actual_quality_or_NDU_verified_here": False}


def primal_six_rows(start, baseline, direction_raw, endpoints, endpoint_receipts,
                    row_pins, row_loader, budget=None):
    """Exact real dot products of SAVED words, without recomputing a Gram matrix.

    Each result covers g_j dot D64, plus g_j dot (theta_lambda_F32-theta0_F32).
    This is not a certificate that g_j is the actual codec-objective derivative.
    """
    need(type(start) is int and start in range(0, 48, 6), "fixed primal segment")
    need(type(baseline) is bytes and len(baseline) == ROW_BYTES, "whole primal baseline")
    need(len(endpoints) == len(endpoint_receipts) == 3 and len(row_pins) == 48, "complete primal inputs")
    direction_integer, power = exact_f64_grid(direction_raw)
    baseline_sha = digest(baseline)
    before = words("I", baseline)
    edits, endpoint_pins = [], []
    for index, (raw, receipt) in enumerate(zip(endpoints, endpoint_receipts)):
        need(type(raw) is bytes and len(raw) == ROW_BYTES and receipt["normal"] is True
             and receipt["index"] == index and receipt["baseline_sha256"] == baseline_sha
             and receipt["direction_sha256"] == digest(direction_raw)
             and receipt["checkpoint_sha256"] == digest(raw), "normal endpoint byte receipt binding")
        after = words("I", raw)
        edits.append([f32_units(b) - f32_units(a) for a, b in zip(before, after)])
        endpoint_pins.append(digest(raw))
    results = []
    for row in range(start, start + 6):
        pin = row_pins[row]
        need(pin["index"] == row and tuple(pin["label"]) == LABELS[row]
             and pin["bytes"] == ROW_BYTES, "same canonical gradient row")
        raw = row_loader(row)
        need(type(raw) is bytes and len(raw) == ROW_BYTES and digest(raw) == pin["sha256"],
             "whole gradient re-read with original identity")
        nominal, realized, absolute_units = 0, [0, 0, 0], 0
        for i, word in enumerate(words("I", raw)):
            unit = f32_units(word)
            if unit:
                absolute_units += abs(unit)
                nominal += unit * direction_integer[i]
                for index in range(3):
                    realized[index] += unit * edits[index][i]
            if i % 16384 == 0:
                tick(budget, "exact_primal_words", row * P + i)
        results.append({"index": row, "label": list(LABELS[row]), "gradient_sha256": pin["sha256"],
                        "gradient_l1": pair(F(absolute_units, 1 << 149)),
                        "gradient_dot_saved_D64": pair(F(nominal, 1 << (149 + power))),
                        "gradient_dot_actual_F32_edits": [pair(F(x, 1 << 298)) for x in realized]})
    return {"schema": "phase-I-subspace-six-row-primal.v1", "normal": True,
            "start_row": start, "completed_rows": start + 6, "baseline_sha256": baseline_sha,
            "direction_sha256": digest(direction_raw), "endpoint_sha256": endpoint_pins,
            "rows": results, "native_VJP_or_full_Gram_recomputed": False,
            "dot_meaning": "exact rational dot of saved represented gradient and saved direction/parameter words"}


def merge_primal(receipts):
    need(type(receipts) in (tuple, list) and len(receipts) == 8, "all eight primal segments")
    identity = tuple(receipts[0][key] for key in
                     ("baseline_sha256", "direction_sha256", "endpoint_sha256"))
    rows = []
    for index, receipt in enumerate(receipts):
        need(receipt["schema"] == "phase-I-subspace-six-row-primal.v1" and receipt["normal"] is True
             and receipt["start_row"] == 6 * index and receipt["completed_rows"] == 6 * (index + 1)
             and tuple(receipt[key] for key in
                       ("baseline_sha256", "direction_sha256", "endpoint_sha256")) == identity,
             "same complete primal input identity")
        need([item["index"] for item in receipt["rows"]] == list(range(6 * index, 6 * (index + 1))),
             "every primal row exactly once")
        rows.extend(receipt["rows"])
    return rows


def linear_quality_rows(anchor_rows, original_floors, primal_rows, endpoint_index=None):
    """Check model residuals at represented D64 or one actual F32 edit.

    anchor_rows has the 96 actual baseline rational qualities in law/context/mode
    order. The caller must bind them to an independently verified actual tree.
    """
    need(len(anchor_rows) == 96 and len(original_floors) == 8
         and all(len(row) == 4 for row in original_floors)
         and len(primal_rows) == 48, "all original quality coordinates")
    need(endpoint_index is None or (type(endpoint_index) is int and 0 <= endpoint_index < 3),
         "explicit model displacement choice")
    result, maximum, total = [], F(0), F(0)
    for law_index, law in enumerate(LAWS):
        for context in range(8):
            for mode in range(4):
                offset = 32 * law_index + 4 * context + mode
                anchor = anchor_rows[offset]
                need((anchor["law"], anchor["context"], anchor["modality"]) == (law, context, mode),
                     "canonical full 96-row anchor")
                q0 = fraction(anchor["expected"])
                floor = fraction(original_floors[context][mode])
                need(0 <= q0 <= 1 and 0 <= floor <= 1, "original quality/floor domains")
                threshold = max(q0, floor)
                shift = F(0)
                if mode:
                    index = 6 * context + 2 * (mode - 1) + int(law == "legacy_hamilton16")
                    row = primal_rows[index]
                    need(row["index"] == index and tuple(row["label"]) == LABELS[index], "exact gradient-row mapping")
                    shift = fraction(row["gradient_dot_saved_D64"] if endpoint_index is None
                                     else row["gradient_dot_actual_F32_edits"][endpoint_index])
                else:
                    need(q0 == floor == 1, "original text equality anchor and floor")
                value = q0 + shift
                deficit = max(F(0), threshold - value)
                maximum, total = max(maximum, deficit), total + deficit
                result.append({"law": law, "context": context, "modality": mode,
                               "original_kappa": pair(floor), "baseline_quality": pair(q0),
                               "added_nonregression_threshold": pair(threshold),
                               "model_quality": pair(value), "model_deficit": pair(deficit),
                               "model_kappa_pass": value >= floor, "model_baseline_nonregression_pass": value >= q0})
    return {"schema": "phase-I-subspace-exact-linear-model.v1", "rows": result,
            "model_max_deficit": pair(maximum), "model_total_deficit": pair(total),
            "displacement": "saved_D64" if endpoint_index is None else "actual_F32_edit",
            "endpoint_index": endpoint_index, "actual_quality_verified_here": False,
            "solver_optimality_or_neural_gradient_correctness_claimed": False}


def canonical_partition(records):
    need(type(records) in (list, tuple) and 1 <= len(records) <= 8, "complete public root classes")
    roots, all_contexts = [], []
    for record in records:
        contexts = record["contexts"]
        need(type(contexts) in (list, tuple) and contexts and all(type(c) is int and 0 <= c < 8 for c in contexts)
             and len(set(contexts)) == len(contexts), "public root context membership")
        groups, covered = [], []
        for members in record["group_members"]:
            need(type(members) in (list, tuple) and members, "nonempty public child group")
            checked = []
            for member in members:
                need(type(member) in (tuple, list) and len(member) == 2
                     and type(member[0]) is int and type(member[1]) is int
                     and member[0] in contexts and 1 <= member[1] <= 72, "canonical physical continuation leaf")
                checked.append(tuple(member))
            need(len(set(checked)) == len(checked), "unique physical group membership")
            groups.append(tuple(sorted(checked)))
            covered.extend(checked)
        need(len(covered) == len(set(covered)) and
             set(covered) == {(context, leaf) for context in contexts for leaf in range(1, 73)},
             "all continuation leaves preserved, root STOP remains outside child groups")
        roots.append((tuple(sorted(contexts)), tuple(sorted(groups))))
        all_contexts.extend(contexts)
    need(len(all_contexts) == 8 and set(all_contexts) == set(range(8)), "every original context exactly once")
    return tuple(sorted(roots))


def checked_counts(value):
    need(type(value) in (list, tuple) and len(value) == 8, "all eight count trees")
    result = []
    for context in value:
        need(type(context) in (list, tuple) and len(context) == 9, "all nine actual nodes")
        nodes = []
        for row in context:
            need(type(row) in (list, tuple) and len(row) == 5
                 and all(type(n) is int and 0 <= n <= 16 for n in row) and sum(row) == 16,
                 "complete five-action Hamilton count row")
            nodes.append(tuple(row))
        result.append(tuple(nodes))
    return tuple(result)


def classify_actual_endpoint(index, checkpoint_sha, baseline_rows, original_floors, actual_rows,
                             law_available, structural_complete, original_domain_valid, text_bytes_equal,
                             original_counts, current_counts, original_partition, current_partition,
                             acceptance_rule):
    """Arithmetic/gate bookkeeping on separately certified ACTUAL quality records.

    No NDU, heldout statistic, model score or solver status is an input. Physical
    law/codec correctness must be established by the separate actual-data receiver.
    """
    need(type(index) is int and 0 <= index < 3 and len(baseline_rows) == len(actual_rows) == 96,
         "one complete fixed endpoint and all original 96 rows")
    need(len(original_floors) == 8 and all(len(row) == 4 for row in original_floors), "original 32 floors")
    need(type(law_available) is dict and set(law_available) == set(LAWS)
         and all(type(x) is bool for x in law_available.values()), "explicit three-law availability")
    need(all(type(x) is bool for x in (structural_complete, original_domain_valid, text_bytes_equal)),
         "explicit independent physical/domain/text results")
    need(acceptance_rule == "actual-endpoint-gates-with-cell-changes-reported-v1",
         "explicit predeclared ROOT-approved cross-cell admission rule")
    cell_exit = checked_counts(current_counts) != checked_counts(original_counts)
    partition_changed = canonical_partition(current_partition) != canonical_partition(original_partition)
    rows, kappa_failed, nonreg_failed = [], [], []
    maximum = total = initial_maximum = initial_total = F(0)
    all_available = all(law_available.values())
    for law_index, law in enumerate(LAWS):
        for context in range(8):
            for mode in range(4):
                offset = 32 * law_index + 4 * context + mode
                old, actual = baseline_rows[offset], actual_rows[offset]
                need((old["law"], old["context"], old["modality"]) ==
                     (actual["law"], actual["context"], actual["modality"]) == (law, context, mode),
                     "unchanged original quality coordinate")
                q0, floor = fraction(old["expected"]), fraction(original_floors[context][mode])
                need(0 <= q0 <= 1 and 0 <= floor <= 1, "original actual quality/floor domain")
                bound = max(q0, floor)
                initial = bound - q0
                initial_maximum, initial_total = max(initial_maximum, initial), initial_total + initial
                item = {"law": law, "context": context, "modality": mode,
                        "baseline_quality": pair(q0), "original_kappa": pair(floor),
                        "new_nonregression_bound": pair(bound), "available": law_available[law]}
                if not law_available[law]:
                    need(actual["expected"] is None, "unavailable actual quality is not fabricated")
                    item.update(actual_quality=None, original_kappa_pass=False, baseline_nonregression_pass=False)
                    kappa_failed.append([law, context, mode])
                    nonreg_failed.append([law, context, mode])
                else:
                    value = fraction(actual["expected"])
                    need(0 <= value <= 1, "actual quality range")
                    deficit = max(F(0), bound - value)
                    maximum, total = max(maximum, deficit), total + deficit
                    kappa_ok, nonreg_ok = value >= floor, value >= q0
                    item.update(actual_quality=pair(value), original_kappa_margin=pair(value - floor),
                                baseline_nonregression_margin=pair(value - q0), deficit=pair(deficit),
                                original_kappa_pass=kappa_ok, baseline_nonregression_pass=nonreg_ok)
                    if not kappa_ok:
                        kappa_failed.append([law, context, mode])
                    if not nonreg_ok:
                        nonreg_failed.append([law, context, mode])
                rows.append(item)
    original_quality_pass = all_available and not kappa_failed
    baseline_nonregression_pass = all_available and not nonreg_failed
    physical = structural_complete and original_domain_valid and text_bytes_equal and all_available
    same_local_regime = not cell_exit and not partition_changed
    progress = physical and baseline_nonregression_pass and (
        (maximum, total) < (initial_maximum, initial_total))
    need(initial_maximum > 0, "this version is the original infeasible-start one-round Phase I")
    original_feasible = physical and original_quality_pass
    augmented_feasible = original_feasible and baseline_nonregression_pass
    feasible_seed = augmented_feasible
    return {"schema": "phase-I-actual-endpoint-gates.v1", "index": index, "checkpoint_sha256": checkpoint_sha,
            "rows": rows, "all_original_96_quality_gates_pass": original_quality_pass,
            "original_quality_failed_coordinates": kappa_failed,
            "all_96_added_baseline_nonregression_gates_pass": baseline_nonregression_pass,
            "baseline_nonregression_failed_coordinates": nonreg_failed,
            "original_structural_complete": structural_complete, "original_domain_valid": original_domain_valid,
            "text_target_bytes_equal": text_bytes_equal, "law_available": law_available,
            "algorithm_guards": {"CELL_EXIT": cell_exit, "PARTITION_CHANGED": partition_changed},
            "acceptance_rule": acceptance_rule,
            "fixed_local_model_regime_unchanged": same_local_regime,
            "cell_changes_are_reported_not_silent_scientific_rejections": True,
            "quality_max_deficit": pair(maximum) if all_available else None,
            "quality_total_deficit": pair(total) if all_available else None,
            "initial_quality_max_deficit": pair(initial_maximum),
            "initial_quality_total_deficit": pair(initial_total),
            "eligible_strict_restoration_progress": progress,
            "original_problem_gates_pass_without_algorithm_guards": original_feasible,
            "joint_quality_feasible_without_algorithm_guards": augmented_feasible,
            "eligible_common_feasible_seed": feasible_seed,
            "physical_quality_values_independently_recomputed_here": False,
            "heldout_or_NDU_used_for_restoration_selection": False}


def choose_restoration(classifications, byte_receipts):
    need(len(classifications) == len(byte_receipts) == 3, "all three fixed endpoints retained")
    eligible = []
    binding = (byte_receipts[0]["baseline_sha256"], byte_receipts[0]["direction_sha256"])
    initial_merit = (classifications[0]["initial_quality_max_deficit"], classifications[0]["initial_quality_total_deficit"])
    for index, (record, byte_record) in enumerate(zip(classifications, byte_receipts)):
        need(record["index"] == byte_record["index"] == index and byte_record["normal"] is True
             and record["checkpoint_sha256"] == byte_record["checkpoint_sha256"],
             "same actual candidate and parameter receipt")
        need((byte_record["baseline_sha256"], byte_record["direction_sha256"]) == binding
             and (record["initial_quality_max_deficit"], record["initial_quality_total_deficit"]) == initial_merit,
             "one common training anchor and one complete direction")
        need(type(byte_record["actual_L2_at_most_one_eighth"]) is bool, "explicit actual norm gate")
        if record["eligible_strict_restoration_progress"] and byte_record["actual_L2_at_most_one_eighth"]:
            eligible.append((fraction(record["quality_max_deficit"]), fraction(record["quality_total_deficit"]),
                             fraction(byte_record["edit_l2_squared"]), index))
    selected = min(eligible)[3] if eligible else None
    if selected is None:
        status, feasible_checkpoint = "NO_ACCEPTED_RESTORATION_DIRECTION", None
    elif classifications[selected]["eligible_common_feasible_seed"]:
        status, feasible_checkpoint = "COMMON_FEASIBLE_CHECKPOINT", classifications[selected]["checkpoint_sha256"]
    else:
        status, feasible_checkpoint = "PARTIAL_RESTORATION", None
    return {"schema": "phase-I-train-only-restoration-selection.v1", "status": status,
            "accepted_progress_index": selected, "common_feasible_checkpoint_sha256": feasible_checkpoint,
            "candidate_checkpoint_sha256": [x["checkpoint_sha256"] for x in classifications],
            "fallback_baseline_declared_feasible": False, "deployment_accepted": False,
            "selection_used_NDU": False, "selection_used_heldout": False,
            "selection_order": ["exact max deficit", "exact total deficit", "exact actual F32 L2 squared", "lambda index"]}


def checked_hex_words(value, count):
    need(type(value) is str and len(value) == 16 * count, "full canonical F64 hex")
    raw = bytes.fromhex(value)
    need(raw.hex() == value, "canonical lowercase F64 hex")
    result = words("d", raw)
    need(all(math.isfinite(x) for x in result), "finite saved F64 words")
    return raw, result


def verify_coefficient_cleanup(report, last_solver_iterate_hex):
    """Recheck only finite stored arithmetic; do not run Hildreth or optimize."""
    _, last = checked_hex_words(last_solver_iterate_hex, 97)
    before_raw, before = checked_hex_words(report["before_f64_hex"], 96)
    need(before_raw == doubles_raw(last[:96]), "cleanup receives the actual final solver iterate")
    clipped = [max(0.0, x) for x in before]
    need(doubles_raw(clipped).hex() == report["clipped_nonnegative_f64_hex"], "exact nonnegative cleanup")
    exact = [F.from_float(x) for x in clipped]
    total = sum(exact, F(0))
    divisor = max(F(1), total)
    need(pair(total) == report["exact_nonnegative_sum"]
         and pair(divisor) == report["normalization_divisor"], "exact scalar normalization")
    parts_raw, parts = checked_hex_words(report["after_nonnegative_parts_f64_hex"], 96)
    proofs = report["downward_conversion_proofs"]
    need(len(proofs) == 96, "all directed-conversion witnesses")
    for index, (source, represented, witness) in enumerate(zip(exact, parts, proofs)):
        target = source / divisor
        expected = float(target)
        if F.from_float(expected) > target:
            expected = math.nextafter(expected, 0.0)
        successor = math.nextafter(expected, math.inf)
        need(struct.pack("<d", represented) == struct.pack("<d", expected)
             and witness == {"index": index, "target": pair(target),
                             "represented": pair(F.from_float(expected)),
                             "next_up": pair(F.from_float(successor))}, "exact downward F64 conversion")
        need(F.from_float(represented) <= target <= F.from_float(successor), "directed endpoint enclosure")
    part_total = sum((F.from_float(x) for x in parts), F(0))
    need(part_total <= 1, "exact nonnegative part simplex")
    coefficients = [parts[k] - parts[k + 48] for k in range(48)]
    coefficient_raw = doubles_raw(coefficients)
    need(coefficient_raw.hex() == report["coefficients_f64_hex"], "actual F64 coefficient subtraction")
    l1 = sum((abs(F.from_float(x)) for x in coefficients), F(0))
    need(l1 <= 1 and pair(l1) == report["exact_coefficient_l1"], "exact represented coefficient L1")
    return coefficient_raw, {"normal": True, "exact_part_sum": pair(part_total),
                             "exact_coefficient_l1": pair(l1), "coefficient_sha256": digest(coefficient_raw),
                             "solver_replayed": False, "model_or_actual_feasibility_claimed": False}


def adapt_native_records(records, proposal):
    """Adapter for the statically reviewed restoration_proxy / finite_restoration records.

    The per-block returned_dtype below is derived from the producer's explicit
    normal-path F32 assertion and its source tag. It is not a new runtime probe.
    """
    train_ids = ("P06_02", "P09_01", "P14_03", "P08_25", "P15_11", "P16_02", "P12_05", "P22_105")
    need(len(records) == 48 and proposal["schema"] == "bounded-shared-quality-restoration-proposal.v1",
         "complete reviewed producer records")
    basis = proposal["basis"]
    need(basis["rows"] == 48 and basis["parameter_words"] == P and basis["chunk_words"] == 4096
         and basis["blocks"] == 202 and basis["last_block_words"] == 3827
         and len(basis["basis"]) == 48, "original coefficient contraction menu")
    checked_hex_words(basis["unique_coefficient_matrix_f64_hex"], 2304)
    model = proposal["model"]
    checked_hex_words(model["rows_f64_hex"], 291 * 97)
    checked_hex_words(model["rhs_f64_hex"], 291)
    checked_hex_words(model["start_f64_hex"], 97)
    checked_hex_words(model["after_cleanup_quality_change_f64_hex"], 96)
    need(len(model["scientific_quality_rows"]) == 96 and len(model["row_labels"]) == 291,
         "full stored original model row menu")
    composition = proposal["direction"]
    need(composition["order"] == list(range(48)) and len(composition["trace"]) == 48,
         "original non-FMA ordered direction trace")
    solver = proposal["solver"]
    need(solver["outer_steps"] == solver["sweeps_each"] == 16 and solver["model_rows"] == 291
         and solver["row_visits"] == 74496 and len(solver["steps"]) == 16
         and solver["nonzero_row_updates"] + solver["zero_row_visits"] == 74496,
         "declared finite solver menu; this is not an optimizer replay")
    for index, step in enumerate(solver["steps"]):
        need(step["outer"] == index and step["global_solution_claimed"] is False,
             "all finite solver snapshots retained")
        checked_hex_words(step["origin_f64_hex"], 97)
        checked_hex_words(step["iterate_f64_hex"], 97)
        _, dual = checked_hex_words(step["dual_f64_hex"], 291)
        checked_hex_words(step["constraint_residual_f64_hex"], 291)
        need(all(value >= 0 for value in dual), "nonnegative saved Hildreth dual")
    coefficients, cleanup = verify_coefficient_cleanup(
        proposal["coefficient_cleanup"], solver["steps"][-1]["iterate_f64_hex"])
    row_pins, origins, scales = [], [], []
    for index, record in enumerate(records):
        context, mode, family = LABELS[index]
        expected_family = "continuous_q" if family == "C" else "legacy_cell"
        need(record["ordinal"] == index and record["context"] == context and record["modality"] == mode
             and record["family"] == expected_family and record["video_id"] == train_ids[context]
             and record["dtype"] == "f32le" and record["parameter_words"] == P
             and record["native_before_any_F64_conversion"] is True
             and record["create_graph"] is False and record["allow_unused"] is True,
             "exact native training-only VJP row declaration")
        pin = record["file"]
        need(pin["bytes"] == ROW_BYTES and type(pin["sha256"]) is str and len(pin["sha256"]) == 64,
             "complete original native file identity")
        row_pins.append({"index": index, "label": list(LABELS[index]), "name": pin["name"],
                         "bytes": ROW_BYTES, "sha256": pin["sha256"],
                         "basis_metadata": basis["basis"][index],
                         "composition_trace": composition["trace"][index]})
        need(len(record["blocks"]) == 16, "no missing native gradient block")
        declarations = []
        for saved, block in zip(record["blocks"], layout()):
            need(all(saved[key] == block[key] for key in ("name", "shape", "offset", "bytes")),
                 "exact original block layout")
            need(saved["source"] in ("returned_tensor", "structurally_unused_zero"), "native block source")
            returned = saved["source"] == "returned_tensor"
            declarations.append({"name": saved["name"], "shape": saved["shape"],
                                 "sha256": saved["sha256"], "kind": "returned_f32" if returned else "unused_zero",
                                 "returned_dtype": "torch.float32" if returned else None})
        origins.append(declarations)
        raw, _ = checked_hex_words(basis["basis"][index]["scale_f64_hex"], 1)
        scales.append(raw)
    return {"row_pins": row_pins, "row_origins": origins, "coefficients": coefficients,
            "scales": b"".join(scales), "cleanup_receipt": cleanup,
            "all_48_original_native_files_required": True,
            "original_native_word_count": 39701904,
            "full_Gram_or_solver_optimality_verified": False}


def selected_contraction_envelopes(proposal, primal_rows):
    """Check chosen scalar contractions, not every full-Gram entry or optimality.

    The envelopes explicitly assume IEEE binary64 dot operations with no hidden
    reduced-precision products and at most the conservative rounding path below.
    The comparisons themselves use exact rational arithmetic on saved data.
    """
    need(len(primal_rows) == 48, "all exact gradient-primal rows")
    _, matrix = checked_hex_words(proposal["basis"]["unique_coefficient_matrix_f64_hex"], 2304)
    _, coefficients = checked_hex_words(proposal["coefficient_cleanup"]["coefficients_f64_hex"], 48)
    _, changes = checked_hex_words(proposal["model"]["after_cleanup_quality_change_f64_hex"], 96)
    c = [F.from_float(x) for x in coefficients]
    need(sum((abs(x) for x in c), F(0)) <= 1, "exact coefficient L1")
    unit, subnormal = F(1, 1 << 53), F(1, 1 << 1074)
    gamma96 = 96 * unit / (1 - 96 * unit)
    gamma8394 = 8394 * unit / (1 - 8394 * unit)
    direction_error = gamma96 / 8192 + 96 * subnormal / (1 - 96 * unit)
    records = []
    for j, row in enumerate(primal_rows):
        need(row["index"] == j and tuple(row["label"]) == LABELS[j], "complete primal ordering")
        terms = [F.from_float(matrix[48 * j + k]) * c[k] for k in range(48)]
        saved_matrix_dot = sum(terms, F(0))
        absolute_products = sum((abs(value) for value in terms), F(0))
        gradient_l1 = fraction(row["gradient_l1"])
        exact_dot = fraction(row["gradient_dot_saved_D64"])
        matrix_direction_bound = gamma8394 * gradient_l1 / 8192 + gradient_l1 * direction_error
        need(abs(saved_matrix_dot - exact_dot) <= matrix_direction_bound,
             "selected matrix contraction versus exact saved-direction primal")
        outer_dot_bound = gamma96 * absolute_products + 96 * subnormal / (1 - 96 * unit)
        matching = []
        context, mode, family = LABELS[j]
        for law_index in ((0, 1) if family == "C" else (2,)):
            coordinate = 32 * law_index + 4 * context + mode
            reported = F.from_float(changes[coordinate])
            need(abs(reported - saved_matrix_dot) <= outer_dot_bound,
                 "saved small-dot result within the declared binary64 envelope")
            matching.append({"quality_row": coordinate, "saved_change": pair(reported)})
        records.append({"index": j, "exact_gradient_dot_D64": pair(exact_dot),
                        "exact_saved_matrix_dot_coefficients": pair(saved_matrix_dot),
                        "matrix_direction_bound": pair(matrix_direction_bound),
                        "outer_dot_bound": pair(outer_dot_bound), "reported_rows": matching})
    for law_index in range(3):
        for context in range(8):
            need(changes[32 * law_index + 4 * context] == 0.0, "text model changes remain zero")
    return {"schema": "phase-I-selected-contraction-envelope.v1", "normal": True, "rows": records,
            "block_dot_terms_at_most": 4096, "ordered_block_additions": 202,
            "matrix_gamma_index": 8394, "small_dot_gamma_index": 96,
            "full_matrix_entrywise_exact_verification": False,
            "optimizer_replayed_or_certified_optimal": False,
            "actual_quality_or_neural_derivative_certified": False,
            "IEEE_binary64_operation_model_is_an_explicit_condition": True}

def verify_local_model(proposal, anchor_rows, original_floors):
    """Rebuild only stored coefficient-model data; no Hildreth/optimizer run.

    The caller binds the 96 anchor rows and 32 floors to original normal data.
    Full numerical Gram entries are retained inputs, not regenerated derivatives.
    """
    need(len(anchor_rows) == 96 and len(original_floors) == 8
         and all(len(row) == 4 for row in original_floors), "whole original model calibration")
    _, unique = checked_hex_words(proposal["basis"]["unique_coefficient_matrix_f64_hex"], 2304)
    model = proposal["model"]
    need(len(model["scientific_quality_rows"]) == 96, "all scientific calibration records")
    arows, deficits = [], []
    for law_index, law in enumerate(LAWS):
        for context in range(8):
            for mode in range(4):
                ordinal = 32 * law_index + 4 * context + mode
                source = anchor_rows[ordinal]
                need((source["law"], source["context"], source["modality"]) == (law, context, mode),
                     "same independent anchor coordinate")
                q0, kappa = fraction(source["expected"]), fraction(original_floors[context][mode])
                need(0 <= q0 <= 1 and 0 <= kappa <= 1, "original actual model domains")
                target, delta = max(q0, kappa), max(q0, kappa) - q0
                represented = float(delta)
                need(math.isfinite(represented) and (delta == 0 or represented > 0),
                     "nonvanishing represented deficit")
                index = 6 * context + 2 * (mode - 1) + int(law == "legacy_hamilton16") if mode else None
                if index is None:
                    need(q0 == kappa == 1, "actual text equality calibration")
                    arow = [0.0] * 48
                else:
                    arow = list(unique[48 * index:48 * (index + 1)])
                expected = {
                    "ordinal": ordinal, "law": law, "context": context, "modality": mode,
                    "baseline_quality": pair(q0), "kappa": pair(kappa), "joint_target": pair(target),
                    "exact_target_deficit": pair(delta),
                    "represented_deficit_f64_hex": struct.pack("<d", represented).hex(),
                    "unique_gradient_row": index, "fine_uses_continuous_proposal_only": law == "fine64_q"}
                need(model["scientific_quality_rows"][ordinal] == expected,
                     "every original scientific calibration field")
                arows.append(arow)
                deficits.append(represented)
    t0 = max(deficits)
    rows, rhs, labels = [], [], []
    for j, arow in enumerate(arows):
        rows.append(arow + [-x for x in arow] + [1.0])
        rhs.append(deficits[j])
        labels.append(["quality_elastic", j])
    for j, arow in enumerate(arows):
        rows.append(arow + [-x for x in arow] + [0.0])
        rhs.append(0.0)
        labels.append(["baseline_nonregression", j])
    for j in range(96):
        row = [0.0] * 97
        row[j] = 1.0
        rows.append(row)
        rhs.append(0.0)
        labels.append(["nonnegative_coefficient_part", j])
    rows.append([-1.0] * 96 + [0.0])
    rhs.append(-1.0)
    labels.append(["coefficient_l1", 0])
    for sign, bound, label in ((1.0, 0.0, "t_nonnegative"), (-1.0, -t0, "t_upper")):
        rows.append([0.0] * 96 + [sign])
        rhs.append(bound)
        labels.append([label, 0])
    start = [0.0] * 96 + [t0]
    need(len(rows) == 291 and model["row_labels"] == labels
         and model["coefficient_variable_order"] == "u_plus[48],u_minus[48],t",
         "complete row menu and variable order")
    need(model["rows_f64_hex"] == doubles_raw(x for row in rows for x in row).hex()
         and model["rhs_f64_hex"] == doubles_raw(rhs).hex()
         and model["start_f64_hex"] == doubles_raw(start).hex(),
         "all 28227 represented coefficients, RHS and elastic anchor")
    need(model["represented_proxy_model_only"] is True
         and model["exact_original_quality_acceptance_is_separate"] is True,
         "model scope remains explicit")
    _, changes = checked_hex_words(model["after_cleanup_quality_change_f64_hex"], 96)
    residuals = [change - delta for change, delta in zip(changes, deficits)]
    need(all(math.isfinite(x) for x in residuals)
         and model["after_cleanup_quality_residual_f64_hex"] == doubles_raw(residuals).hex()
         and model["after_cleanup_nonregression_residual_f64_hex"] == doubles_raw(changes).hex(),
         "all post-cleanup quality/nonregression residual words")
    need(model["after_cleanup_max_quality_violation"] == max(0.0, -min(residuals))
         and model["after_cleanup_max_nonregression_violation"] == max(0.0, -min(changes))
         and model["after_cleanup_residual_is_actual_proxy_not_pre_cleanup_Hildreth"] is True,
         "post-cleanup finite proxy summaries")
    return {"schema": "phase-I-local-model-data.v1", "normal": True,
            "scientific_quality_rows": 96, "model_rows": 291, "model_variables": 97,
            "stored_model_scalar_words": 28227 + 291 + 97,
            "original_floors_rebased": False, "all_post_cleanup_residual_words_checked": True,
            "matrix_entrywise_exact_contraction_verified": False,
            "Hildreth_replayed_or_optimized": False, "actual_quality_feasibility_claimed": False}
