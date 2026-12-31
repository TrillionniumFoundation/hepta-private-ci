"""Every service action is checked against this owner and its committed setup value."""
from dataclasses import asdict
import copy
from state_codec import tree_digest
from .three_contract import MEMBERS,AXES,FULL_LIMITS,VALUE_SCHEMA,action_cost,digest,Unsupported
from .value_state import read_value,strict_json,validate_control

def committed_value(joint):
    if (joint is None or joint.failed or set(joint.members)!={"image","video"}
            or joint.control["phase"]!="READY"):
        raise Unsupported("active complete three-member owner")
    validate_control(joint.control)
    if tree_digest(joint.control)!=joint.frontier.state_digest:
        raise Unsupported("local controller differs from its committed state")
    value=read_value(joint.control["value_json"])
    if (value["query"]["run_id"]!=joint.frontier.run_id
            or joint.control["objective_digest"]!=joint.binding.objective_digest
            or joint.control["execution_generation"]!=joint.binding.model_generation):
        raise Unsupported("saved setup belongs to this same run")
    if joint.control["member_digests"]!={k:m.frontier.state_digest for k,m in joint.members.items()}:
        raise Unsupported("both current committed model frontiers")
    return value

def next_plan_step(value,slot,progress,remaining,used_operations):
    if (type(value) is not dict or value.get("schema")!=VALUE_SCHEMA or value.get("authority")!="DENY_ALL"
            or type(slot) is not int or not 0<=slot<8):
        raise Unsupported("new saved plan and fixed slot")
    query,plan=value["query"],value["selected_plan"]
    before=(0,0) if slot==0 else tuple(plan["steps"][slot-1]["progress_after"])
    spent=(0,0,0,0) if slot==0 else tuple(plan["steps"][slot-1]["cumulative_physical"])
    operations=0 if slot==0 else plan["steps"][slot-1]["cumulative_owner_operations"]
    if (tuple(progress)!=before or tuple(remaining)!=tuple(a-b for a,b in zip(query["remaining"],spent))
            or used_operations!=1+operations):
        raise Unsupported("actual progress/remaining/owner operations before the saved next step")
    step=plan["steps"][slot]
    return dict(authority="DENY_ALL",control_action="dispatch" if step["actions"] else "wait",
        actions=copy.deepcopy(step["actions"]),expected_physical_cost=dict(zip(AXES,step["physical_cost"])))

def action_set(joint,value):
    slot=joint.control["slot"]
    if type(slot) is not int or not 0<=slot<=8:raise Unsupported("persistent slot")
    if slot<8:
        actions=[tuple(a) for a in value["selected_plan"]["steps"][slot]["actions"]]
        return slot,actions,"dispatch" if actions else "wait"
    actions=[(k,"stop") for k in ("image","video") if joint.members[k].payload["phase"]!="TERMINAL"]
    if len(actions)+1!=value["selected_plan"]["cleanup_owner_operations"]:
        raise Unsupported("one coordinator plus actually unfinished models")
    return slot,actions,"cleanup" if actions else "wait"

def check_anchor(joint,value,require_pending=False):
    slot,actions,control=action_set(joint,value)
    view=joint.owner.inspect(joint.frontier.run_id);rows={r["process_id"]:r for r in view["processes"]}
    if (set(rows)!=set(MEMBERS) or view["run"]["objective"]!=joint.binding.objective_digest
            or tuple(view["run"]["initial"][a] for a in AXES)!=FULL_LIMITS
            or view["run"]["maximum_operations"]!=32 or len(view["operations"])>32):
        raise Unsupported("complete original owner with this fixed resource profile")
    proof=strict_json(joint.control["storage_proof_json"])
    historical=joint.owner.inspect_batch(joint.frontier.run_id,proof["batch_id"])
    if historical["outcome"]!="committed" or historical["tickets"]!=proof["tickets"]:
        raise Unsupported("the actual completed setup batch, not a caller-created proof flag")
    before_batch=dict(historical,outcome="pending")
    if digest(before_batch)!=value["query"]["admitted_batch_digest"]:
        raise Unsupported("saved paid query is bound to that exact admitted setup")
    local={"controller":(joint.frontier,joint.binding,joint.control)}
    local.update({k:(m.frontier,m.binding,m.payload) for k,m in joint.members.items()})
    if any(tree_digest(v)!=f.state_digest for f,b,v in local.values()):
        raise Unsupported("all actual local payload hashes")
    pending=joint.pending;expected={};reserved=dict.fromkeys(AXES,0);count=0
    if require_pending and pending is None:raise Unsupported("actual whole pending batch before raw/kernel")
    if pending is not None:
        batch,tickets=pending;actual=joint.owner.inspect_batch(joint.frontier.run_id,batch)
        if (actual["outcome"]!="pending" or actual["tickets"]!=[asdict(t) for t in tickets]
                or [(t.frontier.process_id,t.action) for t in tickets]!=[("controller",control)]+actions):
            raise Unsupported("actual complete current action set")
        for ticket in tickets:
            kind=ticket.frontier.process_id;cost=asdict(ticket.cost)
            wanted=(dict.fromkeys(AXES,0) if kind=="controller" or ticket.action=="stop" else
                dict(zip(AXES,action_cost(value["selected_plan"]["image_mode"],kind,ticket.action))))
            if cost!=wanted:raise Unsupported("true quoted physical reservation")
            expected[kind]=(ticket.frontier,"pending")
            reserved={a:reserved[a]+cost[a] for a in AXES}
        count=len(tickets)
    for k,(old,binding,payload) in local.items():
        f,status=expected.get(k,(old,"stopped" if payload["phase"]=="TERMINAL" else "active"))
        row=rows[k]
        if (row["epoch"],row["revision"],row["state_digest"],row["status"],row["binding"])!=(
                f.epoch,f.revision,f.state_digest,status,asdict(binding)):
            raise Unsupported("complete current binding/epoch/revision/status; restored workers fenced")
    spent={a:sum(o["ticket"]["cost"][a] for o in view["operations"]) for a in AXES}
    if (view["run"]["used_operations"]!=len(view["operations"]) or
            view["run"]["remaining"]!={a:view["run"]["initial"][a]-spent[a] for a in AXES}):
        raise Unsupported("conserved actual ledger")
    remaining=tuple(view["run"]["remaining"][a]+reserved[a] for a in AXES)
    used=view["run"]["used_operations"]-count
    progress=tuple(joint.members[k].payload["action_index"] for k in ("image","video"))
    if slot<8:next_plan_step(value,slot,progress,remaining,used)
    else:
        final=value["selected_plan"]["steps"][-1]
        if (progress!=tuple(final["progress_after"]) or used!=1+value["selected_plan"]["generation_owner_operations"]
                or remaining!=tuple(a-b for a,b in zip(value["query"]["remaining"],final["cumulative_physical"]))):
            raise Unsupported("all actual eight service/WAIT stages precede cleanup")
    return value

def authorize(joint,adapter,action,quoted_cost,require_pending):
    value=committed_value(joint);slot,actions,_=action_set(joint,value)
    if joint.members[adapter.kind].adapter is not adapter or (adapter.kind,action) not in actions:
        raise Unsupported("the immutable plan's current member action")
    wanted=(dict.fromkeys(AXES,0) if action=="stop" else
        dict(zip(AXES,action_cost(value["selected_plan"]["image_mode"],adapter.kind,action))))
    if quoted_cost!=wanted:raise Unsupported("actual delegate quote equals saved catalog")
    return check_anchor(joint,value,require_pending)
