"""SOURCE_ONLY: checked local-tube declarations from retained strict evidence.

Consumes external strict center-bridge evidence and saved original GLOBAL
bounds. Does not run the point evaluator, original bound core, isqrt or model.
The caller must separately establish the full-byte provenance of both reports.
"""
from fractions import Fraction as Q
import hashlib
import math
import struct
from hcsn_trunk_tube import Upper, RADII
from hcsn_influence_bounds import EPSILON
from raw32_residual_intervals import need

ORIGINAL_GLOBAL_TRACE = (
    1475412, "5430e47a9799b5a971befcc1735a6d46b9e9d16a2d2e80e28cb8409aca0c7b83")
CASES = {"T0": ("image", 784, 25), "T1": ("speech", 4096, 128),
         "T2": ("speech", 33, 2)}


def receipt(value):
    need(type(value) is dict and type(value.get("bytes")) is int and value["bytes"] > 0
         and type(value.get("sha256")) is str and len(value["sha256"]) == 64
         and all(x in "0123456789abcdef" for x in value["sha256"]),
         "explicit complete-artifact receipt")
    return value["bytes"], value["sha256"]


def local_tubes_from_saved(bridge_case_journal, global_case_row, anchor_words,
                           inverse_sigma_upper, bridge_receipt, global_trace_receipt, journal):
    need(type(journal) is dict and not journal, "fresh local-input journal")
    journal.update(status="STARTED", rows=[], first_error=None, words_completed=0,
                   new_isqrt_calls=0, new_core_bound_calls=0, new_model_calls=0,
                   caller_byte_provenance_was_not_verified_here=True)
    g = None
    try:
        g = Upper(128)
        bridge_id = receipt(bridge_receipt)
        need(receipt(global_trace_receipt) == ORIGINAL_GLOBAL_TRACE,
             "unchanged original actual GLOBAL trace identity")
        b = bridge_case_journal
        old = global_case_row
        need(type(b) is dict and b["status"] == "COMPLETE" and
             type(old) is dict and old["status"] == "COMPLETE" and old["candidate_returned"] is True,
             "complete retained bridge and original GLOBAL case")
        br, gr, gj = b["result"], old["result"], old["candidate_journal"]
        case_id = br["case_id"]
        need(case_id in CASES, "fixed original three traces")
        kind, length, reads = CASES[case_id]
        need(old["fixture"] == case_id and type(old["radius_index"]) is int and
             old["radius_index"] in (1, 2, 3) and type(old["radius"]) is Q
             and old["radius"] == RADII[old["radius_index"]] and
             gr["uniform_radius"] == old["radius"] and
             gr["status"] == "GLOBAL_REAL_LIFT_BOUND" and
             gj["status"] == "COMPLETE" and gj["result"] == gr,
             "unchanged positive-radius actual GLOBAL result")
        need(br["kind"] == gr["kind"] == kind and
             br["valid_length"] == gr["valid_length"] == length and
             br["reads"] == gr["reads"] == reads and br["generation"] == gr["generation"]
             and br["binding_sha256"] == gr["binding_sha256"],
             "same source/parameter generation, case and clock")
        need(br["exact_original_residual_scale_word_observed"] is False and
             br["source_residual_scale_interval"] == (Q(0), Q(1)) and
             br["status"] == "FIXED_TRACE_REAL_LIFT_BRIDGE_WITH_COARSE_SOURCE_SCALE",
             "default bridge does not infer a missing source-scale word")
        need(type(anchor_words) is tuple and len(anchor_words) == reads and
             type(inverse_sigma_upper) is tuple and len(inverse_sigma_upper) == reads and
             len(b["steps"]) == len(gj["steps"]) == reads,
             "complete local input menu")
        journal.update(case_id=case_id, radius=old["radius"],
                       bridge_receipt=dict(bridge_receipt),
                       original_global_trace_receipt=dict(global_trace_receipt))
        local = []
        for i in range(reads):
            row = dict(ordinal=i, status="STARTED", words_completed=0)
            journal["rows"].append(row)
            baseline, original = b["steps"][i], gj["steps"][i]
            need(baseline["ordinal"] == original["ordinal"] == i and
                 baseline["status"] == original["status"] == "COMPLETE" and
                 original["normalization"]["mode"] == "GLOBAL" and
                 original["normalization"]["baseline_FP_bridge_assumed"] is False,
                 "same complete saved tick")
            raw = anchor_words[i]
            need(type(raw) is bytes and len(raw) == 256 and
                 hashlib.sha256(raw).hexdigest() == baseline["layer1_input_sha256"],
                 "exact saved layer1 anchor words")
            energy = Q(0)
            for word, in struct.iter_unpack("<d", raw):
                need(math.isfinite(word), "finite saved anchor")
                x = Q.from_float(word)
                energy = g.add(energy, g.q(x*x))
                row["words_completed"] += 1
                journal["words_completed"] += 1
            energy /= 32
            lower = g.q(baseline["saved_input_rms_lower"])
            B = g.q(baseline["baseline_real_to_saved_input_error"])
            E = g.q(original["layer1_input_error"])
            A = g.q(inverse_sigma_upper[i])
            need(0 < A <= 1024 and lower*lower <= energy, "root-free local certificate inputs")
            radius = g.add(B, E)
            floor = max(Q(0), lower-radius)
            sigma2 = g.add(EPSILON, g.mul(floor, floor))
            need(g.mul(g.mul(A, A), sigma2) >= 1, "complete center-plus-parameter tube square")
            declaration = dict(anchor_words=raw, anchor_rms_lower=lower,
                baseline_real_to_saved_input_error=B, inverse_sigma_upper=A,
                external_bridge_receipt_sha256=bridge_id[1])
            local.append(declaration)
            row.update(status="COMPLETE", anchor_sha256=baseline["layer1_input_sha256"],
                saved_anchor_squared_rms=energy, baseline_error=B, parameter_error=E,
                total_radius=radius, minimum_rms=floor, sigma_squared_lower=sigma2,
                inverse_sigma_upper=A, effective_lipschitz=min(Q(4096), 4*A))
        result = dict(status="CONDITIONAL_LOCAL_INPUTS_WITH_SQUARES_CHECKED",
            case_id=case_id, uniform_radius=old["radius"], local_tubes=tuple(local),
            original_GLOBAL_output_error=gr["output_error"],
            required_future_output_bits=128, required_future_rate_envelopes=None,
            required_same_full_norm_object=True, original_norms_not_recomputed=True,
            source_and_certificate_whole_byte_provenance_remains_external=True,
            perturbed_machine_roundoff_bound=False, new_core_or_model_execution=False,
            narrower_or_non_saturated_result_not_required=True,
            no_original_result_overwritten=True)
        journal.update(status="COMPLETE", result=result)
        return result
    except BaseException as error:
        journal.update(status="FAILED_OR_REFUSED", first_error=dict(
            type=type(error).__name__, message=str(error)[:4096]))
        raise
    finally:
        if g is not None:
            journal["work"] = g.metadata()


def exact_hex_export(value):
    """Exact private evidence encoding; no decimal huge-integer conversion."""
    if type(value) is Q:
        return {"numerator_hex": hex(value.numerator), "denominator_hex": hex(value.denominator)}
    if type(value) is int:
        return value if value.bit_length() <= 53 else {"integer_hex": hex(value)}
    if type(value) is bytes:
        return {"bytes_hex": value.hex()}
    if type(value) is dict:
        need(all(type(key) is str for key in value), "string evidence keys")
        return {key: exact_hex_export(item) for key, item in value.items()}
    if type(value) in (list, tuple):
        return [exact_hex_export(item) for item in value]
    if value is None or type(value) in (str, bool):
        return value
    raise TypeError("unsupported exact private evidence value")
