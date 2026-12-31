"""Setup computes after its single admission; every later service/WAIT remains paid."""
from .three_contract import AXES,Unsupported
from .value_state import read_value
from .execution_guard import committed_value,check_anchor,next_plan_step

def setup(joint,batch_id):
    joint.verify_local()
    if joint.control["phase"]!="NEW" or getattr(joint,"setup_planner",None) is None:
        raise Unsupported("one fresh three-member setup, never a restored replan")
    def update(control,successors,records):
        if records or set(successors)!={"image","video"}:
            raise Unsupported("setup has no model actions")
        chosen=joint.setup_planner.choose(joint)
        if chosen["authority"]!="DENY_ALL":raise Unsupported("computation cannot grant execution")
        return dict(control,phase="READY",slot=0,member_digests=successors,
            value_json=chosen["value_json"],value_digest=chosen["value_digest"],
            storage_proof_json=chosen["storage_proof_json"],storage_proof_digest=chosen["storage_proof_digest"],
            declared_charged_fee_ticks=chosen["setup_fee_ticks"])
    return joint.execute(batch_id,"setup",(),update)

def step(joint,batch_id):
    joint.verify_local();value=committed_value(joint);check_anchor(joint,value)
    slot=joint.control["slot"];view=joint.owner.inspect(joint.frontier.run_id)
    current=next_plan_step(value,slot,tuple(joint.members[k].payload["action_index"] for k in ("image","video")),
        tuple(view["run"]["remaining"][a] for a in AXES),view["run"]["used_operations"])
    actions=tuple((k,a,None) for k,a in current["actions"])
    def update(control,successors,records):
        observed={a:sum(r["observed_cost"][a] for r in records) for a in AXES}
        if observed!=current["expected_physical_cost"]:
            raise Unsupported("actual physical work equals admitted plan")
        actual_fee=sum(observed[a]*price for a,price in zip(AXES,(10,1000000,10000,10)))+(1+len(records))*100000
        planned=value["selected_plan"]["steps"][slot]["fee_rate_ticks"]
        if slot==7:
            planned-=(value["selected_plan"]["cleanup_owner_operations"]+1)*100000
        if actual_fee!=planned:
            raise Unsupported("actual current fee; final-stage cleanup/close is only a valuation convention")
        return dict(control,slot=slot+1,member_digests=successors,
                    declared_charged_fee_ticks=control["declared_charged_fee_ticks"]+actual_fee)
    return joint.execute(batch_id,current["control_action"],actions,update)

def cleanup(joint,batch_id):
    joint.verify_local();value=committed_value(joint);check_anchor(joint,value)
    if joint.control["slot"]!=8:raise Unsupported("all eight charged slots")
    actions=tuple((k,"stop",None) for k in ("image","video") if joint.members[k].payload["phase"]!="TERMINAL")
    if len(actions)+1!=value["selected_plan"]["cleanup_owner_operations"]:
        raise Unsupported("actual three-member cleanup")
    return joint.execute(batch_id,"cleanup" if actions else "wait",actions,
        lambda c,s,r:dict(c,phase="CLEANED",member_digests=s,
                         declared_charged_fee_ticks=c["declared_charged_fee_ticks"]+(len(actions)+1)*100000))

def close(joint,batch_id):
    joint.verify_local()
    if joint.control["phase"]!="CLEANED" or any(m.payload["phase"]!="TERMINAL" for m in joint.members.values()):
        raise Unsupported("close after all actual model stops")
    value=read_value(joint.control["value_json"])
    def update(c,s,r):
        total=c["declared_charged_fee_ticks"]+100000
        expected=value["setup_fee_ticks"]+sum(x["fee_rate_ticks"] for x in value["selected_plan"]["steps"])
        if total!=expected:raise Unsupported("same total economic charge, no fictitious decision ticket")
        return dict(c,phase="TERMINAL",declared_charged_fee_ticks=total)
    return joint.execute(batch_id,"close",(),update)
