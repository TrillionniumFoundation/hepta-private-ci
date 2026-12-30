"""Replay a complete fixed baseline table against physical and owner evidence."""
import hashlib

from four_modal_joint_v1 import four_contract as contract
from four_modal_ndu_joint_v1.controller_state import decoded, hex_digest, need, physical
from .problem_contract import PROFILE

FIELDS = {"schema","profile","phase","policy","problem_digest","objective_digest","model_generation",
    "source_digest","resource_digest","slot","progress","tail_mode","tail_remaining",
    "selector_table","table_digest","setup_json","setup_fee_ticks","slot_fee_ticks",
    "terminal_debit_ticks","slot_records","cleanup_json","model_state_digests"}


def next_choice(graph, ids, choices, slot, progress, tail_mode):
    legal = contract.ndu_legal_actions(slot,progress,contract.FULL_PHYSICAL_COST,tail_mode)
    need(slot < 36, "no baseline action after deadline")
    node = graph["nodes"][ids[tuple(progress)]]
    choice = "TAIL" if tail_mode else choices[node["id"]]
    if choice == "TAIL":
        label,after,tail = "wait",tuple(progress),True
    else:
        need(type(choice) is int and 0 <= choice < len(node["actions"]), "baseline action index")
        edge = node["actions"][choice]
        label,after,tail = edge["label"],tuple(graph["nodes"][edge["next"]]["progress"]),False
    need((label,after) in legal, "baseline table selected an unavailable actual action")
    return label,after,tail


def audit(control, registry, graph, ids, choices, problem_digest, policy, initial_digests):
    need(type(control) is dict and set(control) == FIELDS, "exact baseline durable schema")
    phase = control["phase"]
    need(control["schema"] == "hepta.joint-controller-state.v1" and control["profile"] == PROFILE
         and phase in ("NEW","READY","CLEANED","TERMINAL")
         and control["policy"] == policy and control["problem_digest"] == problem_digest,
         "baseline profile and common finite problem identity")
    need(control["objective_digest"] == graph["bindings"][2]
         and control["model_generation"] == registry.generation
         and control["source_digest"] == contract.digest(registry.sources)
         and control["resource_digest"] == registry.resource_digest, "complete baseline actual identity")
    slot = contract.integer(control["slot"],0,36,"baseline slot")
    progress = contract.progress(control["progress"])
    need(type(control["tail_mode"]) is bool and type(control["tail_remaining"]) is int
         and control["tail_remaining"] == (36-slot if control["tail_mode"] else 0)
         and type(control["slot_records"]) is list and len(control["slot_records"]) == slot,
         "baseline tail cursor and complete slot history")
    need(all(type(control[k]) is int and control[k] >= 0
             for k in ("setup_fee_ticks","slot_fee_ticks","terminal_debit_ticks")),
         "exact integer declared charges")
    if phase == "NEW":
        need(slot == 0 and progress == (0,0,0,0) and not control["tail_mode"]
             and all(control[k] is None for k in ("selector_table","table_digest","setup_json","cleanup_json"))
             and [control[k] for k in ("setup_fee_ticks","slot_fee_ticks","terminal_debit_ticks")] == [0,0,0]
             and control["model_state_digests"] == initial_digests, "empty unadmitted baseline")
        return slot,progress,phase
    text = control["selector_table"]
    need(choices is not None and type(text) is str and hex_digest(control["table_digest"])
         and hashlib.sha256(text.encode("ascii")).hexdigest() == control["table_digest"],
         "persisted complete fixed selector table")
    receipt = decoded(control["setup_json"])
    need(set(receipt) == {"selector_calls","native_launches","declared_native_work","table_sha256",
                          "table_bytes","table_build_seconds","common_problem_digest"}
         and receipt["selector_calls"] == 1 and receipt["native_launches"] == 0
         and receipt["declared_native_work"] == 0 and receipt["table_sha256"] == control["table_digest"]
         and receipt["table_bytes"] == len(text.encode("ascii"))
         and type(receipt["table_build_seconds"]) in (int,float) and receipt["table_build_seconds"] >= 0
         and receipt["common_problem_digest"] == problem_digest
         and control["setup_fee_ticks"] == 10000000, "truthful one-admission fixed baseline setup")
    cursor,tail,fee,digests = (0,0,0,0),False,0,dict(initial_digests)
    for index,text in enumerate(control["slot_records"]):
        row = decoded(text)
        label,after,next_tail = next_choice(graph,ids,choices,index,cursor,tail)
        expected_fee = contract.slot_fee(cursor,label)
        need(set(row) == {"slot","action","progress_before","progress_after","tail_mode",
                         "tail_remaining","fee_ticks","physical_records"}
             and row["slot"] == index and row["action"] == label
             and row["progress_before"] == list(cursor) and row["progress_after"] == list(after)
             and type(row["tail_mode"]) is bool and row["tail_mode"] == next_tail
             and row["tail_remaining"] == (35-index if next_tail else 0)
             and type(row["fee_ticks"]) is int and row["fee_ticks"] == expected_fee,
             "baseline trajectory or fee differs from the committed fixed rule")
        terminal = {k for k,x,m in zip(contract.KINDS,after,contract.MAX_PROGRESS) if x == m}
        physical(row["physical_records"],[] if label == "wait" else [label],
                 "four-baseline-slot-"+str(index).zfill(2),digests,terminal)
        cursor,tail,fee = after,next_tail,fee+expected_fee
    need(cursor == progress and tail == control["tail_mode"] and fee == control["slot_fee_ticks"],
         "baseline replayed cursor and fees")
    if phase == "READY":
        need(control["cleanup_json"] is None and control["terminal_debit_ticks"] == 0,
             "no uncommitted cleanup charge")
    else:
        need(slot == 36, "all actual WAIT slots precede terminal cleanup")
        unfinished = [k for k,x,m in zip(contract.KINDS,progress,contract.MAX_PROGRESS) if x < m]
        need(bool(unfinished), "H36 cannot finish all 44 model phases")
        row = decoded(control["cleanup_json"])
        need(set(row) == {"progress","unfinished","fee_ticks","physical_records"}
             and row["progress"] == list(progress) and row["unfinished"] == unfinished
             and row["fee_ticks"] == len(unfinished)*1000000, "baseline actual cleanup")
        physical(row["physical_records"],[k+".stop" for k in unfinished],
                 "four-baseline-cleanup",digests,set(unfinished))
        need(control["terminal_debit_ticks"] == contract.terminal_loss(progress)-int(phase == "CLEANED")*1000000,
             "baseline terminal preference/stops/close counted once")
    need(control["model_state_digests"] == digests, "all baseline last physical state digests")
    return slot,progress,phase
