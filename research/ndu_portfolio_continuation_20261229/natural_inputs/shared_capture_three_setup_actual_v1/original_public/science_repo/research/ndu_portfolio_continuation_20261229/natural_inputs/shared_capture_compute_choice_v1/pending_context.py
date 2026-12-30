"""Build the paid query from the actual storage-profile bridge, not a Boolean claim."""
from dataclasses import asdict
import hashlib
from shared_capture_copy_retained_v1.storage_bindings import source_generation
from shared_capture_copy_retained_v1.storage_bounds import prove_for_joint
from shared_capture_copy_retained_v1.scope_readback import assert_current_joint
from shared_capture_conditional_selector_v1.return_contract import features_from_past, digest, sha
from .choice_contract import AXES, PaidQuery, Unsupported

STORAGE_GENERATION = "6135511168817d5f630446a10be4e6fde63de65ca5442b741cbbe91fee7c4aca"

def _observed(joint, scope):
    actual = assert_current_joint(scope,joint).record()
    batch_id,tickets = joint.pending
    batch = joint.owner.inspect_batch(joint.frontier.run_id,batch_id)
    if batch["outcome"] != "pending" or batch["tickets"] != [asdict(t) for t in tickets]:
        raise Unsupported("the same complete currently pending batch")
    frontiers = dict(actual["local_frontiers"])
    for ticket in tickets:
        frontiers[ticket.frontier.process_id] = asdict(ticket.frontier)
    return actual,batch,frontiers

def build_paid_query(joint, planner, observe):
    if source_generation() != STORAGE_GENERATION:
        raise Unsupported("exact source-reviewed storage V2 dependency")
    decision = joint.members.get("decision")
    if (decision is None or getattr(decision.adapter,"planner",None) is not planner
            or getattr(decision.adapter,"planner_identity",None) != planner.identity):
        raise Unsupported("the future frozen paid member must own this exact planner")
    if (decision.adapter.capture_id != planner.capture_id
            or decision.adapter.past_sha256 != planner.past_sha256
            or decision.adapter.model_family_generation != planner.model_family_generation
            or joint.binding.objective_digest != planner.objective_digest
            or joint.control["original_decoder_family"] != planner.model_family_generation):
        raise Unsupported("actual registered task, capture, past and model family")
    # Includes actual producer/source/type metadata, full snapshots/outbox, and 180 prefixes.
    proof = prove_for_joint(joint)
    state,batch,frontiers = _observed(joint,proof["scope"])
    observe["past_read_attempts"] += 1
    raw = planner.past_provider()
    if type(raw) is not bytes or hashlib.sha256(raw).hexdigest() != planner.past_sha256:
        raise Unsupported("bound past bytes after real admission; never current future")
    features = features_from_past(raw)
    observe["past_read_returns"] += 1
    observe["past_read_bytes"] = len(raw)
    bound = state["binding_scope"]["bound"]
    query = PaidQuery(state["run_id"],planner.capture_id,planner.past_sha256,features,
        planner.model_family_generation,planner.objective_digest,digest(bound),digest(batch),
        digest(frontiers),tuple(state["remaining"][a] for a in AXES),
        state["used_operations_post_admit"],state["maximum_operations"],False)
    validate_paid_query(joint,query,proof)
    return query,proof

def validate_paid_query(joint, query, proof):
    if type(query) is not PaidQuery or proof.get("authority") != "DENY_ALL":
        raise Unsupported("actual query and recomputable storage observation")
    current = prove_for_joint(joint)
    if (current["scope"].encoded != proof["scope"].encoded
            or digest(current["table"]) != digest(proof["table"])
            or current["storage_proof_json"] != proof["storage_proof_json"]):
        raise Unsupported("recompute the full table and stored proof; no caller byte forecast")
    state,batch,frontiers = _observed(joint,current["scope"])
    if (query.run_id != state["run_id"] or query.objective_digest != state["objective_digest"]
            or query.binding_set_digest != digest(state["binding_scope"]["bound"])
            or query.admitted_batch_digest != digest(batch) or query.owner_anchor_digest != digest(frontiers)
            or query.remaining != tuple(state["remaining"][a] for a in AXES)
            or query.used_operations_post_admit != state["used_operations_post_admit"]
            or query.maximum_operations != state["maximum_operations"]):
        raise Unsupported("query does not match this actual owner/pending/frontier observation")
    table = proof["table"]
    if (table["scope_sha256"] != proof["scope"].identity()
            or len(table["plans"]) != 15 or sum(len(p["stages"]) for p in table["plans"]) != 180
            or table["all_prefixes_bound"] > state["maximum_retained_bytes"]):
        raise Unsupported("all actual stages, resources and stored proof bytes")
    return state
