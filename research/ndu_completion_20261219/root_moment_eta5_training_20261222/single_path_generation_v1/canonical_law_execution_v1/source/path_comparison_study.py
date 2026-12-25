"""Fixed actual checkpoints and two public contexts; all comparisons are diagnostic and exact."""
import time
import numpy as np
import torch
from model import JointLowCost, BUDGET, FEE
from rescore_arrays import need, decode, data_gate, pin
from capture_internal_law import model_identity
from single_path_support import ORDER, Q32, new_work
from single_path_generate import generate, ROUTE_MAC
from path_comparison_reference import (ROWS, new_book, one_reference, export_words,
    compare_words, soft_product, q52_product)

CONTEXTS = ((0, 1059), (1, 205))
GATE_NAMES = ("structure", "image_words", "actor_features", "node_probability_words",
              "Q52_nodes", "soft_path_mass", "Q52_path_probability")
EXPECTED = dict(groups=6, generate_calls=30, full_calls=6, full_mac=3878592,
    normal_selected_mac=335616, normal_total_mac=4214208, branch_mismatch_total_mac_cap=4313472,
    generated_node_calls=102, generated_node_width=642, generated_float_exports=5826,
    generated_actor_features=54, comparison_exports=222, comparison_values=9696,
    comparison_words=7776, float_path_product_multiplications=72, q52_product_factors=204)


def new_record():
    return dict(schema="hepta.single-path.actual-weight-comparison.v1",
        prepared=False, completed=False, strict_equivalent=False, first_error=None,
        first_mismatch=None, final_errors=[], groups=[], reference=new_book(),
        decode=dict(archives=[], members=0, reserved_bytes=0, returned_bytes=0),
        identity_reserved=0, identity_returned=0, identities={}, public_before=[], public_after=[],
        public_copy_bytes=0, public_hash_bytes=0, actual_path_calls=0,
        selected_mac_reserved=0, selected_mac_returned=0, expected=dict(EXPECTED),
        data_join=None, path_totals=None, training_updates=0, reverse_calls=0,
        random_draws=0, explicit_moment_exp=0, root_log_calls=0,
        physical_budget_pass=None, decoder_equivalence=None, conditional_uniformity=None,
        old_batch64_snapshot_word_equivalence=None,
        scope="Fixed known-training inputs and finite real weights; a word mismatch is not an implementation cause claim.")


def prepare(raw, inputs, record):
    need(type(raw) is dict and set(raw) == set(inputs["weight_inputs"]) and len(raw) == 8
         and tuple(inputs["policies"]) == ORDER and inputs["seed"] == 1103
         and inputs["original_data_gate_common"]["eta"] == 5
         and inputs["original_data_gate_common"]["fee"] == FEE == 5e-6 and BUDGET == 18000,
         "fixed_actual_comparison_inputs")
    decoded = {name: decode(value, name, record["decode"]) for name, value in raw.items()}
    data, cohort = decoded["train"], decoded["cohort"]
    indices = data_gate(data, cohort, {"common": inputs["original_data_gate_common"]})
    need(data["id"].tolist() == inputs["train_ids"]
         and cohort["id"].tolist() == inputs["constraint_ids"], "complete_original_ID_order")
    record["data_join"] = dict(P_ids=pin(data["id"]), C_ids=pin(cohort["id"]),
        C_row_indices=indices.tolist(), known_training_domain=True, independent_holdout=False,
        target_and_label_scope="Only inherited dataset-integrity checks; neither enters reference, path or selection.")
    publics = []
    for index, identity in CONTEXTS:
        need(int(data["id"][index]) == identity, "fixed_first_two_public_IDs")
        need(record["public_copy_bytes"] + 1024 <= 2048, "two_public_F64_copies")
        record["public_copy_bytes"] += 1024
        value = np.array(data["x"][index:index + 1], dtype="<f8", order="C", copy=True)
        need(value.shape == (1, 128) and value.nbytes == 1024, "fixed_public_payload")
        tensor = torch.from_numpy(value)
        publics.append(tensor)
        record["public_hash_bytes"] += 1024
        record["public_before"].append(dict(index=index, identity=identity, pin=pin(value)))
    models, expected = {}, {}
    for column in inputs["expected_columns"]:
        name = column["name"]
        need(name in ORDER and name not in models, "fixed_unique_policy_column")
        model = JointLowCost(decoded[column["generator"]], decoded[column["actor"]])
        model.set_arm("joint")
        models[name], expected[name] = model, column
        record["identities"][name] = dict(parameter_before=None, parameter_after=None,
                                          buffers_before=None, buffers_after=None)
    need(tuple(models) == ORDER, "three_original_policy_order")
    for name in ORDER:
        for index, identity in CONTEXTS:
            record["groups"].append(dict(policy=name, index=index, identity=identity,
                status="not_run", reference=None, paths=[dict(route=r[0], leaf_index=r[3],
                status="not_run", work=None, output=None, comparison=None, error=None) for r in ROWS]))
    record["prepared"] = True
    return models, publics, expected


