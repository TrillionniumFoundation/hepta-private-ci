"""Bit-exact power-of-two scaling audit; no floating multiply or model call."""
import hashlib
import struct
from fractions import Fraction as Q

SIGN = 1 << 63
FRAC = (1 << 52) - 1
MIN_GRID = Q(1, 1 << 1074)


class ScaleContractError(ValueError):
    pass


def count(work, key, amount=1):
    work[key] = work.get(key, 0) + amount


def ratio(integer, exponent):
    return Q(integer << exponent) if exponent >= 0 else Q(integer, 1 << -exponent)


def fields(word):
    if type(word) is not int or not 0 <= word < 1 << 64:
        raise ScaleContractError("uint64 F64 word")
    negative = bool(word & SIGN)
    exponent_field, fraction = (word >> 52) & 2047, word & FRAC
    if exponent_field == 2047:
        raise ScaleContractError("finite parameter required")
    if exponent_field:
        mantissa, exponent = (1 << 52) | fraction, exponent_field - 1075
    else:
        mantissa, exponent = fraction, -1074
    return negative, mantissa, exponent


def exact_word(negative, odd_mantissa, exponent):
    top = odd_mantissa.bit_length() - 1 + exponent
    if top >= -1022:
        ef = top + 1023
        if not 1 <= ef <= 2046:
            raise ScaleContractError("finite normal encoding")
        mantissa = odd_mantissa << (53 - odd_mantissa.bit_length())
        payload = (ef << 52) | (mantissa - (1 << 52))
    else:
        shift = exponent + 1074
        if shift < 0:
            raise ScaleContractError("inexact subnormal requested as exact")
        payload = odd_mantissa << shift
        if not 0 < payload < 1 << 52:
            raise ScaleContractError("subnormal encoding")
    return (SIGN if negative else 0) | payload


def scale_word(word, k):
    if type(k) is not int or not 0 <= k <= 1074:
        raise ScaleContractError("representable positive dyadic alpha")
    negative, mantissa, exponent = fields(word)
    if not mantissa:
        return {"word": word, "exact": True, "error": Q(0),
                "headroom": None, "rounded_nonzero_to_zero": False}
    trailing = (mantissa & -mantissa).bit_length() - 1
    odd = mantissa >> trailing
    canonical_exponent = exponent + trailing
    headroom = canonical_exponent + 1074
    scaled_exponent = canonical_exponent - k
    if scaled_exponent >= -1074:
        return {"word": exact_word(negative, odd, scaled_exponent),
                "exact": True, "error": Q(0), "headroom": headroom,
                "rounded_nonzero_to_zero": False}
    # All inexact cases lie on the subnormal grid, possibly rounding to min-normal.
    shift = -1074 - scaled_exponent
    lower = odd >> shift
    remainder = odd - (lower << shift)
    twice, divisor = 2 * remainder, 1 << shift
    rounded = lower + int(twice > divisor or (twice == divisor and lower & 1))
    if not 0 <= rounded <= 1 << 52:
        raise ScaleContractError("rounded subnormal/min-normal coefficient")
    predicted = (SIGN if negative else 0) | rounded
    error = rounded * MIN_GRID - ratio(odd, scaled_exponent)
    if negative:
        error = -error
    if abs(error) > MIN_GRID / 2:
        raise ScaleContractError("nearest-even error bound")
    return {"word": predicted, "exact": False, "error": error,
            "headroom": headroom, "rounded_nonzero_to_zero": rounded == 0}

def audit_head(weight_words, bias_words, k, work, heartbeat):
    if (len(weight_words) != 4096 * 64 or len(bias_words) != 4096
            or type(k) is not int or not 0 <= k <= 1074):
        raise ScaleContractError("fixed head and representable dyadic exponent")
    if k == 0:
        return {
            "status": "IDENTITY_MAP_EXISTING_FULLFIT_NOT_A_NEW_CANDIDATE",
            "alpha_exponent": 0, "parameter_transform": "reuse original bytes",
            "word_scan_performed": False, "finite_domain_reverified": False,
            "precondition": "same pinned predecessor finite-domain admission",
            "new_candidate": False, "model_replay_requested": False,
            "parameter_files_written": False, "max_row_parameter_error": Q(0)}
    row_errors = [Q(0)] * 4096
    minimum_headroom = None
    counts = {"words": 0, "exact": 0, "inexact": 0,
              "rounded_nonzero_to_zero": 0, "unchanged_words": 0,
              "predicted_nonzero_subnormal_words": 0}
    payloads = {}
    for name, words in (("weight", weight_words), ("bias", bias_words)):
        digest = hashlib.sha256()
        for index, word in enumerate(words):
            if index % 1024 == 0:
                heartbeat()
            count(work, "scale_words_attempted")
            scaled = scale_word(word, k)
            digest.update(struct.pack("<Q", scaled["word"]))
            row = index // 64 if name == "weight" else index
            row_errors[row] += abs(scaled["error"])
            counts["words"] += 1
            counts["exact" if scaled["exact"] else "inexact"] += 1
            counts["rounded_nonzero_to_zero"] += int(scaled["rounded_nonzero_to_zero"])
            counts["unchanged_words"] += int(scaled["word"] == word)
            payload = scaled["word"] & ~SIGN
            counts["predicted_nonzero_subnormal_words"] += int(0 < payload < 1 << 52)
            room = scaled["headroom"]
            if room is not None:
                minimum_headroom = room if minimum_headroom is None else min(minimum_headroom, room)
            count(work, "scale_words_completed")
        payloads[name] = digest.hexdigest()
    maximum = max(row_errors)
    if maximum > 65 * MIN_GRID / 2:
        raise ScaleContractError("65-coordinate row nearest-even bound")
    return {
        "status": "SOFTWARE_BIT_ARITHMETIC_AUDIT",
        "alpha_exponent": k, "word_scan_performed": True,
        "finite_domain_reverified": True, "counts": counts,
        "minimum_nonzero_exactness_headroom": minimum_headroom,
        "all_parameter_scalings_exact": counts["inexact"] == 0,
        "predicted_payload_sha256": payloads,
        "payload_identity_is_not_an_NPY_file_identity": True,
        "max_row_parameter_error": maximum,
        "error_scope": "max_j(sum_k abs(delta W_jk)+abs(delta b_j)); assumes |h|<=1",
        "rounding_model": "binary64 nearest-even with gradual underflow",
        "rounding_model_is_not_runtime_evidence": True,
        "new_candidate": counts["unchanged_words"] != counts["words"],
        "actual_scaled_weights_verified": False,
        "affine_or_tanh_error_qualified": False,
        "model_calls": 0, "floating_multiplications": 0,
        "parameter_files_written": False}
