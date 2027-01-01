"""Reconcile the durable controller, complete plan, real phases and owner ledger."""
from dataclasses import asdict
import hashlib
import json
import math
import re

from four_modal_joint_v1 import four_contract as contract
from .portfolio import MAX_PLAN_BYTES, PROFILE
from .limited_contract import (HARD_LIMITS, MAXIMUM_OWNER_OPERATIONS_USED,
    EXPECTED_SERVICE_PROGRESS, EXPECTED_SERVICE_STAGES, EXPECTED_FIRST_WAIT_SLOT)

FIELDS = {"schema", "profile", "phase", "slot", "progress", "tail_mode", "tail_remaining",
    "objective_digest", "model_generation", "source_digest", "resource_digest", "input_digest",
    "plan_tsv", "plan_digest", "setup_json", "setup_fee_ticks", "slot_fee_ticks",
    "terminal_debit_ticks", "slot_records", "cleanup_json", "model_state_digests"}


def need(condition, message):
    if not condition:
        raise ValueError(message)


def physical_node(graph, ids, progress):
    p = contract.progress(progress)
    contract.remaining(p, HARD_LIMITS)
    index = ids.get(p)
    need(type(index) is int and 0 <= index < graph["counts"]["physical_progress_states"],
         "only a feasible physical progress has an owner mapping")
    node = graph["nodes"][index]
    need(node["id"] == index and node["padding"] is False
         and node["progress"] == list(p) and node["layer"] == sum(p),
         "format padding cannot be a controller or restored model state")
    return node


def encoded(value, limit=16384):
    text = contract.canonical(value).decode()
    need(len(text.encode()) <= limit, "bounded finite JSON metadata")
    return text


def decoded(text, limit=16384):
    need(type(text) is str and len(text.encode()) <= limit, "bounded JSON string required")
    value = json.loads(text)
    need(encoded(value, limit) == text, "canonical finite JSON metadata")
    return value


def hex_digest(value):
    return type(value) is str and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def physical(records, actions, prefix, digests, terminal):
    need(type(records) is list and len(records) == len(actions), "exact actual record count")
    for row, label in zip(records, actions):
        kind, action = label.split(".")
        quote = dict(zip(contract.AXES, (0, 0, 0, 0) if action == "stop" else contract.NEXT_COST[label]))
        need(row["process_id"] == kind and row["action"] == action
             and row["operation_id"] == prefix+":"+kind
             and row["quoted_cost"] == row["observed_cost"] == quote
             and row["outcome"] == ("stopped" if kind in terminal else "succeeded")
             and hex_digest(row["state_digest"]) and hex_digest(row["emission_digest"]),
             "committed physical record differs from admitted action")
        for key in ("numerical_kernel_seconds", "serialization_seconds"):
            need(type(row[key]) in (int, float) and math.isfinite(row[key]) and row[key] >= 0,
                 "finite nonnegative observed timing")
        need(type(row["state_bytes"]) is int and 0 < row["state_bytes"] <= 4*1024*1024
             and type(row["emission_bytes"]) is int and 0 <= row["emission_bytes"] <= 4*1024*1024,
             "bounded actual serialized record")
        need((row["emission_bytes"] == 0) == (quote["output_bytes"] == 0),
             "emission presence differs from admitted logical output")
        digests[kind] = row["state_digest"]


def choose(graph, ids, plan, slot, progress, tail_mode):
    legal = contract.ndu_legal_actions(slot, progress, HARD_LIMITS, tail_mode)
    need(slot < contract.NDU_HORIZON, "no service after deadline")
    node = physical_node(graph, ids, progress)
    choice = "TAIL" if tail_mode else plan["states"][node["id"]]["choice"]
    if choice == "TAIL":
        label, after, tail = "wait", tuple(progress), True
    else:
        need(type(choice) is int and 0 <= choice < len(node["actions"]), "selected service index")
        edge = node["actions"][choice]
        target = graph["nodes"][edge["next"]]
        need(target["padding"] is False, "service cannot target format padding")
        after = tuple(target["progress"])
        need(physical_node(graph, ids, after)["id"] == edge["next"], "physical successor identity")
        label, tail = edge["label"], False
    need((label, after) in legal, "planned action is unavailable under actual slot and budget")
    return label, after, tail


