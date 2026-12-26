"""Fixed two-context, complete positive-support keep/omit comparison.

The existing outer authenticates model/data/law/score bytes and numerical Epoch.
All tickets here are deterministic coverage inputs, not claims of random draws.
"""
import hashlib
import struct
import time
import torch
from single_path_support import CAPS, ORDER, Q32, Q52, need, new_work
from single_path_generate import generate, ROUTE_MAC, ROUTE_TICKETS
from single_law_graph import leaf_specs, forced_tickets, mass_for, MASS_DENOMINATOR
from shared_ti_catalog import original_mean
from shared_ti_score import source_scores
from at_q52_control import counts_for_refined_token
from at_profile_control import MODES, PROFILES, REMOVED, ADMISSION_SLOTS, DECISION_SLOTS

CONTEXTS = ((0, 1059), (1, 205))
MAX_CALLS = 1107
EXPECTED_RETURNED = 1102
EXPECTED_MAC = 13392288
EXPORT_CAP = 130000
CHECK_CAP = 1000000
ROOT_COUNTS = (0, Q32, 0)


def new_record():
    return dict(schema="hepta.fixed-at-profile.study.v1", started=False, completed=False,
        passed=False, first_error=None, mismatch_count=0, mismatch_prefix=[],
        calls_started=0, calls_returned=0, expected_rejections=0, calls=[], active_call=None,
        network_reserved={k: 0 for k in CAPS}, network_attempted={k: 0 for k in CAPS},
        network_returned={k: 0 for k in CAPS}, qualification=None, groups=[], boundaries=[], defaults=[],
        negative_cases=[], exports_reserved=0, exports_returned=0,
        checks_reserved=0, hash_bytes=0, initial_input_pins=[], final_input_pins=[],
        mass_rows_reserved=0, mass_factors_reserved=0, ticket_rows_reserved=0,
        ticket_prefix_steps_reserved=0, original_admission_blocks_reserved=0,
        original_admission_record_units_reserved=0,
        full_tree_calls=0, training_updates=0, reverse_calls=0, random_draws=0,
        new_exp_calls=0, conditional_ticket_uniformity=None, physical_cost=None,
        loading_and_residency_cost=None, decoder_cost=None,
        expected=dict(calls=MAX_CALLS, returned=EXPECTED_RETURNED, rejected=5,
                      linear_mac=EXPECTED_MAC, positive_leaves_per_profile_context=270))


def summary(work):
    return dict(attempted=dict(work["attempted"]), returned=dict(work["returned"]),
        completed=work["completed"], events=len(work["events"]), route=work["route"],
        leaf_index=work["leaf_index"], internal_tickets_consumed=work["internal_tickets_consumed"],
        first_error=work["first_error"], rejected_operation=work["rejected_operation"],
        at_control=work.get("at_control"))


