"""Independent integer reconstruction of successful actual path charges."""
import hashlib
import json

from four_modal_joint_v1 import four_contract as contract
from four_modal_ndu_joint_v1.controller_state import need
from .problem_contract import COSTS, LIMITS, MAXIMUM, formula_tables, explicit_node, price


def document(policy, state, owner, physical_work, source_identities, setup_fee):
    need(state["phase"] == "TERMINAL" and state["slot"] == 36
         and len(state["slot_records"]) == 36 and type(setup_fee) is int and setup_fee >= 10000000,
         "only completed actual paths have a full setup value")
    tables = formula_tables()
    p,tail,fees = (0,0,0,0),False,0
    rows = []
    for index,text in enumerate(state["slot_records"]):
        row = json.loads(text)
        before = explicit_node(p,index,tail,tables)
        legal = dict(before["legal"])
        label = row["action"]
        need(label in legal and row["slot"] == index and row["progress_before"] == list(p),
             "actual path belongs to the shared structural action set")
        after = legal[label]; following_tail = tail or label == "wait"
        fee = 1000000+before["holding"]+price(label)
        need(type(row["fee_ticks"]) is int and row["fee_ticks"] == fee
             and row["progress_after"] == list(after) and row["tail_mode"] is following_tail
             and row["tail_remaining"] == (35-index if following_tail else 0),
             "actual path differs from independent integer pricing")
        need(len(row["physical_records"]) == int(label != "wait"), "one actual service or WAIT")
        if label != "wait":
            item = row["physical_records"][0]
            quote = dict(zip(contract.AXES,COSTS[label]))
            need(item["process_id"]+"."+item["action"] == label
                 and item["quoted_cost"] == item["observed_cost"] == quote,
                 "actual physical record differs from declared stage price")
        rows.append(row); p,tail,fees = after,following_tail,fees+fee
    final = explicit_node(p,36,tail,tables)
    unfinished = [k for k,x,m in zip(contract.KINDS,p,MAXIMUM) if x < m]
    clean = json.loads(state["cleanup_json"])
    need(unfinished and clean["unfinished"] == unfinished and clean["progress"] == list(p)
         and clean["fee_ticks"] == len(unfinished)*1000000
         and len(clean["physical_records"]) == len(unfinished), "all unfinished actual stops charged")
    for item,kind in zip(clean["physical_records"],unfinished):
        need(item["process_id"] == kind and item["action"] == "stop"
             and item["quoted_cost"] == item["observed_cost"] == dict(zip(contract.AXES,(0,0,0,0))),
             "actual cleanup must execute each zero-resource model stop")
    physical = dict(zip(contract.AXES,final["spent"]))
    need(state["progress"] == list(p) and state["slot_fee_ticks"] == fees
         and state["setup_fee_ticks"] == setup_fee and state["terminal_debit_ticks"] == final["terminal"]
         and physical_work == physical, "complete independently reconstructed path totals")
    operations = 1+36+sum(p)+len(unfinished)+2
    need(operations <= 79 and owner["run"]["used_operations"] == operations
         and len(owner["operations"]) == operations and owner["run"]["maximum_operations"] == 80
         and owner["run"]["initial"] == dict(zip(contract.AXES,LIMITS))
         and owner["run"]["remaining"] == dict(zip(contract.AXES,final["remaining"]))
         and len(owner["processes"]) == 5
         and all(x["status"] == "stopped" and x["pending_operation"] is None for x in owner["processes"]),
         "closed five-member owner retains exact original resource admission")
    return dict(schema="hepta.four-baseline-successful-trajectory.v1",policy=policy,
        source_identities=source_identities,setup_fee_ticks=setup_fee,slots=rows,progress=list(p),
        terminal_loss_ticks=final["terminal"],generation_slot_fee_sum_ticks=fees,
        terminal_fee_rule="unfinished preference + each stop + close, exactly once",
        physical_work=physical,used_owner_operations=operations,
        full_bindings={x["process_id"]:x["binding"] for x in owner["processes"]},
        owner=owner,original_controller_profile=state["profile"],actual_path_complete=True,
        host_cost_is_not_native_work=True,full_setup_value_pending=True)


def audit_record(document, exact_file_sha):
    need(document["actual_path_complete"] is True and len(document["slots"]) == 36,
         "a failed or incomplete trajectory cannot enter a full value audit")
    return dict(policy=document["policy"],setup_fee_ticks=document["setup_fee_ticks"],
        slots=[dict(slot=x["slot"],fee_ticks=x["fee_ticks"]) for x in document["slots"]],
        terminal_loss_ticks=document["terminal_loss_ticks"],trajectory_sha256=exact_file_sha)
