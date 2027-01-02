"""Exact continuous empirical NDU analysis of already saved video outputs.

No model, training, activation, backend generation, or new holdout is performed.
Input is the pinned exact-pixel coefficient document from the companion reader.
"""
from fractions import Fraction as F
import hashlib
from math import isqrt

N = 34
BETA = F(1, 4)
W0 = F(263664964253, 2199023255552)
TOLERANCE = F(1, 1 << 40)
ROOT_BITS = 64
MAX_ROOTS = 48
MAX_MIDPOINTS = 40
MAX_BITS = 4096


def checked(value, bits=MAX_BITS):
    if not isinstance(value, F):
        value = F(value)
    if max(abs(value.numerator).bit_length(), value.denominator.bit_length()) > bits:
        raise ValueError("exact rational bit budget exceeded")
    return value


def parse_pair(value):
    if (not isinstance(value, list) or len(value) != 2
            or not all(isinstance(x, str) and len(x) <= 160 for x in value)):
        raise ValueError("bounded exact numerator/denominator strings required")
    n, d = (int(x) for x in value)
    if d <= 0:
        raise ValueError("positive rational denominator required")
    return checked(F(n, d), 512)


def encode(value):
    if isinstance(value, F):
        checked(value)
        return [str(value.numerator), str(value.denominator)]
    if isinstance(value, dict):
        return {k: encode(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [encode(v) for v in value]
    return value


def failure_record(error):
    raw = str(error).encode("utf-8", "backslashreplace")
    return {"type": type(error).__name__,
            "message_prefix": raw[:4096].decode("utf-8", "replace"),
            "message_bytes": len(raw), "message_sha256": hashlib.sha256(raw).hexdigest(),
            "message_complete": len(raw) <= 4096}


def retain_fraction(row, key, value):
    row[key] = value
    return checked(value)


class RootBudget:
    def __init__(self, journal):
        self.calls = 0
        self.max_q_bits = 0
        self.journal = journal
        journal.update(calls=0, max_q_bits=0, entries=[])

    def band(self, q):
        row = {"index": self.calls, "q": q, "phase": "DOMAIN"}
        self.journal["entries"].append(row)
        try:
            checked(q)
            if q < 1 or self.calls >= MAX_ROOTS:
                raise ValueError("root domain or count budget")
            self.calls += 1
            self.journal["calls"] = self.calls
            self.max_q_bits = max(self.max_q_bits, abs(q.numerator).bit_length(),
                                  q.denominator.bit_length())
            self.journal["max_q_bits"] = self.max_q_bits
            row["phase"] = "SCALE"
            scaled = q.numerator << (2 * ROOT_BITS)
            row["scaled_numerator"] = scaled
            row["integer_quotient"] = scaled // q.denominator
            row["phase"] = "ISQRT"
            k = isqrt(row["integer_quotient"])
            row["k"] = k
            left = k * k * q.denominator
            row["square_lower"] = left
            right = (k + 1) * (k + 1) * q.denominator
            row["square_strict_upper"] = right
            if not left <= scaled < right:
                raise ArithmeticError("integer square-root enclosure failed")
            row["phase"] = "ENDPOINTS"
            lo = retain_fraction(row, "lo", F(k, 1 << ROOT_BITS))
            hi = lo if left == scaled else retain_fraction(
                row, "hi", F(k + 1, 1 << ROOT_BITS))
            row["hi"] = hi
            witness = {
                "q": q, "k": str(k), "fractional_bits": ROOT_BITS,
                "square_lower": str(left), "scaled_numerator": str(scaled),
                "square_strict_upper": str(right), "exact_root": lo == hi,
            }
            row["witness"] = witness
            row["phase"] = "COMPLETE"
            return lo, hi, witness
        except BaseException as error:
            row["failed_phase"] = row["phase"]
            row["error"] = failure_record(error)
            row["phase"] = "FAILED"
            raise


def moments(values, journal):
    journal.update(values=values, phase="MEAN", partial_sum=F(0), current=None)
    if len(values) != N:
        raise ValueError("the fixed 34-window empirical law is required")
    for i, value in enumerate(values):
        journal["current"] = {"index": i, "value": value}
        journal["partial_sum"] += value
    mean = retain_fraction(journal, "mean", journal["partial_sum"] / N)
    journal.update(phase="VARIANCE", centered_sum=F(0))
    for i, value in enumerate(values):
        current = {"index": i, "value": value}
        journal["current"] = current
        current["centered"] = value - mean
        current["squared"] = current["centered"] ** 2
        journal["centered_sum"] += current["squared"]
    variance = retain_fraction(journal, "variance", journal["centered_sum"] / N)
    if variance < 0:
        raise ArithmeticError("negative exact variance")
    journal.update(phase="COMPLETE", current=None)
    return mean, variance


def value_band(values, budget, journal):
    journal.update(phase="MOMENTS", moments={})
    mean, variance = moments(values, journal["moments"])
    journal.update(mean=mean, variance=variance, phase="ROOT")
    q = retain_fraction(journal, "q", 1 + variance)
    lo, hi, witness = budget.band(q)
    result = {"mean": mean, "variance": variance, "root_lo": lo, "root_hi": hi,
              "root_witness": witness}
    journal["prepared_result"] = result
    journal["phase"] = "VALUE_INTERVAL"
    retain_fraction(result, "lower", mean - BETA * (hi - 1))
    retain_fraction(result, "upper", mean - BETA * (lo - 1))
    journal["phase"] = "COMPLETE"
    return result


def clip(value, lo, hi):
    return min(hi, max(lo, value))


def evaluate(rows, w, strong, budget, journal):
    journal.update(weight=w, strong=strong, phase="WEIGHT", values=[], slopes=[])
    checked(w)
    if not 0 <= w <= 1:
        raise ValueError("weight outside the declared interval")
    values, slopes = journal["values"], journal["slopes"]
    for i, (a, b, c, _) in enumerate(rows):
        current = {"index": i, "a": a, "b": b, "c": c}
        journal.update(phase="VALUES", current=current)
        values.append(retain_fraction(current, "value", -BETA - a * w * w - b * w - c))
    for i, (a, b, _, _) in enumerate(rows):
        current = {"index": i, "a": a, "b": b}
        journal.update(phase="SLOPES", current=current)
        slopes.append(retain_fraction(current, "slope", -2 * a * w - b))
    journal["phase"] = "SUPPORT"
    if any(not -F(5, 4) <= x <= -F(1, 4) for x in values):
        raise ValueError("quality support bound violated")
    journal.update(phase="VALUE_BAND", value_band={})
    record = value_band(values, budget, journal["value_band"])
    journal["prepared_result"] = record
    journal.update(phase="MEAN_SLOPE", partial_slope_sum=F(0))
    for i, slope in enumerate(slopes):
        journal["current"] = {"index": i, "slope": slope}
        journal["partial_slope_sum"] += slope
    mean_slope = retain_fraction(journal, "mean_slope", journal["partial_slope_sum"] / N)
    journal.update(phase="COVARIANCE", covariance_sum=F(0))
    for i, (v, s) in enumerate(zip(values, slopes)):
        current = {"index": i, "value": v, "slope": s}
        journal["current"] = current
        current["term"] = (v - record["mean"]) * (s - mean_slope)
        journal["covariance_sum"] += current["term"]
    cov = retain_fraction(journal, "covariance", journal["covariance_sum"] / N)
    journal.update(phase="GRADIENT_ENDPOINTS", gradient_endpoints=[])
    for key in ("root_lo", "root_hi"):
        journal["current"] = {"root_endpoint": key, "root": record[key]}
        endpoint = retain_fraction(journal["current"], "gradient",
                                   mean_slope - BETA * cov / record[key])
        journal["gradient_endpoints"].append(endpoint)
    glo, ghi = min(journal["gradient_endpoints"]), max(journal["gradient_endpoints"])
    journal.update(phase="GAP_BOUNDS", gradient_lo=glo, gradient_hi=ghi)
    fw = retain_fraction(journal, "frank_wolfe_gap", max(F(0), -w * glo, (1 - w) * ghi))
    dp_raw = retain_fraction(journal, "positive_unclipped", ghi / strong)
    dp = retain_fraction(journal, "positive_step", clip(dp_raw, F(0), 1 - w))
    dm_raw = retain_fraction(journal, "negative_unclipped", glo / strong)
    dm = retain_fraction(journal, "negative_step", clip(dm_raw, -w, F(0)))
    journal["positive_bound"] = ghi * dp - strong * dp * dp / 2
    journal["negative_bound"] = glo * dm - strong * dm * dm / 2
    sc = retain_fraction(journal, "strong_concavity_gap",
                         max(F(0), journal["positive_bound"], journal["negative_bound"]))
    gap = min(fw, sc)
    record.update(weight=w, mean_slope=mean_slope, covariance=cov,
                  gradient_lo=glo, gradient_hi=ghi, frank_wolfe_gap=fw,
                  strong_concavity_gap=sc, ideal_point_regret_upper=gap)
    retain_fraction(record, "global_value_upper", record["upper"] + gap)
    journal.update(phase="COMPLETE", current=None)
    return record


def validate_rows(document, journal):
    journal.update(phase="SHAPE", rows=[], identities=[])
    raw_rows = document.get("coefficient_rows")
    if not isinstance(raw_rows, list) or len(raw_rows) != N:
        raise ValueError("exact fixed coefficient rows required")
    rows, identities = [], journal["identities"]
    journal["parsed_rows"] = rows
    for ordinal, row in enumerate(raw_rows):
        work = {"ordinal": ordinal, "input": row, "phase": "IDENTITY", "parsed": {}}
        journal["rows"].append(work)
        identity = tuple(row[k] for k in ("window", "capture", "start"))
        work["identity"] = identity
        if any(type(x) is not int for x in identity):
            raise ValueError("fixed integer window identity required")
        if identity in identities:
            raise ValueError("duplicate window identity")
        identities.append(identity)
        work["phase"] = "EXACT_FIELDS"
        for key in ("a", "b", "c", "delivered_mse"):
            work["current_field"] = key
            work["parsed"][key] = parse_pair(row[key])
        a, b, c, delivered = (work["parsed"][k]
                              for k in ("a", "b", "c", "delivered_mse"))
        work["phase"] = "SUPPORT"
        if not (0 <= a <= 1 and 0 <= c <= 1 and 0 <= a + b + c <= 1
                and 0 <= delivered <= 1):
            raise ValueError("saved pixel curve support inconsistency")
        if a > 0:
            vertex = -b / (2 * a)
            work["vertex"] = vertex
            if 0 < vertex < 1:
                work["vertex_value"] = c - b * b / (4 * a)
                if work["vertex_value"] < 0:
                    raise ValueError("negative exact squared-error curve")
        work["phase"] = "FIXED_WEIGHT_JOIN"
        work["saved_w0_ideal"] = parse_pair(row["w0_ideal_mse"])
        work["derived_w0_ideal"] = a * W0 * W0 + b * W0 + c
        if work["saved_w0_ideal"] != work["derived_w0_ideal"]:
            raise ValueError("fixed weight coefficient join failed")
        rows.append((a, b, c, delivered))
        work["phase"] = "COMPLETE"
    journal["phase"] = "ORDER_AND_STRONG_CONCAVITY"
    if [x[0] for x in identities] != list(range(N)):
        raise ValueError("fixed window order mismatch")
    strong = retain_fraction(journal, "strong", F(3, 2) * sum(
        (x[0] for x in rows), F(0)) / N)
    if strong <= 0:
        raise ValueError("this nondegenerate solver requires positive average a")
    journal["phase"] = "COMPLETE"
    return rows, identities, strong


def solve(document, journal):
    if type(journal) is not dict or journal:
        raise ValueError("fresh caller-owned journal required")
    journal.update(status="ENTERED", phase="VALIDATING", validation={}, roots={},
                   point_attempts=[], history=[], search=[], first_error=None)
    try:
        rows, identities, strong = validate_rows(document, journal["validation"])
        journal.update(phase="POINTWISE_RESIDUAL", pointwise={
            "raw_pair": document.get("max_abs_pixel_error")})
        residual = parse_pair(document["max_abs_pixel_error"])
        journal["pointwise"]["observed_max_abs_pixel_error"] = residual
        if residual < 0:
            raise ValueError("nonnegative observed pixel residual required")
        r_px = F(1, 1 << 23)
        holds = residual <= r_px
        journal["pointwise"].update(pixel_error_upper=r_px, pointwise_bound_holds=holds)
        budget = RootBudget(journal["roots"])
        journal.update(phase="DELIVERED_VALUE", delivered={})
        delivered_values = []
        journal["delivered"]["values"] = delivered_values
        for i, row in enumerate(rows):
            journal["delivered"]["current"] = {"index": i, "mse": row[3]}
            delivered_values.append(retain_fraction(
                journal["delivered"]["current"], "value", -BETA - row[3]))
        delivered = value_band(delivered_values, budget, journal["delivered"])
        history = journal["history"]

        def add_point(w, label):
            work = {"label": label, "weight": w, "phase": "ENTERED"}
            journal["point_attempts"].append(work)
            try:
                value = evaluate(rows, w, strong, budget, work)
                history.append(value)
                return value
            except BaseException as error:
                work["failed_phase"] = work["phase"]
                work.update(phase="FAILED", error=failure_record(error))
                raise

        journal["phase"] = "INITIAL_POINTS"
        for w, label in ((W0, "fixed"), (F(0), "left"), (F(1), "right")):
            add_point(w, label)
        lo, hi = F(0), F(1)
        for row in history:
            if row["gradient_lo"] > 0:
                lo = max(lo, row["weight"])
            if row["gradient_hi"] < 0:
                hi = min(hi, row["weight"])
        status, midpoints = "BUDGET_LIMITED", 0
        journal["phase"] = "SEARCH"
        while True:
            step = {"midpoints_completed": midpoints, "bracket": [lo, hi], "phase": "BOUNDS"}
            journal["search"].append(step)
            best_index = max(range(len(history)), key=lambda i: history[i]["lower"])
            lower = history[best_index]["lower"]
            upper = min(row["global_value_upper"] for row in history)
            step.update(best_index=best_index, lower=lower, upper=upper)
            if lower > upper or lo > hi:
                raise ArithmeticError("global enclosure or maximizer bracket inconsistent")
            if upper - lower <= TOLERANCE:
                status = "TARGET_GAP_REACHED"
                break
            if midpoints >= MAX_MIDPOINTS:
                break
            step["phase"] = "MIDPOINT"
            w = retain_fraction(step, "weight", (lo + hi) / 2)
            row = add_point(w, "midpoint")
            midpoints += 1
            if row["gradient_lo"] > 0:
                lo = w
            elif row["gradient_hi"] < 0:
                hi = w
            else:
                best_index = max(range(len(history)), key=lambda i: history[i]["lower"])
                lower = history[best_index]["lower"]
                upper = min(x["global_value_upper"] for x in history)
                step.update(best_index=best_index, lower=lower, upper=upper)
                status = ("TARGET_GAP_REACHED" if upper - lower <= TOLERANCE
                          else "PRECISION_LIMITED")
                break
            step.update(phase="COMPLETE", resulting_bracket=[lo, hi])
        journal.update(phase="RESULT", numerical_status=status,
                       final_bracket=[lo, hi], midpoints=midpoints)
        selected, fixed = history[best_index], history[0]
        journal["selection"] = {"best_index": best_index, "selected": selected, "fixed": fixed}
        score_error = retain_fraction(journal["pointwise"], "score_error_upper",
                                      2 * r_px + r_px * r_px)
        round_error = retain_fraction(journal["pointwise"], "ndu_error_upper",
                                      F(5, 4) * score_error)
        result = {}
        journal["prepared_result"] = result
        result.update({
            "schema": "hepta.saved-video-continuous-ndu.v2", "status": status,
            "scope": {
                "empirical_posthoc_diagnostic": True, "new_holdout": False,
                "model_calls": 0, "training_updates": 0, "policy_activations": 0,
                "exact_saved_fp32_pixel_mse": True, "cost_included": False,
                "original_fixed_policy_unchanged": True,
            },
            "window_identities": identities, "fixed_weight": W0,
            "beta": BETA, "delta": F(1), "strong_concavity": strong,
            "target_gap": TOLERANCE, "history": history, "best_index": best_index,
            "empirical_optimizer_bracket": [lo, hi],
            "global_optimum_lower": lower, "global_optimum_upper": upper,
            "saved_delivered": delivered,
        })
        retain_fraction(result, "selected_ideal_regret_upper", upper - selected["lower"])
        retain_fraction(result, "ideal_optimum_minus_fixed_lower", lower - fixed["upper"])
        retain_fraction(result, "ideal_optimum_minus_fixed_upper", upper - fixed["lower"])
        retain_fraction(result, "ideal_optimum_minus_saved_delivered_lower",
                        lower - delivered["upper"])
        retain_fraction(result, "ideal_optimum_minus_saved_delivered_upper",
                        upper - delivered["lower"])
        delivery = {
            "assumed_ieee_sequence": "RN64_w_sub_mul_add_then_RN32_no_fma",
            "all_backend_equivalence_verified": False,
            "conditional_on_uniform_ieee_sequence": True,
            "observed_max_abs_pixel_error": residual,
            "pointwise_bound_holds": holds,
            "saved_backend_bridge_status": (
                "POINTWISE_BOUND_PASSED_GLOBAL_SEQUENCE_STILL_ASSUMED" if holds
                else "POINTWISE_BOUND_FAILED_NO_BACKEND_JOIN"),
            "pixel_error_upper": r_px, "score_error_upper": score_error,
            "ndu_error_upper": round_error,
            "selected_delivered_regret_upper": None,
            "delivered_optimum_minus_saved_upper": None,
        }
        result["delivery_contract"] = delivery
        if holds:
            retain_fraction(delivery, "selected_delivered_regret_upper",
                            upper - selected["lower"] + 2 * round_error)
            retain_fraction(delivery, "delivered_optimum_minus_saved_upper",
                            upper + round_error - delivered["lower"])
        result["budget"] = {
            "root_calls": budget.calls, "root_call_cap": MAX_ROOTS,
            "root_bits": ROOT_BITS, "midpoints": midpoints,
            "midpoint_cap": MAX_MIDPOINTS, "rational_bit_cap": MAX_BITS,
            "max_root_q_bits": budget.max_q_bits,
        }
        journal["phase"] = "ENCODING"
        encoded = encode(result)
        journal["encoded_result"] = encoded
        journal.update(status="COMPLETE", phase="COMPLETE")
        return encoded
    except BaseException as error:
        journal["failed_phase"] = journal["phase"]
        journal["first_error"] = failure_record(error)
        journal.update(status="FAILED", phase="FAILED")
        raise
