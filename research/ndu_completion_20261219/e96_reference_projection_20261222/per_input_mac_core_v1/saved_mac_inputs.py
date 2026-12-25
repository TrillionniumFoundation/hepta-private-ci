"""Pinned saved E96 arrays and original admissions; no Torch or model imports."""
import hashlib
import math
import numpy as np
from e96_arithmetic import need
from e96_arrays import LEAVES, Replay, identical, raw
from e96_input_io import strict_json

ORDER = ["theta.image_refiner__2__bias[64]", "theta.image_refiner__0__bias[32]"]


def json_input(reader, role):
    return strict_json(reader.read(role))


def admit_origin(reader, plan):
    need(plan["schema"] == "hepta.e96.saved-MAC-vertices.inputs.v1"
         and plan["seeds"] == [7103,8207,9301] and plan["epsilon"] == [1,512]
         and plan["eta"] == 5 and plan["coordinate_order"] == ORDER, "fixed_saved_vertex_contract")
    manifest = json_input(reader, "actual_manifest")
    owner = json_input(reader, "actual_owner")
    actual = json_input(reader, "actual_result")
    order = json_input(reader, "actual_order")
    for role in ("old_cost_manifest", "old_reference_manifest"):
        json_input(reader, role)
    need(manifest["schema"] == "hepta.e96.science-output-manifest.v1"
         and manifest["owner_passed_before_final_scan"] is True, "same_actual_E96_manifest")
    for role, relative in plan["actual_member_map"].items():
        need(manifest["files"][relative] == {k:plan["pins"][role][k] for k in ("bytes","sha256")},
             "complete_actual_E96_member_pin")
    need(owner["passed"] is True and owner["failure"] is None and owner["cleanup_failures"] == []
         and owner["child_process"]["exit_code"] == 0 and type(owner["child_process"]["exit_code"]) is int
         and owner["child_process"]["passed"] is True and owner["child_terminal"]["passed"] is True
         and owner["child_process"]["terminal_and_EOF_before_deadline"] is True
         and all(owner["child_process"]["streams"][r]["eof"] is True for r in ("stdout","stderr"))
         and identical(owner["source_before"], owner["source_after"])
         and identical(owner["runtime_before"], owner["runtime_after"])
         and owner["scientific_result_identity"] ==
             {k:plan["pins"]["actual_result"][k] for k in ("bytes","sha256")},
         "saved_actual_E96_owner_and_result_identity")
    need(actual["passed"] is True and actual["failure"] is actual["finalization_failure"] is None
         and identical(actual["inputs"]["before"], actual["inputs"]["after"])
         and identical(actual["arrays_before"], actual["arrays_after"]), "complete_saved_E96_producer")
    for role, old_role in plan["old_role_map"].items():
        need(actual["inputs"]["before"][old_role] ==
             {k:plan["pins"][role][k] for k in ("bytes","sha256")}, "same_original_inputs")
    ids = order["ids"]
    need(type(ids) is list and len(ids) == len(set(ids)) == 512
         and all(type(v) is int for v in ids) and order["indices"] == list(range(512))
         and order["unexposed_holdout"] is False
         and hashlib.sha256(raw(np.asarray(ids, dtype="<i8"))).hexdigest()
             == actual["arrays_before"]["ids"]["sha256"], "same_original_512_training_IDs")
    for seed in plan["seeds"]:
        item = actual["reference_summaries"][str(seed)]
        need(item["complete"] is item["computations_complete"] is item["flag_restoration"]
             is item["model_restoration"] is item["observer_restored"] is True
             and item["completed_rows"] == item["returned_rows"] == item["old_64_replayed_rows"] == 512
             and item["cleanup_failures"] == []
             and identical(item["final_model_identity"], item["fixed_weight_binding"]["full_model_identity"]),
             "complete_prior_saved_reference_replay")
    return ids, actual


def admit_arrays(seed, newer, older, ids):
    Replay(seed, older, np.asarray(ids, dtype="<i8"))
    layout = dict(ids=(512,), moments=(512,3), gradients=(512,3,96),
                  hidden=(512,10,32), returned=(512,), qualified=(512,))
    layout.update({name:(512,320) for name in LEAVES})
    need(set(newer) == set(layout), "all_ten_saved_E96_arrays")
    for name, shape in layout.items():
        dtype = np.int64 if name == "ids" else np.bool_ if name in ("returned","qualified") else np.float64
        value = newer[name]
        need(value.shape == shape and value.dtype == dtype and np.isfinite(value).all(),
             "saved_E96_array_layout:" + name)
    need(raw(newer["ids"]) == raw(older["ids"]) and newer["returned"].all() and newer["qualified"].all()
         and raw(newer["moments"]) == raw(older["moments"])
         and raw(newer["gradients"][:,:,:64]) == raw(older["gradients"])
         and all(raw(newer[name]) == raw(older[name]) for name in LEAVES),
         "all_original_64_gradient_moment_and_leaf_words")
    need((newer["hidden"] >= -1).all() and (newer["hidden"] <= 1).all(), "saved_hidden_tanh_domain")
    return dict(old_64_gradient_words=512*3*64, old_moment_words=512*3,
                old_leaf_words=512*320*4, hidden_words=512*10*32, exact=True,
                prior_forward_hidden_binding_inherited=True, forward_calls_repeated=0)


def recover_weight(seed, proof, actual, plan, arithmetic, state):
    binding = proof["actual_fixed_weight_binding"]
    wanted = actual["reference_summaries"][str(seed)]["fixed_weight_binding"]
    need(identical(binding, wanted) and binding["STEP600"] == plan["STEP600_pins"][str(seed)]
         and binding["parameter"] == "theta.image_refiner__2__weight"
         and binding["identity"]["shape"] == [64,32] and binding["identity"]["dtype"] == "<f8",
         "same_actual_STEP600_weight_binding")
    values = proof["output_weight"]
    need(type(values) is list and len(values) == 64
         and all(type(row) is list and len(row) == 32 for row in values), "complete_saved_output_weight")
    weight = []
    for row in values:
        out = []
        for item in row:
            exact = arithmetic.parse(item)
            state["weight_word_roundings_attempted"] += 1
            value = float(exact)
            state["weight_word_roundings_returned"] += 1
            need(math.isfinite(value) and arithmetic.floating(value) == exact,
                 "saved_weight_exactly_representable_F64")
            out.append(value)
        weight.append(out)
    need(hashlib.sha256(raw(np.asarray(weight, dtype="<f8"))).hexdigest()
         == binding["identity"]["sha256"]
         == binding["full_model_identity"]["parameter::theta.image_refiner__2__weight"]["sha256"],
         "same_complete_16384_weight_bytes_not_inferred_from_old_cost")
    return weight, binding
