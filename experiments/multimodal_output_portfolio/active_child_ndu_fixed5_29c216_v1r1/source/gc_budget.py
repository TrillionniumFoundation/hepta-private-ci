"""Actual budget/fee placement for the new fixed one-active-child graph."""
from fractions import Fraction
import am_contract as active
import modal_path_budget as old
import mm4_fees
from modal_recording import cost, KEYS
import gc_contract as C

def physics():
    return cost(actor=1,kernel=1,q_step=16,readout=1,head4=1,
                scalar_multiply=5,scalar_add=10,tanh=5)

def selected_flow(mode):
    w=active.forward_work(1<<mode)
    return cost(actuator=w["candidate_blocks"],
        scalar_multiply=w["candidate_multiply"]+w["gain_multiply"]+w["flow_multiply"],
        scalar_add=w["candidate_add"]+w["flow_add"],
        tanh=w["candidate_tanh"]+w["flow_tanh"])

def prefix():
    return old.prefix(4)

def offline_forward():
    return old.add(prefix(),old.controller(),*(physics() for _ in range(8)))

def actual_view(before,after):
    if set(before)!=set(KEYS) or set(after)!=set(KEYS):
        raise ValueError("Complete actual original Recorder vectors")
    delta={k:after[k]-before[k] for k in KEYS}
    if delta!=prefix():raise ValueError("Actually executed root four-block prefix")
    alternatives=tuple(old.add(physics(),selected_flow(m)) for m in range(4))
    upper=cost(**{k:max(v[k] for v in alternatives) for k in KEYS})
    limits=old.add(prefix(),old.controller(),old.finish(),upper)
    result={"limits":limits,"reserved":delta,"failed":False,
        "scope":"new selected-path full active candidate plus flow; actual prefix",
        "offline_enumeration_not_one_deployed_path":True,
        "extra_dimensions":{"exp_limit":1,"expm1_limit":1,"exp_used":0,"expm1_used":0},
        "hard_finish_reserved_not_executed_by_target_free_qualification":True}
    return result

def path_after(view,mode):
    tail=old.add(old.controller(),physics(),selected_flow(mode))
    used=old.add(view["reserved"],tail)
    if any(used[k]+old.finish()[k]>view["limits"][k] for k in KEYS):
        raise ValueError("One selected branch must leave room for a full original emit")
    return {"limits":dict(view["limits"]),"reserved":used,"failed":False,
        "remaining":{k:view["limits"][k]-used[k] for k in KEYS},
        "exp_used":1,"expm1_used":1,"hard_finish_reserved":old.finish(),
        "path_scope":"one real branch; other seven enumerated branches have separate work"}

def fees(packet,price_policy):
    result=mm4_fees.per_row(packet,price_policy)
    record=mm4_fees.record(packet,result,price_policy)
    if (active.PRICE!=C.PRICE or result["critic"]!=C.PRICE
        or any(result["terminal"][m]-active.cash(1<<m)!=price_policy["emit"] for m in range(4))):
        raise ValueError("One identical whole candidate-and-flow P, not P twice")
    stop=result["static_total"][15]+result["critic"]
    paid=tuple(result["dynamic_root"]+result["current"][m]+result["terminal"][m]+result["critic"] for m in range(4))
    if any(v>C.CASH_CAP for v in (stop,*paid)):
        raise ValueError("Fixed exact path cash cap")
    return result,{"original":record,"selected_path_cap":C.CASH_CAP,
        "Stop_total":stop,"continuation_total":paid,
        "terminal_P_is_same_active_candidate_cash_not_an_additional_charge":True,
        "new_flow_price_is_normative_whole_block_P_not_measured_hardware":True}

def active_cash(fees,mode):
    # This prefix includes the eventual emit component, not a second candidate P.
    paid=fees["dynamic_root"]+fees["current"][mode]+fees["critic"]+fees["terminal"][mode]-active.cash(1<<mode)
    return {"paid_prefix":paid,"remaining_cash":C.CASH_CAP-paid}

def local_active_work(mode,keep_live):
    f=active.forward_work(1<<mode)
    rs=tuple(active.reverse_work(1<<mode) for _ in C.COLUMNS) if keep_live else ()
    return active.add(f,*rs)

