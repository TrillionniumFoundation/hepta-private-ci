"""The actual setup callback observes the one-ticket predecessor before any bank/native."""
from dataclasses import asdict
import hashlib
import time
from shared_capture_conditional_selector_v1.return_contract import features_from_past,digest
from .three_contract import SetupQuery,AXES,FIXED_SETUP_TICKS,Unsupported
from .retained_bounds import prove
from .setup_scope import assert_current
from .identity import source_identity

def _anchor(joint,scope):
    state=assert_current(scope,joint).record()
    batch,tickets=joint.pending
    actual=joint.owner.inspect_batch(joint.frontier.run_id,batch)
    if actual["outcome"]!="pending" or actual["tickets"]!=[asdict(t) for t in tickets]:
        raise Unsupported("the same live whole setup")
    frontiers=dict(state["local_frontiers"])
    frontiers["controller"]=asdict(tickets[0].frontier)
    return state,actual,frontiers

def build(joint,planner,record):
    if (getattr(joint,"setup_planner",None) is not planner
            or joint.control["planner_identity"]!=planner.identity
            or joint.control["policy"]!=planner.policy
            or joint.control["source_generation"]!=source_identity()
            or joint.binding.objective_digest!=planner.objective_digest
            or joint.control["original_decoder_family"]!=planner.model_family_generation):
        raise Unsupported("exact one attached paid setup computation action")
    start=time.perf_counter_ns()
    storage=prove(joint)
    record["scope_validation_blocks_completed"]+=1;record["completed_scope_block_host_ns"]+=time.perf_counter_ns()-start
    state,batch,frontiers=_anchor(joint,storage["scope"])
    record.update(setup_owner_operation_already_reserved=1,flat_setup_fee_incurred_ticks=FIXED_SETUP_TICKS)
    record["past_read_attempts"]+=1;start=time.perf_counter_ns()
    raw=planner.past_provider()
    if type(raw) is not bytes or len(raw)!=12288 or hashlib.sha256(raw).hexdigest()!=planner.past_sha256:
        raise Unsupported("the exact bound current past, after real admission")
    features=features_from_past(raw)
    record["past_read_returns"]+=1;record["past_read_bytes"]=len(raw)
    record["past_host_ns"]+=time.perf_counter_ns()-start
    query=SetupQuery(state["run_id"],planner.capture_id,planner.past_sha256,features,
        planner.model_family_generation,planner.objective_digest,digest(state["binding_scope"]["bound"]),
        digest(batch),digest(frontiers),storage["scope"].identity(),
        tuple(state["remaining"][a] for a in AXES),1,32,False)
    validate(joint,query,storage,record)
    return query,storage

def validate(joint,query,storage,record):
    start=time.perf_counter_ns()
    if type(query) is not SetupQuery:raise Unsupported("distinct three-member query")
    current=prove(joint)
    if (current["scope"].encoded!=storage["scope"].encoded
            or digest(current["table"])!=digest(storage["table"])
            or current["storage_proof_json"]!=storage["storage_proof_json"]):
        raise Unsupported("recomputed full current scope, all180 prefixes and persisted proof")
    state,batch,frontiers=_anchor(joint,current["scope"])
    if (query.run_id!=state["run_id"] or query.objective_digest!=state["objective_digest"]
            or query.binding_set_digest!=digest(state["binding_scope"]["bound"])
            or query.admitted_batch_digest!=digest(batch) or query.owner_anchor_digest!=digest(frontiers)
            or query.storage_scope_digest!=current["scope"].identity()
            or query.remaining!=tuple(state["remaining"][a] for a in AXES)
            or state["used_operations_post_admit"]!=1):
        raise Unsupported("same real owner and admission; stale epoch is not a new plan")
    if len(current["table"]["plans"])!=15 or sum(len(p["stages"]) for p in current["table"]["plans"])!=180:
        raise Unsupported("complete retained proof scope")
    record["scope_validation_blocks_completed"]+=1;record["completed_scope_block_host_ns"]+=time.perf_counter_ns()-start
    return state
