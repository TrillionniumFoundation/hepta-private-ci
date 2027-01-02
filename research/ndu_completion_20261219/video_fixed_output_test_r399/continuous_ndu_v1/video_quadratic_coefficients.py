"""Exact saved FP32 quadratic MSE coefficients; no optimizer or model call."""

from video_quadratic_io import ARCHIVE_BYTES, ARCHIVE_SHA256, ROLES
from video_quadratic_io import BINDING_BYTES, BINDING_SHA256
from video_quadratic_io import error_record, load_fixed_inputs, read_pinned, require

WINDOWS = 34
PIXELS = 12288
W0_NUMERATOR = 263664964253
W0_DENOMINATOR = 2199023255552
INTEGER_BITS = 512


def dyadic(word):
    """Return canonical nonnegative m*2**e, accepting both signed zeros."""
    magnitude = word & 0x7fffffff
    exponent = (word >> 23) & 255
    require(exponent != 255, "non-finite FP32 word")
    if magnitude == 0:
        return 0, 0
    require((word >> 31) == 0, "negative FP32 word")
    require(magnitude <= 0x3f800000, "FP32 word exceeds one")
    mantissa = word & 0x7fffff
    if exponent:
        mantissa |= 1 << 23
        power = exponent - 150
    else:
        power = -149
    trailing = (mantissa & -mantissa).bit_length() - 1
    return mantissa >> trailing, power + trailing


def pair(numerator, denominator):
    require(type(numerator) is int and type(denominator) is int and denominator > 0,
            "invalid exact pair")
    require(max(abs(numerator).bit_length(), denominator.bit_length()) <= INTEGER_BITS,
            "integer retention bound")
    return [str(numerator), str(denominator)]


def reduce_window(words, ordinal, capture, start, work, counts):
    row = {"window": ordinal, "capture": capture, "start": start,
           "phase": "VALIDATING", "words_validated": 0, "pixels_reduced": 0,
           "numerators": {"a": 0, "b": 0, "c": 0, "delivered_mse": 0},
           "minimum_exponent": 0, "current": None}
    work.append(row)
    base = ordinal * PIXELS
    minimum = 0
    for pixel in range(PIXELS):
        for role in ROLES:
            word = words[role][base + pixel]
            row["current"] = {"phase": "VALIDATE", "pixel": pixel,
                              "role": role, "word_hex": format(word, "08x")}
            mantissa, exponent = dyadic(word)
            minimum = min(minimum, exponent) if mantissa else minimum
            row["minimum_exponent"] = minimum
            row["words_validated"] += 1
            counts["fp32_words_validated"] += 1
            counts["fp32_dyadic_decodes"] += 1
            if (word & 0x7fffffff) == 0:
                counts["negative_zero_words" if word >> 31 else "positive_zero_words"] += 1
    require(-149 <= minimum <= 0, "FP32 common exponent range")
    denominator = PIXELS << (-2 * minimum)
    row["denominator"] = denominator
    row["phase"] = "REDUCING"
    sums = row["numerators"]
    pixel_max = -1
    witness = None
    p, q = W0_NUMERATOR, W0_DENOMINATOR
    for pixel in range(PIXELS):
        current = {"phase": "SCALE", "pixel": pixel, "scaled": {}, "words_hex": {}}
        row["current"] = current
        for role in ROLES:
            word = words[role][base + pixel]
            current["role"] = role
            current["words_hex"][role] = format(word, "08x")
            mantissa, exponent = dyadic(word)
            current["scaled"][role] = mantissa << (exponent - minimum) if mantissa else 0
            counts["fp32_dyadic_decodes"] += 1
        c, f, t, delivered = (current["scaled"][role] for role in ROLES)
        d, r, rd = f - c, c - t, delivered - t
        current.update(phase="SUMS", difference=d, residual=r, delivered_residual=rd)
        current["operation"] = "a += difference^2"
        sums["a"] += d * d
        current["operation"] = "b += 2*residual*difference"
        sums["b"] += 2 * r * d
        current["operation"] = "c += residual^2"
        sums["c"] += r * r
        current["operation"] = "delivered_mse += delivered_residual^2"
        sums["delivered_mse"] += rd * rd
        current["operation"] = "absolute delivered minus ideal(w0)"
        error_num = abs((delivered - c) * q - p * d)
        current["pixel_error_numerator"] = error_num
        if error_num > pixel_max:
            pixel_max = error_num
            witness = {"window": ordinal, "pixel": pixel,
                       "words_hex": dict(current["words_hex"])}
            row["pixel_error_witness"] = witness
            row["pixel_error_numerator"] = pixel_max
        row["pixels_reduced"] += 1
        counts["pixel_tuples_reduced"] += 1
    row["phase"] = "PREPARING_RESULT"
    require(0 <= sums["a"] <= denominator and 0 <= sums["c"] <= denominator
            and 0 <= sums["delivered_mse"] <= denominator
            and abs(sums["b"]) <= 2 * denominator, "coefficient support bound")
    row["ideal_terms"] = {
        "a_p_squared": sums["a"] * p * p,
        "b_p_q": sums["b"] * p * q,
        "c_q_squared": sums["c"] * q * q,
    }
    ideal_num = sum(row["ideal_terms"].values())
    ideal_den = denominator * q * q
    row["ideal_numerator"] = ideal_num
    row["ideal_denominator"] = ideal_den
    require(0 <= ideal_num <= ideal_den, "ideal RGB convex-mixture MSE bound")
    result = {"window": ordinal, "capture": capture, "start": start}
    row["prepared_result"] = result
    for field in ("a", "b", "c", "delivered_mse"):
        result[field] = pair(sums[field], denominator)
    result["w0_ideal_mse"] = pair(ideal_num, ideal_den)
    result["delivered_minus_w0_ideal_mse"] = pair(
        sums["delivered_mse"] * q * q - ideal_num, ideal_den)
    pixel_den = q << (-minimum)
    result["max_abs_pixel_error"] = pair(pixel_max, pixel_den)
    result["pixel_error_witness"] = witness
    result["common_binary_exponent"] = minimum
    result["common_denominator"] = str(denominator)
    result["coefficient_integer_numerators"] = {
        name: str(value) for name, value in sums.items()
    }
    row["phase"] = "COMPLETE"
    row["current"] = None
    counts["windows_completed"] += 1
    return result, (pixel_max, pixel_den), witness


