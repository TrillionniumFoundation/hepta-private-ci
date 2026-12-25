"""One saved-law pass shared by both folds; no model construction or execution."""
from fractions import Fraction
from functools import partial
import struct
import time
import numpy as np
from rescore_arrays import need, decode, data_gate, table_gate
from saved_law_catalog import ORDER
import evaluate_saved_law as evaluate
from conditional_law_fold import attach_conditional
import conditional_law_cases as cases

COPY_CAP, HASH_CAP = 2 << 20, 2 << 20
TABLE_SUFFIXES = (".P1078", ".C512")


def new_record():
    return dict(phase="not_started", prepared=False, started=False, complete=False,
        first_error=None, decode=dict(archives=[], members=0, reserved_bytes=0, returned_bytes=0),
        copy_reserved=0, copy_returned=0, payload_hash_reserved=0, payload_hash_completed=0,
        old_F64_conversions=0, payload_pins={}, old_payload_pins={}, data_join=None,
        expected_law_rows=3234, model_calls=0, reverse_calls=0, training_updates=0,
        exp_calls=0, log_calls=0, random_draws=0)


def copy_bytes(value, record):
    need(type(value) is np.ndarray and record["copy_reserved"] + value.nbytes <= COPY_CAP,
         "bounded_adapter_raw_payload_copy")
    record["copy_reserved"] += value.nbytes
    raw = value.tobytes(order="C")
    record["copy_returned"] += len(raw)
    return raw


def payload_pin(raw, record, pin):
    need(record["payload_hash_reserved"] + len(raw) <= HASH_CAP, "adapter_payload_hash_cap")
    record["payload_hash_reserved"] += len(raw)
    result = pin(raw)
    record["payload_hash_completed"] += len(raw)
    return result


def prepare(raw, inputs, snapshot_pins, record, pin, checkpoint):
    need(record == new_record(), "fresh_saved_consumer_study")
    record["phase"] = "NPZ_admission"
    try:
        fixed = {"train", "cohort"}
        fixed |= {"old:" + name + suffix for name in ORDER for suffix in TABLE_SUFFIXES}
        fixed |= {"captured:" + name + ".P1078" for name in ORDER}
        snapshots = {"snapshot:" + name for name in ORDER}
        need(set(raw) == fixed | snapshots and set(snapshot_pins) == snapshots,
             "exact_fourteen_scientific_inputs")
        tables = {}
        for name in sorted(fixed):
            checkpoint()
            tables[name] = decode(raw[name], name, record["decode"])
        data, cohort = tables["train"], tables["cohort"]
        indices = data_gate(data, cohort, {"common": inputs["original_data_gate_common"]})
        need(tuple(data["id"].tolist()) == tuple(inputs["train_ids"])
             and tuple(cohort["id"].tolist()) == tuple(inputs["constraint_ids"]),
             "fixed_real_P1078_C512_order")
        payload = dict(P_ids=copy_bytes(data["id"], record),
                       C_ids=copy_bytes(cohort["id"], record),
                       labels=copy_bytes(data["label"], record))
        p_x, c_x = copy_bytes(data["x"], record), copy_bytes(cohort["x"], record)
        old_tables, expected = {}, {}
        for name in ORDER:
            old, old_c = (tables["old:" + name + suffix] for suffix in TABLE_SUFFIXES)
            current = tables["captured:" + name + ".P1078"]
            table_gate(old, data["id"], True); table_gate(current, data["id"], True)
            need(set(old_c) == set(old), "old_C512_eight_members")
            for key in old:
                need(old_c[key].dtype == old[key].dtype
                     and old_c[key].shape == old[key][:512].shape
                     and copy_bytes(old_c[key], record) == copy_bytes(old[key][:512], record),
                     "original_C512_exact_P1078_projection")
            snapshot = raw["snapshot:" + name]
            need(type(snapshot) is bytes and len(snapshot) == snapshot_pins["snapshot:" + name]["bytes"],
                 "admitted_snapshot_complete_length")
            payload[name + ".snapshot"] = snapshot
            expected[name + ".snapshot"] = snapshot_pins["snapshot:" + name]
            payload[name + ".metrics"] = copy_bytes(current["metrics"], record)
            payload[name + ".macs"] = copy_bytes(current["macs"], record)
            old_metrics, old_macs = copy_bytes(old["metrics"], record), copy_bytes(old["macs"], record)
            record["old_payload_pins"][name] = {
                "metrics": payload_pin(old_metrics, record, pin), "macs": payload_pin(old_macs, record, pin)}
            m, c = struct.unpack("<4312d", old_metrics), struct.unpack("<1078d", old_macs)
            values = []
            for i in range(1078):
                need(record["old_F64_conversions"] + 5 <= 16170, "old_table_conversion_cap")
                record["old_F64_conversions"] += 5
                values.append(tuple(Fraction.from_float(v) for v in (*m[4*i:4*i+4], c[i])))
            old_tables[name] = values
        need(record["decode"]["members"] == 80
             and all(a["complete"] and a["error"] is None for a in record["decode"]["archives"])
             and record["copy_reserved"] == record["copy_returned"] == 1462784
             and record["old_F64_conversions"] == 16170, "complete_fixed_saved_preparation")
        for name, value in payload.items():
            if not name.endswith(".snapshot"):
                expected[name] = payload_pin(value, record, pin)
        record["payload_pins"] = expected
        record["data_join"] = dict(P_ids=expected["P_ids"], C_ids=expected["C_ids"],
            labels=expected["labels"], P_x=payload_pin(p_x, record, pin),
            C_x=payload_pin(c_x, record, pin), C_row_indices=indices.tolist(),
            known_training_domain=True, independent_holdout=False)
        need(record["payload_hash_reserved"] == record["payload_hash_completed"] == 1094144,
             "complete_adapter_payload_hashes")
        record["prepared"] = True; record["phase"] = "prepared"
        return payload, expected, old_tables, p_x, c_x
    except BaseException as error:
        record["first_error"] = dict(type=type(error).__name__, message=str(error)[:1000])
        raise