@torch.no_grad()
def run(policies, publics, old_groups, old_scores, *, record, deadline):
    need(type(record) is dict and record == new_record(), "fresh_fixed_at_study")
    record["started"] = True
    try:
        need(type(policies) is dict and tuple(policies) == ORDER
             and type(publics) in (tuple, list) and len(publics) == 2
             and type(old_groups) in (tuple, list) and len(old_groups) == 2
             and type(old_scores) in (tuple, list) and len(old_scores) == 2,
             "fixed_at_two_context_registry")
        def check(ok, label, slots=1):
            need(type(slots) is int and slots >= 0
                 and record["checks_reserved"] + slots <= CHECK_CAP, "fixed_at_check_cap")
            record["checks_reserved"] += slots
            if not ok:
                record["mismatch_count"] += 1
                if len(record["mismatch_prefix"]) < 64:
                    record["mismatch_prefix"].append(label)
                if record["first_error"] is None:
                    record["first_error"] = dict(type="ExactComparisonMismatch", message=label)
        def words(tensor, width):
            need(type(tensor) is torch.Tensor and tensor.device.type == "cpu"
                 and tensor.dtype == torch.float64 and not tensor.requires_grad
                 and tensor.numel() == width, "fixed_at_export_shape")
            need(record["exports_reserved"] + width <= EXPORT_CAP, "fixed_at_export_cap")
            record["exports_reserved"] += width
            value = tuple(float(v).hex() for v in tensor.reshape(-1).tolist())
            record["exports_returned"] += width
            return value
        def call(index, mode, tape, label, *, cap=14496, counts=ROOT_COUNTS,
                 extension=None, expected_error=None):
            need(time.monotonic() < deadline and record["calls_started"] < MAX_CALLS,
                 "fixed_at_call_cap_or_deadline")
            child = new_work()
            row = dict(index=record["calls_started"], context=index, mode=mode,
                label=label, tickets=tape, returned=False, output=None, work=None,
                expected_error=expected_error, error=None, failed_work=None)
            record["calls"].append(row)
            record["calls_started"] += 1
            for metric in CAPS:
                record["network_reserved"][metric] += CAPS[metric]
                need(record["network_reserved"][metric] <= MAX_CALLS * CAPS[metric],
                     "fixed_at_network_reservation")
            record["active_call"] = row["index"]
            try:
                out = generate(policies, publics[index], counts, 0, tape, work=child,
                    deadline=deadline, forward_mac_limit=cap,
                    ti_continuation=extension, at_control=mode)
                row["returned"] = True
                record["calls_returned"] += 1
                need(expected_error is None, "fixed_at_expected_rejection_missing")
                image = words(out["image"], 64)
                context = None if out.get("at_prefix_context") is None else words(
                    out["at_prefix_context"], 90)
                row["output"] = {k: v for k, v in out.items()
                                 if k not in ("image", "at_prefix_context")}
                return out, child, image, context, row["index"]
            except BaseException as error:
                row["error"] = dict(type=type(error).__name__, message=str(error)[:1000])
                row["failed_work"] = child
                if expected_error is not None and type(error) is ValueError and str(error) == expected_error:
                    record["expected_rejections"] += 1
                    return None, child, None, None, row["index"]
                raise
            finally:
                row["work"] = summary(child)
                for phase in ("attempted", "returned"):
                    for metric in CAPS:
                        record["network_" + phase][metric] += child[phase][metric]
                        need(record["network_" + phase][metric] <= record["network_reserved"][metric],
                             "fixed_at_network_accounting")
                record["active_call"] = None

        def measured_mass(spec, nodes):
            need(record["mass_rows_reserved"] < 2560
                 and record["mass_factors_reserved"] + len(spec["choices"]) <= 10240,
                 "fixed_at_mass_work_cap")
            record["mass_rows_reserved"] += 1
            record["mass_factors_reserved"] += len(spec["choices"])
            return mass_for(spec, nodes)
        def measured_tickets(choices, nodes):
            need(record["ticket_rows_reserved"] < 1100
                 and record["ticket_prefix_steps_reserved"] + len(choices) <= 4400,
                 "fixed_at_ticket_work_cap")
            record["ticket_rows_reserved"] += 1
            record["ticket_prefix_steps_reserved"] += len(choices)
            return forced_tickets(choices, nodes)

        originals, expected_nodes = [], []
        for position, (index, identity) in enumerate(CONTEXTS):
            group, score = old_groups[position], old_scores[position]
            need(group["index"] == score["index"] == index
                 and group["identity"] == score["identity"] == identity,
                 "fixed_at_actual_context_identity")
            record["original_admission_blocks_reserved"] += 1
            record["original_admission_record_units_reserved"] += 20000
            need(record["original_admission_blocks_reserved"] <= 2,
                 "fixed_at_original_admission_cap")
            law, nodes = original_mean(group)
            source_scores(group, score)
            public_words = words(publics[position], 128)
            raw = struct.pack("<128d", *(float.fromhex(v) for v in public_words))
            record["hash_bytes"] += len(raw)
            digest = hashlib.sha256(raw).hexdigest()
            need(digest == score["binding"]["public_sha256"], "fixed_at_exact_public_input")
            record["initial_input_pins"].append(dict(index=index, identity=identity, sha256=digest))
            changed = {prefix: dict(row) for prefix, row in nodes.items()}
            for prefix, row in changed.items():
                if len(prefix) == 3 and prefix[1] == 1:
                    row["counts"] = counts_for_refined_token(prefix[2])
            originals.append((law, nodes))
            expected_nodes.append(changed)

        def inspect(position, mode, out, work, image, context, spec, observed):
            old_law, old_nodes = originals[position]
            check(all(out[k] == spec[k] for k in
                ("route", "leaf_index", "token", "initial_token", "refined_token")),
                "terminal_structure", 5)
            old_leaf = old_law["leaves"][spec["leaf_index"]]
            check(image == tuple(old_leaf["image_hex"]), "original_image_words", 64)
            prefix = ()
            feature = {row["name"]: tuple(row["feature_hex"]) for row in work["actor_features"]}
            expected_actors = {"a0"}
            if spec["route"] in ("I", "IT"):
                expected_actors.add("ai")
            if spec["route"] in ("T", "TI") and mode != "omit_at":
                expected_actors.add("at")
            check(set(feature) == expected_actors and len(feature) == len(work["actor_features"]),
                  "exact_actor_feature_inventory", 4)
            for row in work["nodes"]:
                old = old_nodes.get(prefix)
                check(old is not None, "observed_prefix_exists")
                if old is None:
                    break
                at = len(prefix) == 3 and prefix[1] == 1 and mode is not None
                wanted_counts = counts_for_refined_token(prefix[2]) if at else tuple(old["counts"])
                check(row["name"] == old["name"] and tuple(row["counts"]) == tuple(wanted_counts),
                      "node_name_and_counts", len(wanted_counts) + 1)
                if at:
                    check(row["provenance"] == PROFILES[mode] and row["probability_hex"] is None
                          and row["compiler_work"] is None, "fixed_not_forged_compiler", 3)
                    diagnostic = row["network_observation"]
                    if mode == "keep_at":
                        check(diagnostic is not None
                              and tuple(diagnostic["probability_hex"]) == tuple(old["probability_hex"])
                              and tuple(diagnostic["counts"]) == tuple(old["counts"])
                              and diagnostic["compiler_work"] == old["compiler_work_first"],
                              "paid_original_at_diagnostic", 9)
                    else:
                        check(diagnostic is None, "omitted_at_no_diagnostic")
                    check(context == tuple(old["actor_feature_hex"][:90]), "original_ctx_t_words", 90)
                else:
                    check(tuple(row["probability_hex"]) == tuple(old["probability_hex"])
                          and row["compiler_work"] == old["compiler_work_first"],
                          "original_prefix_probability_and_compiler", old["width"] + 5)
                if old["actor"] is not None and not (at and mode == "omit_at"):
                    check(feature.get(old["actor"]) == tuple(old["actor_feature_hex"]),
                          "original_actor_feature_words", 96)
