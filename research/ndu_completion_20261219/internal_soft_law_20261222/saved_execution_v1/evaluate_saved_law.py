"""Tiny saved-payload stage for the existing bounded owner; no filesystem or model calls."""
import hashlib
import json
from fractions import Fraction
import struct
from saved_internal_law import need, new_work, saved_row
from saved_law_catalog import finite_catalog, ORDER
from law_snapshot_decode import new_decode_work, decode_snapshot, row_payload

NAMES = ("P_ids", "C_ids", "labels") + tuple(
    name + suffix for name in ORDER for suffix in (".snapshot", ".metrics", ".macs"))


def new_run_record():
    return dict(schema="hepta.saved-internal-law.execution.v1", input_bytes_reserved=0,
        input_bytes_hashed=0, attempted=[], completed=[], active_row=None, first_error=None,
        decode=new_decode_work(), law=new_work(), catalog=None, table_law_evaluated=False,
        physical_accepted=False, model_calls=0, reverse_calls=0, updates=0,
        exp_calls=0, log_calls=0, random_draws=0)


def evaluate_payloads(raw, expected, record, checkpoint, additional_fold=None):
    """expected is the independently authenticated capture/extraction manifest projection."""
    try:
        need(type(raw) is dict and type(expected) is dict and set(raw) == set(expected) == set(NAMES)
             and callable(checkpoint) and record == new_run_record()
             and (additional_fold is None or callable(additional_fold)), "fixed_payload_stage_admission")
        for name in NAMES:
            checkpoint()
            value, pin = raw[name], expected[name]
            need(type(value) is bytes and type(pin) is dict and set(pin) == {"bytes", "sha256"}
                 and type(pin["bytes"]) is int and 0 <= pin["bytes"] <= 24 << 20
                 and len(value) == pin["bytes"], "fixed_payload_pin:" + name)
            need(record["input_bytes_reserved"] + len(value) <= 80 << 20, "whole_payload_hash_cap")
            record["input_bytes_reserved"] += len(value)
            actual = hashlib.sha256(value).hexdigest()
            record["input_bytes_hashed"] += len(value)
            need(actual == pin["sha256"], "complete_payload_SHA:" + name)
        need(len(raw["P_ids"]) == len(raw["labels"]) == 1078 * 8
             and len(raw["C_ids"]) == 512 * 8, "fixed_identity_payload_sizes")
        ids, cids = struct.unpack("<1078q", raw["P_ids"]), struct.unpack("<512q", raw["C_ids"])
        labels = struct.unpack("<1078q", raw["labels"])
        rows = {}
        for name in ORDER:
            record["attempted"].append(name)
            snapshot = decode_snapshot(raw[name + ".snapshot"], raw["P_ids"], raw["labels"], record["decode"])
            rows[name] = []
            for index in range(1078):
                checkpoint()
                record["active_row"] = dict(policy=name, index=index, id=ids[index])
                payload = row_payload(snapshot, index, raw[name + ".metrics"], raw[name + ".macs"],
                                      record["decode"])
                rows[name].append(saved_row(payload, labels[index], record["law"]))
            record["completed"].append(name)
        record["active_row"] = None
        checkpoint()
        record["catalog"] = finite_catalog(ids, cids, rows)
        need(record["law"]["rows_attempted"] == record["law"]["rows_completed"] == 3234
             and record["decode"]["member_count"] == 42
             and all(v["complete"] for v in record["decode"]["archives"])
             and record["decode"]["row_copy_reserved"] == record["decode"]["row_copy_returned"]
             and record["input_bytes_reserved"] == record["input_bytes_hashed"],
             "complete_saved_law_stage")
        if additional_fold is not None:
            checkpoint()
            additional_fold(ids, cids, rows, record)
        record["table_law_evaluated"] = True
        return record
    except BaseException as error:
        if record.get("first_error") is None:
            record["first_error"] = dict(type=type(error).__name__, message=str(error)[:1000])
        raise


def encode_record(record):
    def exact(value):
        if type(value) is Fraction:
            return {"numerator": str(value.numerator), "denominator": str(value.denominator)}
        raise TypeError("unsupported_result_type")
    raw = (json.dumps(record, default=exact, sort_keys=True, allow_nan=False) + "\n").encode("utf-8")
    need(len(raw) <= 16 << 20, "complete_result_byte_cap")
    return raw


def qualification():
    from law_cases import run_cases
    from law_format_cases import run_format_cases
    a, b = run_cases(), run_format_cases()
    need(a["passed"] and b["passed"] and len(a["names"]) == 14 and len(b["names"]) == 4,
         "eighteen_fixed_law_and_format_cases")
    return dict(passed=True, cases=18, law=a, format=b, no_model=True)
