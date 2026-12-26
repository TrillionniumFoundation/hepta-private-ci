"""Fixed second USPS block; no model, randomness, row replacement or history certification.

The existing cohort owner must authenticate the original raw/index/cohort/receipt
bytes before calling this function after the unchanged load_train_inputs.
"""
import hashlib
import numpy as np
from usps_train_inputs import need

ROWS, FIRST, STOP, COUNT = 7291, 512, 1024, 512
ID_BASE = 4000000
FIELDS = ("raw_usps16_rational_sha256", "target_f64le_sha256", "public_f64le_sha256")
ARRAYS = {"x": ("<f8", (ROWS, 128)), "target": ("<f8", (ROWS, 64)),
          "labels": ("<i8", (ROWS,)), "ids": ("<i8", (ROWS,))}
DOMAINS = ("digits_all_1797", "external_optdigits_3823",
           "usps_test_2007", "current_training_512")
DOMAIN_ROWS = (1797, 3823, 2007, 512)


def new_work():
    return dict(schema="hepta.usps-next512.selection-work.v1", started=False,
        complete=False, first_error=None, prefix_arrays_verified=0,
        prefix_rows_registered=0, selected_rows_checked=0, membership_checks=0,
        hash_calls=0, hash_bytes=0, copied_bytes=0, conflicts=[], active_row=None,
        model_calls=0, training_updates=0, reverse_calls=0, random_draws=0,
        replacement_rows=0, private_history_complete=False,
        semantic_independence_certified=False, writer_disjointness_certified=False)


