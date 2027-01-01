"""Versioned target checks using the unchanged physical-history and owner helpers."""
from dataclasses import asdict
import hashlib

from four_modal_joint_v1 import four_contract as contract
from four_modal_ndu_joint_v1.portfolio import MAX_PLAN_BYTES
from four_modal_ndu_joint_v1.controller_state import (
    FIELDS as ORIGINAL_FIELDS, choose, decoded, hex_digest, need, physical,
)

from .quality_contract import PURPOSE, begin, failed, take, terminal_debit_ticks
from .quality_graph import PROFILE

FIELDS = ORIGINAL_FIELDS | {"replay_purpose", "quality_source_generation", "quality_evidence_json"}


def audit_control(control, registry, native_identity, graph, ids, plan,
                  initial_digests, quality, generation, *, work, trace):
    begin(work, trace, (control, graph, plan, quality))
    try:
        need(type(control) is dict and set(control) == FIELDS, "exact durable replay controller schema")
        need(control["replay_purpose"] == PURPOSE
             and control["quality_source_generation"] == generation
             and type(control["quality_evidence_json"]) is str
             and control["quality_evidence_json"].encode("ascii") == quality.raw,
             "exact private offline quality record")
        quality_rows = quality.document()["records"]
        need(control["schema"] == "hepta.joint-controller-state.v1" and control["profile"] == PROFILE
             and control["phase"] in ("NEW", "READY", "CLEANED", "TERMINAL"), "controller profile and phase")
        need(all(type(control[k]) is int and control[k] >= 0
                 for k in ("setup_fee_ticks", "slot_fee_ticks", "terminal_debit_ticks")), "typed nonnegative charges")
        slot = contract.integer(control["slot"], 0, contract.NDU_HORIZON, "committed slot")
        p = contract.progress(control["progress"]); phase = control["phase"]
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
            trace["provisional"] = (slot, p, phase)
            take(work, trace, "audit_new_return")
            trace["returned"] = True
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
            take(work, trace, "audit_slot")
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
                     "four-ndu-slot-"+str(index).zfill(2), digests, terminal)
            if label in ("image.readout", "speech.readout"):
                kind = label.split(".")[0]
                need(len(row["physical_records"]) == 1
                     and row["physical_records"][0]["emission_digest"] ==
                     quality_rows[kind]["emission_tree_digest"],
                     "actual replay output differs from recorded-quality model")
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
                     "four-ndu-cleanup", digests, set(unfinished))
            need(type(control["terminal_debit_ticks"]) is int
                 and control["terminal_debit_ticks"] == terminal_debit_ticks(p, quality)-int(phase == "CLEANED")*contract.CLEANUP_TICKS,
                 "terminal declared preference plus stops and close")
        need(control["model_state_digests"] == digests, "all last committed actual model digests")
        trace["provisional"] = (slot, p, phase)
        take(work, trace, "audit_return")
        trace["returned"] = True
        return slot, p, phase

    except BaseException as error:
        failed(trace, error)
        raise
