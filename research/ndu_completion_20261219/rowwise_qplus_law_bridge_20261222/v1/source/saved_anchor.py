"""Consume the original saved V3 proof and means; never rerun its proposal or scorer."""
from fractions import Fraction
import hashlib
from interval_math import Interval, SCALE, read_bounded_exact_record
from pinned_inputs import read_json, C_HEX
from forward_ledger import need

GATES = {"nonzero", "positive_LB", "reference_lower_confirms_LB", "positive_transferred_q_LB",
         "Pstar_interval_gain", "qplus_interval_gain", "Pstar_F64_gain", "qplus_F64_gain"}


def read_interval(value):
    need(type(value) is dict and set(value) == {"lo", "hi", "denominator_power"}
         and value["denominator_power"] == 160, "saved_interval_shape")
    for key in ("lo", "hi"):
        text = value[key]
        need(type(text) is str and len(text) <= 80 and text.lstrip("-").isascii()
             and text.lstrip("-").isdigit() and str(int(text)) == text, "small_interval_endpoint")
    return Interval(int(value["lo"]), int(value["hi"]))


def load_anchor(pin, seed, model_identity, checkpoint_metadata):
    value = read_json(pin)
    need(value["passed"] is True and value["seed"] == seed and value["complete_inputs"] == 512
         and value["completed_metric_rows"] == 2048 and value["completed_comparison_rows"] == 512
         and value["old_c_accept"] == 0, "complete_old_V3_seed")
    hashes = {k: v["sha256"] for k, v in model_identity.items()}
    need(value["identity_before"] == value["identity_after"] == hashes
         and value["source_checkpoint"] == checkpoint_metadata, "same_old_V3_model")
    acceptance = value["acceptance"]
    need(acceptance["accepted"] is True and set(acceptance["tests"]) == GATES
         and all(v is True for v in acceptance["tests"].values()), "all_old_V3_gates")
    need(value["candidate"]["c_hex"] == C_HEX[seed]
         and acceptance["c_proposed"].hex() == acceptance["c_accepted"].hex() == C_HEX[seed], "old_V3_actual_c")
    text = acceptance["transferred_LB_q"]
    old = read_bounded_exact_record(text)
    floor_integer = old.numerator * SCALE // old.denominator
    floor = Fraction(floor_integer, SCALE)
    remainder = old - floor
    need(old > 0 and 0 <= remainder < Fraction(1, SCALE), "old_LB_downward_truncation")
    mean = read_interval(acceptance["paired_mean_intervals"]["qplus_gain"])
    need(mean.lo > 0 and mean.upper() >= old, "old_saved_mean_no_contradiction")
    record = dict(seed=seed, source_pin=dict(pin), c_hex=C_HEX[seed], all_old_gates=dict(acceptance["tests"]),
                  old_strict_LB_field_bytes=len(text.encode("ascii")),
                  old_strict_LB_field_sha256=hashlib.sha256(text.encode("ascii")).hexdigest(),
                  old_strict_LB_floor_160=Interval(floor_integer, floor_integer).record(),
                  truncation=dict(rounding="down", exact_nonnegative=True, exact_less_than_2_pow_minus_160=True,
                                  remainder_numerator_bits=remainder.numerator.bit_length(),
                                  remainder_denominator_bits=remainder.denominator.bit_length()),
                  old_saved_qplus_mean_interval=mean.record(),
                  old_mean_lower_confirms_old_LB=mean.lower() >= old,
                  old_source_publication="9fdf7a06df0ba109d00be58aca43f67100677512",
                  scope="Retained 512 training inputs, same original model, saved actual V3 endpoint laws.")
    return floor, mean, record

