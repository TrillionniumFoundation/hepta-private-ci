"""Actual pending setup readback, separate from the four-member Storage V2 scope."""
from dataclasses import asdict,dataclass
import hashlib
import json
from durable_state_v1.budget_types import Cost,Frontier,Ticket
from shared_capture_copy_retained_v1.scope_readback import _owner_identity,_rows,_initial_payload
from .three_contract import MEMBERS,AXES,FULL_LIMITS,MAX_RETAINED,CONTROL_PROFILE,WIRE,Unsupported,canonical
from .identity import BindingScope,source_identity
from .typed_wire import decode_tree,tree_identity
from .value_state import validate_control

@dataclass(frozen=True)
class SetupScope:
    encoded:bytes
    def record(self):return json.loads(self.encoded)
    def identity(self):return hashlib.sha256(self.encoded).hexdigest()

def capture_pending(owner,run_id,batch_id,tickets,binding_scope,local_frontiers):
    if type(binding_scope) is not BindingScope:raise Unsupported("new three-member BindingScope")
    tickets=tuple(tickets)
    if (len(tickets)!=1 or type(tickets[0]) is not Ticket
            or tickets[0].frontier.process_id!="controller" or tickets[0].action!="setup"
            or tickets[0].cost!=Cost() or tickets[0].frontier.run_id!=run_id):
        raise Unsupported("one actual already-admitted setup ticket")
    if (type(local_frontiers) is not dict or set(local_frontiers)!=set(MEMBERS)
            or any(type(f) is not Frontier or f.run_id!=run_id or f.process_id!=k
                   for k,f in local_frontiers.items())):
        raise Unsupported("all three real predecessor frontiers")
    source=source_identity();before=_owner_identity(owner);bound=binding_scope.bound();ticket=tickets[0]
    with owner._connect() as db:
        db.execute("BEGIN");owner._pending_batch(db,batch_id,tickets)
        run=dict(owner._run(db,run_id))
        limits=db.execute("SELECT * FROM durable_limits WHERE run_id=?",(run_id,)).fetchone()
        if (limits is None or owner._coordinator(db,run_id)!="controller"
                or limits["maximum_bytes"]!=MAX_RETAINED or run["maximum_operations"]!=32
                or run["used_operations"]!=1 or run["objective"]!=bound["controller"].objective_digest
                or tuple(json.loads(run["initial"])[a] for a in AXES)!=FULL_LIMITS
                or tuple(json.loads(run["remaining"])[a] for a in AXES)!=FULL_LIMITS):
            raise Unsupported("fresh full-capacity three-member setup")
        processes=_rows(db,"processes",run_id,3);operations=_rows(db,"operations",run_id,1)
        if ({r["process_id"] for r in processes}!=set(MEMBERS) or len(operations)!=1
                or operations[0]["outcome"]!="pending" or operations[0]["process_id"]!="controller"
                or operations[0]["operation_id"]!=ticket.operation_id
                or json.loads(operations[0]["ticket"])!=asdict(ticket)):
            raise Unsupported("no previous computation, model action, failed attempt or hidden member")
        batches=[dict(r) for r in db.execute(
            "SELECT batch_id,tickets FROM joint_batches WHERE run_id=? AND outcome='pending'",(run_id,))]
        if len(batches)!=1 or batches[0]["batch_id"]!=batch_id:raise Unsupported("one whole pending setup")
        snapshots=[dict(r) for r in db.execute(
            "SELECT process_id,revision,state_digest,payload_digest,length(payload) AS bytes "
            "FROM snapshots WHERE run_id=? ORDER BY process_id",(run_id,))]
        outputs=[dict(r) for r in db.execute(
            "SELECT operation_id,process_id,emission_digest,acknowledged,length(emission) AS bytes "
            "FROM outbox WHERE run_id=? ORDER BY operation_id",(run_id,))]
        if len(snapshots)!=3 or {r["process_id"] for r in snapshots}!=set(MEMBERS) or outputs:
            raise Unsupported("all three initial snapshots and actual empty outbox before setup commit")
        if any(type(r["bytes"]) is not int or not 0<r["bytes"]<=MAX_RETAINED for r in snapshots):
            raise Unsupported("actual snapshot lengths before byte reads")
        retained=sum(r["bytes"] for r in snapshots)
        if retained!=limits["retained_bytes"] or not 0<=retained<=MAX_RETAINED:
            raise Unsupported("exact retained ledger, not logical output bytes")
        states={}
        for row in processes:
            key=row["process_id"];old=local_frontiers[key]
            current=ticket.frontier if key=="controller" else old
            status="pending" if key=="controller" else "active"
            if (row["epoch"],row["revision"],row["state_digest"],row["status"],json.loads(row["binding"]))!=(
                    current.epoch,current.revision,current.state_digest,status,asdict(bound[key])):
                raise Unsupported("complete current binding/epoch/revision/status")
            if key=="controller" and (current.epoch!=old.epoch or current.revision!=old.revision+1
                                      or current.state_digest!=old.state_digest):
                raise Unsupported("actual admitted predecessor")
            snap=next(r for r in snapshots if r["process_id"]==key)
            if (snap["revision"],snap["state_digest"])!=(old.revision,old.state_digest):
                raise Unsupported("the same committed snapshot")
            raw=db.execute("SELECT payload FROM snapshots WHERE run_id=? AND process_id=?",
                           (run_id,key)).fetchone()[0]
            if hashlib.sha256(raw).hexdigest()!=snap["payload_digest"]:raise Unsupported("payload SHA")
            value=decode_tree(raw)
            if tree_identity(value)!=old.state_digest:raise Unsupported("typed complete state digest")
            if key=="controller":
                validate_control(value)
                if (value["phase"]!="NEW" or value["objective_digest"]!=run["objective"]
                        or value["execution_generation"]!=bound["controller"].model_generation):
                    raise Unsupported("the same bound task and generation inside first setup")
            else:_initial_payload(key,value)
            states[key]=dict(phase=value["phase"],action_index=value.get("action_index"),
                state_digest=old.state_digest,wire_bytes=len(raw))
        db.execute("COMMIT")
    if before!=_owner_identity(owner) or source_identity()!=source:
        raise Unsupported("owner file or source changed during observation")
    return SetupScope(canonical(dict(schema="hepta.copy-three-setup-scope.v1",authority="DENY_ALL",
        observation_kind="owner-and-new-wire-only",profile=CONTROL_PROFILE,wire=WIRE,
        source_generation=source,owner_file=before,run_id=run_id,batch_id=batch_id,
        objective_digest=run["objective"],binding_scope=binding_scope.as_record(),
        local_frontiers={k:asdict(local_frontiers[k]) for k in MEMBERS},
        tickets=[asdict(ticket)],snapshots=snapshots,outbox=outputs,member_states=states,
        current_retained_bytes=retained,maximum_retained_bytes=MAX_RETAINED,
        remaining=json.loads(run["remaining"]),used_operations_post_admit=1,maximum_operations=32,
        physical_database_size_is_not_retained_payload_bytes=True)))

