"""Fixed512 scientific reservations; no scheduler, process owner or file I/O."""
import hashlib
import json
import math
import time
from single_path_support import CAPS as PATH_CAPS, need
from single_law_graph import AUX_CAPS
from canonical_reward_math import CAPS as REWARD_CAPS
from holdout_at_reward import ARMS

COUNT, GROUP_SIZE, GROUPS, FIRST_ID = 512, 8, 64, 4000512
REWARD_ENVELOPE = dict(blocks=1928, record_units=104992,
    integer_expression_units_reserved=6918144, word_decodes=20544, pixel_terms=20480,
    reward_moment_exp_reserved=320, input_hash_bytes=520)
PER_CONTEXT_MAC = 10596480
PER_CONTEXT_CALLS = 860
CONTEXT_OUTPUT_BYTES = (8 << 20) + 32768 + 16384 + 65536
CONTEXT_SERIAL_BYTES = CONTEXT_OUTPUT_BYTES + 3 * (4 << 20)
OUTPUT_NAMESPACE = "ndu-usps-next512-at-evaluation-282018167c22-v1/context_records_v1"
BINDING_KEYS = ("source_freeze_sha256", "cohort_sha256", "cohort_receipt_sha256",
                "input_plan_sha256", "numerical_epoch_sha256")


def sha(value):
    need(type(value) is str and len(value) == 64
         and all(c in "0123456789abcdef" for c in value), "fixed_holdout_sha256")
    return value


def validate_binding(binding):
    need(type(binding) is dict and set(binding) == set(BINDING_KEYS) | {"mean_parameters", "mean_buffers", "output_namespace"},
         "complete_holdout_run_binding")
    need(binding["output_namespace"] == OUTPUT_NAMESPACE, "one_create_only_context_namespace")
    for key in BINDING_KEYS:
        sha(binding[key])
    need(type(binding["mean_parameters"]) is dict and len(binding["mean_parameters"]) == 18
         and type(binding["mean_buffers"]) is dict and set(binding["mean_buffers"]) == {"costs", "mean", "scale"},
         "same_original_18_parameters_3_buffers")
    for value in binding["mean_parameters"].values():
        sha(value)
    for name, size in (("costs", 2560), ("mean", 768), ("scale", 768)):
        value = binding["mean_buffers"][name]
        need(type(value) is dict and set(value) == {"bytes", "sha256"} and value["bytes"] == size,
             "fixed_buffer_pin")
        sha(value["sha256"])


def vector(cap):
    return dict(reserved={k: 0 for k in cap}, attempted={k: 0 for k in cap},
                returned={k: 0 for k in cap})


def new_book(binding):
    validate_binding(binding)
    return dict(schema="hepta.usps-next512.scientific-book.v1", binding=binding,
        committed=0, context_slots_reserved=0, active=None, first_error=None, commits=[],
        context_output_bytes_reserved=0, context_serial_bytes_reserved=0, context_document_slots_reserved=0,
        network=vector(PATH_CAPS), auxiliary=vector(AUX_CAPS), reward=vector(REWARD_CAPS),
        path_calls_started=0, path_calls_returned=0, factor_products=0,
        union_exp_started=0, union_exp_returned=0, factor=None, factor_pin=None,
        fold_started=False, fold_complete=False, comparison_work=[],
        no_automatic_retry=True, random_draws=0, training_updates=0, reverse_calls=0,
        physical_cost=None, wall_seconds=None, peak_memory_bytes=None)


