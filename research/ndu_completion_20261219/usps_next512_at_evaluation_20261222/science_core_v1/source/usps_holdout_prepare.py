"""Thin new-row adapter around the original three-policy preparation and identity passes.

It does not run a model. Original training P/C authenticate ancestry; they are
not relabelled as the prospective cohort. Only public tensors enter generate.
"""
import numpy as np
import torch
import path_comparison_study as parent
from rescore_arrays import decode, need, pin

COUNT, FIRST_ID = 512, 4000512
FIELDS = ("x", "target", "labels", "ids")


def new_work():
    return dict(schema="hepta.usps-next512.model-preparation.v1", complete=False,
        first_error=None, original=parent.new_record(),
        decode=dict(archives=[], members=0, reserved_bytes=0, returned_bytes=0),
        public_copy_bytes=0, public_hash_bytes=0, public_before=[], public_after=[],
        cohort_before={}, cohort_after={}, cohort_hash_bytes=0,
        model_forwards=0, training_updates=0, reverse_calls=0,
        target_blinding_scope="generate API receives only public tensor; not OS-level access separation")


def prepare(original_raw, original_plan, cohort_raw, receipt, *, work):
    try:
        need(type(work) is dict and work == new_work(), "fresh_holdout_preparation")
        original = parent.prepare(original_raw, original_plan, work["original"])
        models, _, expected = original
        data = decode(cohort_raw, "prospective_COHORT.npz", work["decode"])
        need(set(data) == set(FIELDS) and receipt["schema"] == "hepta.usps-train.next512-cohort.v1"
             and receipt["selected_raw_rows"] == [512, 1024] and receipt["selected_count"] == COUNT
             and receipt["replacement_rows"] == 0 and receipt["score_based_selection"] is False
             and receipt["real_holdout_qualified"] is False, "fixed_next512_cohort_receipt")
        for name, shape, dtype in (("x", (COUNT, 128), "<f8"), ("target", (COUNT, 64), "<f8"),
                                    ("labels", (COUNT,), "<i8"), ("ids", (COUNT,), "<i8")):
            need(data[name].shape == shape and data[name].dtype.str == dtype
                 and data[name].flags.c_contiguous, "fixed_holdout_field:" + name)
        need(data["ids"].tolist() == list(range(FIRST_ID, FIRST_ID + COUNT))
             and np.isin(data["labels"], np.arange(10)).all()
             and ((data["x"] >= 0) & (data["x"] <= 1)).all()
             and ((data["target"] >= 0) & (data["target"] <= 1)).all(), "fixed_holdout_domains")
        mask = np.asarray([(r + c) % 2 == 0 for r in range(8) for c in range(8)], dtype="<f8")
        need(np.array_equal(data["x"][:, 64:], np.broadcast_to(mask, (COUNT, 64)))
             and (data["target"] * mask).tobytes() == data["x"][:, :64].tobytes(),
             "unchanged_deterministic_USPS_public_conversion")
        keys = {"x": "x_sha256", "target": "target_sha256",
                "labels": "label_sha256", "ids": "input_order_sha256"}
        for name in FIELDS:
            observed = pin(data[name])
            work["cohort_hash_bytes"] += observed["bytes"]
            need(observed["sha256"] == receipt[keys[name]], "prepared_cohort_payload:" + name)
            work["cohort_before"][name] = observed
        publics = []
        for index in range(COUNT):
            value = data["x"][index:index + 1].copy(order="C")
            work["public_copy_bytes"] += value.nbytes
            observed = pin(value)
            work["public_hash_bytes"] += observed["bytes"]
            work["public_before"].append(dict(index=index, identity=FIRST_ID + index, pin=observed))
            publics.append(torch.from_numpy(value))
        need(work["public_copy_bytes"] == work["public_hash_bytes"] == 524288
             and work["cohort_hash_bytes"] == 794624, "fixed_holdout_preparation_bytes")
        work["complete"] = True
        return (models, tuple(publics), expected), data
    except BaseException as error:
        if type(work) is dict and work.get("first_error") is None:
            work["first_error"] = dict(type=type(error).__name__, message=str(error)[:1000])
        raise


def identity_pass(prepared, data, work, which):
    parent.identity_pass(prepared, work["original"], which)
    if which == "after":
        need(work["complete"] is True and not work["public_after"]
             and not work["cohort_after"], "one_holdout_final_identity_pass")
        for index, value in enumerate(prepared[1]):
            observed = pin(value.detach().numpy())
            work["public_hash_bytes"] += observed["bytes"]
            row = dict(index=index, identity=FIRST_ID + index, pin=observed)
            work["public_after"].append(row)
            need(row == work["public_before"][index], "holdout_public_tensor_unchanged")
        for name in FIELDS:
            observed = pin(data[name])
            work["cohort_hash_bytes"] += observed["bytes"]
            work["cohort_after"][name] = observed
            need(observed == work["cohort_before"][name], "holdout_cohort_arrays_unchanged")
        need(work["public_hash_bytes"] == 1048576 and work["cohort_hash_bytes"] == 1589248,
             "holdout_final_identity_bytes")