def capture_joint(joint):
    from .three_bridge import JointForward
    from .producer_guard import observe_producers
    from state_codec import tree_digest
    if type(joint) is not JointForward or joint.failed or joint.pending is None:
        raise Unsupported("actual live three-member pending bridge")
    JointForward.check_storage_binding(joint.storage_binding,joint.binding,
        {k:m.binding for k,m in joint.members.items()})
    validate_control(joint.control);producers=observe_producers(joint)
    local={"controller":(joint.frontier,joint.control)}
    for key,m in joint.members.items():
        m.adapter.validate(m.payload);local[key]=(m.frontier,m.payload)
    if any(tree_digest(v)!=f.state_digest for f,v in local.values()):
        raise Unsupported("complete actual local payloads")
    batch,tickets=joint.pending
    state=capture_pending(joint.owner,joint.frontier.run_id,batch,tickets,joint.storage_binding,
        {k:f for k,(f,_) in local.items()}).record()
    if canonical(observe_producers(joint))!=canonical(producers):
        raise Unsupported("producer changed during real scope readback")
    state.update(observation_kind="owner-and-frozen-three-producers",producers=producers)
    return SetupScope(canonical(state))

def assert_current(scope,joint):
    if type(scope) is not SetupScope:raise Unsupported("new nominal scope, no Boolean proof")
    current=capture_joint(joint)
    if current.encoded!=scope.encoded:
        raise Unsupported("stale complete observation; epoch matters even at identical revision")
    return current