def run(prepared, feature_raw, q32_raw, deadline, record, evaluation):
    need(record["prepared"] and not record["started"] and record["first_error"] is None,
         "one_shared_saved_law_execution")
    record["started"] = True; record["phase"] = "single_3234_row_pass"
    def checkpoint():
        need(time.monotonic() < deadline, "saved_law_work_deadline")
    payload, expected, old, p_x, c_x = prepared
    callback = partial(attach_conditional, old_tables=old, feature_raw=feature_raw,
                       q32_raw=q32_raw, p_x=p_x, c_x=c_x, checkpoint=checkpoint)
    try:
        evaluate.evaluate_payloads(payload, expected, evaluation, checkpoint, additional_fold=callback)
        need(evaluation["table_law_evaluated"] is True
             and evaluation["conditional_catalog"]["complete"] is True, "both_folds_share_complete_rows")
        record["complete"] = True; record["phase"] = "complete"
    except BaseException as error:
        record["first_error"] = dict(type=type(error).__name__, message=str(error)[:1000])
        raise


def evaluation_summary(evaluation):
    if evaluation is None:
        return dict(status="not_created")
    conditional = evaluation.get("conditional_catalog")
    return dict(status="complete" if evaluation["table_law_evaluated"] else "incomplete",
        first_error=evaluation["first_error"], attempted=evaluation["attempted"],
        completed=evaluation["completed"], active_row=evaluation["active_row"],
        law=evaluation["law"], decode=evaluation["decode"],
        constant_catalog_computed=evaluation["catalog"] is not None,
        conditional=None if conditional is None else {k: v for k, v in conditional.items() if k != "result"},
        complete_results_location="LAW_RESULT.json when serialization and readback succeeded",
        physical_accepted=False)


def new_cases():
    return dict(passed=False, started=False, first_error=None, cases_completed=0,
        cases=[dict(name=n, status="not_run", error=None) for n in cases.NAMES],
        old_qualifications_replayed=0, model_calls=0, quantizer_calls=0,
        LP_calls=0, random_draws=0)


def run_cases(record, deadline):
    need(record == new_cases(), "one_fresh_conditional_eight_case_stage")
    record["started"] = True
    functions = (cases.case0, cases.case1, cases.case2, cases.case3,
                 cases.case4, cases.case5, cases.case6, cases.case7)
    try:
        for row, function in zip(record["cases"], functions):
            need(time.monotonic() < deadline, "conditional_case_deadline_before")
            row["status"] = "started"
            try:
                function()
                row["status"] = "returned"
                need(time.monotonic() < deadline, "conditional_case_deadline_after")
                row["status"] = "complete"; record["cases_completed"] += 1
            except BaseException as error:
                row["error"] = dict(type=type(error).__name__, message=str(error)[:1000])
                raise
        need(record["cases_completed"] == 8, "all_eight_conditional_cases")
        record["passed"] = True
    except BaseException as error:
        record["first_error"] = dict(type=type(error).__name__, message=str(error)[:1000])
        raise