def require_tail_path(graph, ids, plan):
    """Reject a returned plan that violates the proved profile gate; never replace it."""
    progress = (0, 0, 0, 0)
    for slot in range(EXPECTED_SERVICE_STAGES):
        label, progress, tail = choose(graph, ids, plan, slot, progress, False)
        need(label != "wait" and not tail, "actual native plan must perform four services")
    need(progress == EXPECTED_SERVICE_PROGRESS, "actual native plan must finish image and speech")
    label, after, tail = choose(graph, ids, plan, EXPECTED_FIRST_WAIT_SLOT, progress, False)
    need(label == "wait" and tail and after == progress, "actual native plan must then select TAIL")


def audit_control(control, registry, native_identity, graph, ids, plan, initial_digests):
    need(type(control) is dict and set(control) == FIELDS, "exact durable controller schema")
    need(control["schema"] == "hepta.joint-controller-state.v1" and control["profile"] == PROFILE
         and control["phase"] in ("NEW", "READY", "CLEANED", "TERMINAL"), "controller profile and phase")
    need(all(type(control[k]) is int and control[k] >= 0
             for k in ("setup_fee_ticks", "slot_fee_ticks", "terminal_debit_ticks")), "typed nonnegative charges")
    slot = contract.integer(control["slot"], 0, contract.NDU_HORIZON, "committed slot")
    p = contract.progress(control["progress"]); phase = control["phase"]
    physical_node(graph, ids, p)
    need(control["objective_digest"] == graph["bindings"][2]
         and control["model_generation"] == registry.generation
         and control["source_digest"] == contract.digest(registry.sources)
         and control["resource_digest"] == registry.resource_digest
         and hex_digest(control["input_digest"]), "immutable actual controller binding")
    need(type(control["tail_mode"]) is bool and type(control["tail_remaining"]) is int
         and control["tail_remaining"] == (contract.NDU_HORIZON-slot if control["tail_mode"] else 0),
         "committed tail cursor")
    need(type(control["slot_records"]) is list and len(control["slot_records"]) == slot
         and type(control["model_state_digests"]) is dict
         and set(control["model_state_digests"]) == set(contract.KINDS), "whole committed history and members")
    if phase == "NEW":
        need(slot == 0 and p == (0, 0, 0, 0) and not control["tail_mode"]
             and all(control[k] is None for k in ("plan_tsv", "plan_digest", "setup_json", "cleanup_json"))
             and [control[k] for k in ("setup_fee_ticks", "slot_fee_ticks", "terminal_debit_ticks")] == [0, 0, 0]
             and control["model_state_digests"] == initial_digests, "new controller must be empty")
        return slot, p, phase
    need(plan is not None and type(control["plan_tsv"]) is str
         and len(control["plan_tsv"].encode("ascii")) <= MAX_PLAN_BYTES
         and hashlib.sha256(control["plan_tsv"].encode("ascii")).hexdigest() == control["plan_digest"],
         "complete original native table must remain committed")
    receipt = decoded(control["setup_json"], 32768)
    need(receipt["identity"] == asdict(native_identity) and receipt["launch_attempts"] == 1
         and receipt["process_started"] is True and receipt["returncode"] == 0
         and receipt["external_timeout"] is False and receipt["error"] is None
         and receipt["source_and_binary_rechecked"] is True
         and receipt["stdin_sha256"] == control["input_digest"]
         and receipt["files"]["stdout.tsv"]["sha256"] == control["plan_digest"]
         and receipt["completed_operations"] == plan["work"]
         and receipt["numerical_gate_passed"] is True
         and receipt["execution_authority_from_native"] is False
         and plan["precision"] and 0 <= plan["gap"] <= 1e-8, "committed qualified one-call setup")
    need(type(control["setup_fee_ticks"]) is int
         and control["setup_fee_ticks"] == contract.SETUP_TICKS+contract.NATIVE_WORK_PRICE_TICKS*plan["work"],
         "actual work setup fee")
    cursor, tail, fee, digests = (0, 0, 0, 0), False, 0, dict(initial_digests)
    for index, text in enumerate(control["slot_records"]):
        row = decoded(text)
        label, after, next_tail = choose(graph, ids, plan, index, cursor, tail)
        expected_fee = contract.slot_fee(cursor, label)
        need(set(row) == {"slot", "action", "progress_before", "progress_after", "tail_mode",
                          "tail_remaining", "fee_ticks", "physical_records"}
             and row["slot"] == index and row["action"] == label
             and row["progress_before"] == list(cursor) and row["progress_after"] == list(after)
             and type(row["tail_mode"]) is bool and row["tail_mode"] == next_tail
             and row["tail_remaining"] == (contract.NDU_HORIZON-index-1 if next_tail else 0)
             and type(row["fee_ticks"]) is int and row["fee_ticks"] == expected_fee,
             "history disagrees with the committed policy and charges")
        terminal = {k for k, x, m in zip(contract.KINDS, after, contract.MAX_PROGRESS) if x == m}
        physical(row["physical_records"], [] if label == "wait" else [label],
                 "four-calls4-ndu-slot-"+str(index).zfill(2), digests, terminal)
        cursor, tail, fee = after, next_tail, fee+expected_fee
    need(cursor == p and tail == control["tail_mode"] and type(control["slot_fee_ticks"]) is int
         and control["slot_fee_ticks"] == fee, "replayed committed slot cursor and total fee")
    if phase == "READY":
        need(control["cleanup_json"] is None and control["terminal_debit_ticks"] == 0,
             "deadline cleanup has not yet committed")
    else:
        need(slot == contract.NDU_HORIZON, "cleanup and close require all actual slots")
        unfinished = [k for k, x, m in zip(contract.KINDS, p, contract.MAX_PROGRESS) if x < m]
        need(bool(unfinished), "the fixed 36-slot graph cannot finish 44 service actions")
        row = decoded(control["cleanup_json"])
        need(set(row) == {"progress", "unfinished", "fee_ticks", "physical_records"}
             and row["progress"] == list(p) and row["unfinished"] == unfinished
             and row["fee_ticks"] == len(unfinished)*contract.CLEANUP_TICKS,
             "exact deadline cleanup and zero-fee coordinator")
        physical(row["physical_records"], [k+".stop" for k in unfinished],
                 "four-calls4-ndu-cleanup", digests, set(unfinished))
        need(type(control["terminal_debit_ticks"]) is int
             and control["terminal_debit_ticks"] == contract.terminal_loss(p)-int(phase == "CLEANED")*contract.CLEANUP_TICKS,
             "terminal declared preference plus stops and close")
    need(control["model_state_digests"] == digests, "all last committed actual model digests")
    return slot, p, phase