def identity_pass(prepared, record, which):
    models, _, expected = prepared
    need(which in ("before", "after"), "fixed_identity_pass")
    for name in ORDER:
        parameters, buffers = model_identity(models[name], record)
        row, column = record["identities"][name], expected[name]
        row["parameter_" + which], row["buffers_" + which] = parameters, buffers
        need(parameters == column["parameter_identity"] and buffers == column["buffers"],
             "actual_18_parameters_and_three_buffers:" + name + ":" + which)
        if which == "after":
            need(parameters == row["parameter_before"] and buffers == row["buffers_before"]
                 and all(p.grad is None for p in models[name].parameters()), "actual_model_unchanged_no_reverse")


def compare_path(output, work, reference, book, deadline, label):
    structure = all(output[k] == reference[k] for k in
                    ("route", "initial_token", "refined_token", "leaf_index", "token"))
    image = compare_words(export_words(output["image"], label + "/actual_image", book, deadline),
                          reference["image_hex"], label + "/image", book, deadline)
    actors = []
    actor_equal = len(work["actor_features"]) == len(reference["actor_features"])
    for actual, wanted in zip(work["actor_features"], reference["actor_features"]):
        row = compare_words(actual["feature_hex"], wanted["feature_hex"],
                            label + "/feature/" + wanted["name"], book, deadline)
        row["actual_actor"], row["reference_actor"] = actual["name"], wanted["name"]
        actor_equal = actor_equal and row["equal"] and actual["name"] == wanted["name"]
        actors.append(row)
    nodes, probability_equal = [], len(work["nodes"]) == len(reference["nodes"])
    count_equal = probability_equal
    for actual, wanted in zip(work["nodes"], reference["nodes"]):
        row = compare_words(actual["probability_hex"], wanted["probability_hex"],
                            label + "/probability/" + wanted["name"], book, deadline)
        same_name = actual["name"] == wanted["name"]
        same_counts = tuple(actual["counts"]) == tuple(wanted["counts"])
        same_cell = actual["selected"] == wanted["selected"] and actual["ticket"] == wanted["ticket"]
        row.update(actual_node=actual["name"], reference_node=wanted["name"],
                   counts_equal=same_counts, cell_equal=same_cell)
        probability_equal = probability_equal and row["equal"] and same_name
        count_equal = count_equal and same_counts and same_cell and same_name
        nodes.append(row)
    soft = compare_words([soft_product(work["nodes"], book, deadline)], [reference["soft_mass_hex"]],
                         label + "/soft_mass", book, deadline)
    actual_q52 = q52_product(work["nodes"], book, deadline)
    gates = dict(structure=structure, image_words=image["equal"], actor_features=actor_equal,
        node_probability_words=probability_equal, Q52_nodes=count_equal, soft_path_mass=soft["equal"],
        Q52_path_probability=actual_q52 == reference["q52_probability"])
    need(tuple(gates) == GATE_NAMES, "fixed_seven_comparison_gates")
    return dict(gates=gates, all_equal=all(gates.values()), image=image, actor_features=actors,
                nodes=nodes, soft_mass=soft, actual_Q52_probability=actual_q52,
                reference_Q52_probability=reference["q52_probability"])