def fixed_next_512(data, deny, old_cohort, old_receipt, *, work, checkpoint):
    """Pure selection from the fixed full conversion; conflicts reject the whole block."""
    try:
        need(type(work) is dict and work == new_work() and callable(checkpoint),
             "fresh_next512_work")
        work["started"] = True
        checkpoint()
        need(type(data) is dict and set(data) == set(ARRAYS) | {"raw_pixel_sha256"}
             and type(old_cohort) is dict and set(old_cohort) == set(ARRAYS),
             "whole_fixed_converted_and_prior_arrays")
        for name, (dtype, shape) in ARRAYS.items():
            value, previous = data[name], old_cohort[name]
            need(type(value) is np.ndarray and value.dtype.str == dtype
                 and value.shape == shape and value.flags.c_contiguous
                 and type(previous) is np.ndarray and previous.dtype.str == dtype
                 and previous.shape == (COUNT, *shape[1:]) and previous.flags.c_contiguous,
                 "exact_next512_array_layout:" + name)
        need(data["ids"].tolist() == list(range(ID_BASE, ID_BASE + ROWS))
             and type(data["raw_pixel_sha256"]) is list
             and len(data["raw_pixel_sha256"]) == ROWS, "fixed_original_raw_row_order")
        need(old_receipt["schema"] == "ndu.usps-train.first512-cohort.v1"
             and old_receipt["source_rows"] == ROWS
             and old_receipt["selected_raw_rows"] == [0, FIRST]
             and old_receipt["selected_count"] == COUNT
             and old_receipt["replacement_rows"] == 0
             and old_receipt["score_based_selection"] is False
             and old_receipt["real_holdout_qualified"] is False,
             "original_first512_receipt")
        def hashed(raw):
            need(type(raw) is bytes and work["hash_calls"] < 2056
                 and work["hash_bytes"] + len(raw) <= 3162112, "next512_hash_budget")
            work["hash_calls"] += 1
            work["hash_bytes"] += len(raw)
            return hashlib.sha256(raw).hexdigest()
        receipt_keys = {"x": "x_sha256", "target": "target_sha256",
                        "labels": "label_sha256", "ids": "input_order_sha256"}
        for name in ARRAYS:
            checkpoint()
            prior = old_cohort[name].tobytes(order="C")
            need(prior == data[name][:FIRST].tobytes(order="C")
                 and hashed(prior) == old_receipt[receipt_keys[name]],
                 "old_first512_complete_payload_match:" + name)
            work["prefix_arrays_verified"] += 1
        need(deny["schema"] == "ndu.known-exposure-payload-index.v1"
             and tuple(deny["domains"]) == DOMAINS
             and tuple(deny["rows_by_domain"][name] for name in DOMAINS) == DOMAIN_ROWS
             and deny["all_declared_sources_complete"] is True
             and deny["source_before_and_after_equal"] is True,
             "pinned_complete_known_exposure_index_required")
        known = {}
        def digest(value):
            need(type(value) is str and len(value) == 64
                 and all(c in "0123456789abcdef" for c in value), "canonical_sample_digest")
            return value
        for name in FIELDS:
            values = deny[name]
            need(type(values) is list and len(values) <= 8139
                 and len(values) == len(set(values)), "bounded_unique_exposure_set")
            known[name] = {digest(value) for value in values}
        seen = {name: set() for name in FIELDS}
        for row in range(STOP):
            checkpoint()
            work["active_row"] = row
            values = (digest(data["raw_pixel_sha256"][row]),
                      hashed(data["target"][row].tobytes(order="C")),
                      hashed(data["x"][row].tobytes(order="C")))
            if row < FIRST:
                for name, value in zip(FIELDS, values):
                    known[name].add(value)
                work["prefix_rows_registered"] += 1
                continue
            need(0 <= int(data["labels"][row]) < 10, "next512_label_domain")
            for name, value in zip(FIELDS, values):
                need(work["membership_checks"] + 2 <= 3072, "next512_membership_budget")
                work["membership_checks"] += 2
                external, internal = value in known[name], value in seen[name]
                if external or internal:
                    need(len(work["conflicts"]) < 1536, "next512_conflict_cap")
                    work["conflicts"].append(dict(raw_row=row, identity=ID_BASE + row,
                        field=name, sha256=value, known_or_old_prefix=external,
                        within_selected_block=internal))
                seen[name].add(value)
            work["selected_rows_checked"] += 1
        need(not work["conflicts"], "next512_known_prefix_or_internal_duplicate")
        cohort = {}
        for name in ARRAYS:
            checkpoint()
            cohort[name] = data[name][FIRST:STOP].copy(order="C")
            work["copied_bytes"] += cohort[name].nbytes
        receipt = dict(schema="hepta.usps-train.next512-cohort.v1",
            source_rows=ROWS, selected_raw_rows=[FIRST, STOP], selected_count=COUNT,
            identity_first=ID_BASE + FIRST, identity_last=ID_BASE + STOP - 1,
            row_selection="fixed consecutive source rows; no score, label or replacement selection",
            replacement_rows=0, score_based_selection=False, known_exact_duplicates=0,
            excluded_original_index_rows=8139, excluded_prior_model_rows=512,
            full_raw_previously_decoded=True, full_private_history_certified=False,
            observed_model_usage_scope="only the frozen first512 producer and reviewed exposure records",
            real_holdout_qualified=False, writer_disjointness_certified=False,
            semantic_independence_certified=False, model_calls=0)
        for name in ARRAYS:
            receipt[receipt_keys[name]] = hashed(cohort[name].tobytes(order="C"))
        need((work["prefix_arrays_verified"], work["prefix_rows_registered"],
              work["selected_rows_checked"], work["membership_checks"],
              work["hash_calls"], work["hash_bytes"], work["copied_bytes"])
             == (4, 512, 512, 3072, 2056, 3162112, 794624),
             "complete_next512_selection_account")
        checkpoint()
        work["active_row"], work["complete"] = None, True
        return cohort, receipt
    except BaseException as error:
        if type(work) is dict and work.get("schema") == "hepta.usps-next512.selection-work.v1":
            if work.get("first_error") is None:
                work["first_error"] = dict(type=type(error).__name__, message=str(error)[:1000])
        raise