def audit_owner(joint, registry, graph, slot, progress, phase):
    view = joint.owner.inspect(joint.frontier.run_id)
    unfinished = sum(x < m for x, m in zip(progress, contract.MAX_PROGRESS))
    clean = phase in ("CLEANED", "TERMINAL")
    operations = 0 if phase == "NEW" else 1+slot+sum(progress)+int(clean)*(unfinished+1)+int(phase == "TERMINAL")
    need(operations <= MAXIMUM_OWNER_OPERATIONS_USED and view["run"]["objective"] == graph["bindings"][2]
         and view["run"]["initial"] == dict(zip(contract.AXES, HARD_LIMITS))
         and view["run"]["remaining"] == dict(zip(contract.AXES, contract.remaining(progress, HARD_LIMITS)))
         and view["run"]["maximum_operations"] == contract.MAXIMUM_OWNER_OPERATIONS
         and view["run"]["used_operations"] == operations, "actual owner balance and operation accounting")
    rows = {r["process_id"]:r for r in view["processes"]}
    need(set(rows) == {"controller", *contract.KINDS} and set(joint.members) == set(contract.KINDS),
         "complete five-member actual portfolio")
    for kind, value, maximum in zip(contract.KINDS, progress, contract.MAX_PROGRESS):
        member, row = joint.members[kind], rows[kind]
        expected_phase = "TERMINAL" if clean else contract.phase(kind, value)
        expected_index = value+int(clean and value < maximum)
        need(member.payload["phase"] == expected_phase and member.payload["action_index"] == expected_index
             and joint.control["model_state_digests"][kind] == member.frontier.state_digest
             and row["binding"] == asdict(member.binding)
             and {k:row[k] for k in asdict(member.frontier)} == asdict(member.frontier)
             and row["status"] == ("stopped" if expected_phase == "TERMINAL" else "active")
             and row["pending_operation"] is None, "actual model phase/frontier differs from plan progress")
    row = rows["controller"]
    need(row["binding"] == asdict(joint.binding)
         and joint.binding.objective_digest == graph["bindings"][2]
         and joint.binding.model_generation == registry.generation
         and joint.binding.resource_profile_digest == registry.resource_digest
         and {k:row[k] for k in asdict(joint.frontier)} == asdict(joint.frontier)
         and row["status"] == ("stopped" if phase == "TERMINAL" else "active")
         and row["pending_operation"] is None, "actual coordinator frontier")
    return view