@torch.no_grad()
def run(prepared, deadline, record):
    models, publics, _ = prepared
    try:
        identity_pass(prepared, record, "before")
        for position, group in enumerate(record["groups"]):
            need(time.monotonic() < deadline, "actual_comparison_work_deadline")
            name, context = group["policy"], position % 2
            label = name + "/P" + str(group["index"])
            group["status"] = "reference_started"
            references = one_reference(models[name], publics[context], label, record["reference"], deadline)
            group["reference"] = references
            root_counts = tuple(Q32 if n == name else 0 for n in ORDER)
            for path, reference in zip(group["paths"], references):
                if reference["unreachable"]:
                    path["status"] = "unreachable_reference_cell"
                    if record["first_mismatch"] is None:
                        record["first_mismatch"] = dict(group=label, route=reference["route"],
                                                       reason="predeclared_zero_Q52_cell")
                    continue
                need(record["actual_path_calls"] < 30
                     and record["selected_mac_reserved"] + 14496 <= 434880,
                     "thirty_path_calls_before_work")
                record["actual_path_calls"] += 1; record["selected_mac_reserved"] += 14496
                path["work"] = work = new_work()
                path["status"] = "started"
                try:
                    output = generate(models, publics[context], root_counts, 0, tuple(reference["tickets"]),
                                      work=work, deadline=deadline, forward_mac_limit=14496)
                    path["output"] = {k: v for k, v in output.items() if k != "image"}
                    need(output["policy"] == name and work["completed"] is True
                         and work["first_error"] is None and work["attempted"] == work["returned"]
                         and work["returned"]["linear_mac"] == ROUTE_MAC[output["route"]],
                         "completed_selected_path_work")
                    compared = compare_path(output, work, reference, record["reference"], deadline,
                                            label + "/" + reference["route"])
                    path["comparison"] = compared
                    path["status"] = "strict_equal" if compared["all_equal"] else "word_or_structure_mismatch"
                    if not compared["all_equal"] and record["first_mismatch"] is None:
                        record["first_mismatch"] = dict(group=label, route=reference["route"],
                                                       gates=compared["gates"])
                except BaseException as error:
                    path["error"] = dict(type=type(error).__name__, message=str(error)[:2000])
                    path["status"] = "failed"; raise
                finally:
                    record["selected_mac_returned"] += work["returned"]["linear_mac"]
            group["status"] = "comparison_complete"
        record["completed"] = True
    except BaseException as error:
        record["first_error"] = dict(type=type(error).__name__, message=str(error)[:2000])
    finally:
        try: identity_pass(prepared, record, "after")
        except BaseException as error:
            record["final_errors"].append(dict(type=type(error).__name__, message=str(error)[:2000]))
        for position, public in enumerate(publics):
            try:
                need(record["public_hash_bytes"] + 1024 <= 4096, "two_public_hash_passes")
                record["public_hash_bytes"] += 1024
                row = dict(index=CONTEXTS[position][0], identity=CONTEXTS[position][1],
                           pin=pin(public.detach().numpy()))
                record["public_after"].append(row)
                need(row == record["public_before"][position], "public_tensor_unchanged")
            except BaseException as error:
                record["final_errors"].append(dict(type=type(error).__name__, message=str(error)[:2000]))
    calls = [p for g in record["groups"] for p in g["paths"] if p["work"] is not None]
    totals = {key: sum(p["work"]["returned"][key] for p in calls)
              for key in ("linear_mac", "q52_calls", "q52_ratio_reserved", "float_export")}
    record["path_totals"] = totals
    reference = record["reference"]
    normal_cost = (totals == dict(linear_mac=335616, q52_calls=102, q52_ratio_reserved=642, float_export=5826)
        and sum(len(p["work"]["actor_features"]) for p in calls) == 54
        and len(reference["full_calls"]) == 6 and all(r["completed"] for r in reference["full_calls"])
        and reference["full_attempted_mac"] == reference["full_returned_mac"] == 3878592
        and reference["mass_multiply_attempted"] == reference["mass_multiply_returned"] == 3300
        and reference["mass_concat_attempted"] == reference["mass_concat_returned"] == 1920
        and reference["mass_index_copy"] == reference["mass_gather"] == 30
        and reference["exports_attempted"] == reference["exports_returned"] == 222
        and reference["values_attempted"] == reference["values_returned"] == 9696
        and len(reference["reference_nodes"]) == 102
        and reference["reference_width_attempted"] == reference["reference_width_returned"] == 642
        and reference["comparison_reserved_words"] == reference["comparison_returned_words"] == 7776
        and reference["soft_product_multiplications"] == 72 and reference["q52_product_factors"] == 204
        and record["identity_reserved"] == record["identity_returned"] == 719184
        and record["public_copy_bytes"] == 2048 and record["public_hash_bytes"] == 4096)
    record["normal_exact_cost"] = normal_cost
    record["strict_equivalent"] = (record["completed"] and record["first_error"] is None
        and not record["final_errors"] and record["actual_path_calls"] == 30 and len(calls) == 30
        and all(p["status"] == "strict_equal" for g in record["groups"] for p in g["paths"])
        and normal_cost and record["public_before"] == record["public_after"])
    record["total_forward_mac_reserved"] = reference["full_attempted_mac"] + record["selected_mac_reserved"]
    record["total_forward_mac_returned"] = reference["full_returned_mac"] + record["selected_mac_returned"]
    need(record["total_forward_mac_reserved"] <= 4313472, "whole_actual_comparison_MAC_cap")
    return record