def extract_saved_coefficients(archive_path, binding_path, journal):
    require(type(journal) is dict and not journal, "fresh caller-owned journal required")
    counts = {
        "windows_completed": 0, "fp32_words_validated": 0,
        "fp32_dyadic_decodes": 0, "pixel_tuples_reduced": 0,
        "positive_zero_words": 0, "negative_zero_words": 0,
        "model_calls": 0, "torch_imports": 0, "pickle_executions": 0,
        "optimizer_calls": 0, "root_calls": 0,
    }
    journal.update(schema="hepta.video.saved-fp32.quadratic-journal.v1",
                   status="ENTERED", counts=counts, io={}, windows=[],
                   coefficient_rows=[], first_error=None, secondary_errors=[])
    result = None
    primary = None
    try:
        words, captures, starts, binding = load_fixed_inputs(
            archive_path, binding_path, journal["io"])
        require(binding["frozen_test_weight"] == {
            "numerator": str(W0_NUMERATOR), "denominator": str(W0_DENOMINATOR)},
            "frozen test weight")
        journal["status"] = "REDUCING"
        maximum = (0, 1)
        maximum_witness = None
        for ordinal in range(WINDOWS):
            row, pixel_error, witness = reduce_window(
                words, ordinal, captures[ordinal], starts[ordinal],
                journal["windows"], counts)
            journal["coefficient_rows"].append(row)
            if maximum_witness is None or (
                    pixel_error[0] * maximum[1] > maximum[0] * pixel_error[1]):
                maximum, maximum_witness = pixel_error, witness
                journal["maximum_pixel_error"] = pair(*maximum)
                journal["maximum_pixel_error_witness"] = maximum_witness
        require((counts["windows_completed"], counts["fp32_words_validated"],
                 counts["fp32_dyadic_decodes"], counts["pixel_tuples_reduced"]) ==
                (34, 1671168, 3342336, 417792), "fixed complete work counts")
        counts["tar_members_whole_checked"] = len(journal["io"]["tar_members"])
        counts["zip_members_whole_read"] = sum(
            len(item["members"]) for item in journal["io"]["zip_members"])
        result = {
            "schema": "hepta.video.saved-fp32.quadratic-coefficients.v1",
            "objective_family": binding["objective_family"],
            "w0": [str(W0_NUMERATOR), str(W0_DENOMINATOR)],
            "coefficient_rows": journal["coefficient_rows"],
            "max_abs_pixel_error": pair(*maximum),
            "max_abs_pixel_error_witness": maximum_witness,
            "archive": {"bytes": ARCHIVE_BYTES, "sha256": ARCHIVE_SHA256},
            "member_pins": binding["members"],
            "metadata_pins": [
                {"tar_member": item["tar_member"], "metadata": item["metadata"]}
                for item in binding["pytorch_zip"]
            ],
            "reading_scope": {
                "window_count": 34, "shape": binding["shape"], "stride": binding["stride"],
                "storage_offset": 0, "roles": list(ROLES),
                "real_affine_curve": True, "original_policy_changed": False,
                "new_heldout_claim": False,
            },
            "counts": counts,
        }
        journal["prepared_result"] = result
    except BaseException as error:
        primary = error
        journal["first_error"] = error_record(error)
        journal["status"] = "FAILED"
    finally:
        for name, path, size, sha in (
                ("archive_after", archive_path, ARCHIVE_BYTES, ARCHIVE_SHA256),
                ("binding_after", binding_path, BINDING_BYTES, BINDING_SHA256)):
            journal["io"][name] = {}
            try:
                read_pinned(path, size, sha, journal["io"][name], keep=False)
            except BaseException as error:
                record = error_record(error)
                if primary is None:
                    primary = error
                    journal["first_error"] = record
                else:
                    journal["secondary_errors"].append(record)
                journal["status"] = "FAILED"
        counts["input_file_bytes_read"] = sum(
            journal["io"].get(name, {}).get("bytes_read", 0) for name in
            ("binding_read", "archive_before", "archive_after", "binding_after"))
    if primary is not None:
        raise primary
    journal["status"] = "COMPLETE"
    return result