def validate_resume(book, binding):
    validate_binding(binding)
    need(type(book) is dict and book["schema"] == new_book(binding)["schema"]
         and book["binding"] == binding and book["first_error"] is None
         and book["active"] is None and book["no_automatic_retry"] is True
         and type(book["committed"]) is int and 0 <= book["committed"] <= COUNT
         and book["context_slots_reserved"] == book["committed"]
         and len(book["commits"]) == book["committed"]
         and not book["fold_started"], "only_authenticated_complete_context_prefix")
    n = book["committed"]
    need(book["context_output_bytes_reserved"] == n * CONTEXT_OUTPUT_BYTES
         and book["context_serial_bytes_reserved"] == n * CONTEXT_SERIAL_BYTES
         and book["context_document_slots_reserved"] == 4 * n, "resume_fixed_document_reservations")
    for index, row in enumerate(book["commits"]):
        need(row["index"] == index and row["identity"] == FIRST_ID + index
             and row["group"] == index // GROUP_SIZE, "contiguous_committed_contexts")
        for key in ("audit", "score", "commit"):
            need(type(row[key]["bytes"]) is int and row[key]["bytes"] > 0, "committed_output_size")
            sha(row[key]["sha256"])
    for key, caps, multiplier in (("network", PATH_CAPS, 960),
                                  ("auxiliary", AUX_CAPS, 3),
                                  ("reward", REWARD_ENVELOPE, 1)):
        observed = book[key]
        need(set(observed) == {"reserved", "attempted", "returned"}
             and all(set(observed[p]) == set(caps) for p in observed), "resume_account_shape")
        for name, value in caps.items():
            need(observed["reserved"][name] == n * multiplier * value
                 and type(observed["attempted"][name]) is int
                 and observed["attempted"][name] == observed["returned"][name]
                 and 0 <= observed["returned"][name] <= observed["reserved"][name],
                 "resume_conserved_scientific_budget")
    need(3 * n <= book["path_calls_returned"] == book["path_calls_started"] <= n * PER_CONTEXT_CALLS
         and 3 * n * 6080 <= book["network"]["returned"]["linear_mac"] <= n * PER_CONTEXT_MAC
         and 0 <= book["factor_products"] <= n * 150
         and n <= book["union_exp_returned"] == book["union_exp_started"] <= n * 320
         and book["union_exp_started"] == book["reward"]["attempted"]["reward_moment_exp_reserved"]
         and book["union_exp_returned"] == book["reward"]["returned"]["reward_moment_exp_reserved"],
         "resume_actual_totals")
    return book


def begin_context(book, index, deadline):
    need(type(deadline) in (int, float) and math.isfinite(deadline)
         and time.monotonic() < deadline, "fixed_group_absolute_deadline")
    need(book["first_error"] is None and book["active"] is None and not book["fold_started"]
         and type(index) is int and index == book["committed"] == book["context_slots_reserved"]
         and 0 <= index < COUNT, "one_unrepeated_context_before_model")
    book["context_slots_reserved"] += 1
    book["context_output_bytes_reserved"] += CONTEXT_OUTPUT_BYTES
    book["context_serial_bytes_reserved"] += CONTEXT_SERIAL_BYTES
    book["context_document_slots_reserved"] += 4
    for key, caps, multiplier in (("network", PATH_CAPS, 960),
                                  ("auxiliary", AUX_CAPS, 3),
                                  ("reward", REWARD_ENVELOPE, 1)):
        for name, cap in caps.items():
            value = multiplier * cap
            need(book[key]["reserved"][name] + value <= COUNT * multiplier * cap,
                 "global_pre_context_reservation")
            book[key]["reserved"][name] += value
    book["active"] = dict(index=index, identity=FIRST_ID + index, group=index // GROUP_SIZE,
                          scientific_account_collected=False, output_commit_returned=False, fully_reconciled=True)


def collect_context(book, groups, reward):
    """Called exactly once, including on failure. Missing work remains missing, never passed."""
    active = book["active"]
    need(active is not None and not active["scientific_account_collected"], "one_partial_account_collection")
    active["scientific_account_collected"] = True
    for group in groups:
        w = group["work"]
        book["path_calls_started"] += w["calls_started"]
        book["path_calls_returned"] += w["calls_returned"]
        for key, source in (("network", "network"), ("auxiliary", "aux")):
            for phase in ("attempted", "returned"):
                for name, value in w[source + "_" + phase].items():
                    book[key][phase][name] += value
        # A failed _absorb may not have collected its active call: retain it separately.
        if w["active_call"] is not None:
            active.setdefault("active_child_work_preserved", []).append(dict(
                call=w["active_call"], aggregation_may_be_partial=True))
            active["fully_reconciled"] = False
    if reward is not None:
        works = reward["admission"] + [reward["anchors_work"]] + reward["folds"]
        for w in works:
            for phase in ("attempted", "returned"):
                for name, value in w[phase].items():
                    book["reward"][phase][name] += value
        w = reward["anchors_work"]
        book["union_exp_started"] += w["reward_moment_exp_started"]
        book["union_exp_returned"] += w["reward_moment_exp_returned"]
        book["factor_products"] += reward["factor_products_returned"]
    for key in ("network", "auxiliary", "reward"):
        for name, attempted in book[key]["attempted"].items():
            need(type(attempted) is int and 0 <= book[key]["returned"][name] <= attempted
                 <= book[key]["reserved"][name], "global_actual_within_pre_reserved")
    if all(g["status"] == "law_complete" for g in groups) and len(groups) == 3:
        n = book["context_slots_reserved"]
        need(book["path_calls_started"] <= n * PER_CONTEXT_CALLS
             and book["network"]["returned"]["linear_mac"] <= n * PER_CONTEXT_MAC,
             "fixed_route_exact_upper_bounds")
