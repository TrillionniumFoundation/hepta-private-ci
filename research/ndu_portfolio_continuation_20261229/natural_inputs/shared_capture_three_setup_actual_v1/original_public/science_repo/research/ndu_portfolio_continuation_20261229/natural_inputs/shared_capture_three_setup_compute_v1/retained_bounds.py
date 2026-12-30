"""All 15 x 12 prefixes under one observed three-member setup; no future caller bytes."""
from .three_contract import (MEMBERS,MAX_RETAINED,MAX_PROOF_BYTES,CONTROL_PROFILE,WIRE,
    Unsupported,all_plans,digest,canonical)
from .wire_contract import envelope,stage_envelopes
from .setup_scope import SetupScope,capture_joint,assert_current
from .identity import source_identity

def table(scope):
    if type(scope) is not SetupScope:raise Unsupported("new actual scope")
    s=scope.record()
    if (s["source_generation"]!=source_identity() or s["profile"]!=CONTROL_PROFILE or s["wire"]!=WIRE
            or s["used_operations_post_admit"]!=1 or s["outbox"]!=[]):
        raise Unsupported("this exact first setup profile")
    old={r["process_id"]:r["bytes"] for r in s["snapshots"]}
    if set(old)!=set(MEMBERS):raise Unsupported("all actual initial snapshots")
    controller=envelope("controller").serialized_bytes
    # No decision snapshot exists. Both complete strings are included in controller U=98304.
    rows=[]
    for plan in all_plans():
        stages=[dict(stage="pending-setup",retained_upper=sum(old.values())),
            dict(stage="committed-setup",retained_upper=controller+old["image"]+old["video"])]
        for step in stage_envelopes(plan["image_mode"],plan["video"]):
            final=step["stage"] in ("cleanup","close")
            image=step["image"].serialized_bytes if step["image_index"] or final else old["image"]
            video=step["video"].serialized_bytes if step["video_index"] or final else old["video"]
            outputs=(step["image_outputs"]*envelope("emission_image").serialized_bytes+
                     step["video_outputs"]*envelope("emission_video").serialized_bytes)
            stages.append(dict(stage=step["stage"],retained_upper=controller+image+video+outputs,
                snapshot_upper=controller+image+video,unacknowledged_emission_upper=outputs,
                image_tensor_bytes=step["image"].tensor_bytes,video_tensor_bytes=step["video"].tensor_bytes))
        maximum=max(r["retained_upper"] for r in stages)
        if maximum>s["maximum_retained_bytes"]:
            raise Unsupported("same actual retained budget cannot cover all prefixes")
        rows.append(dict(key=plan["key"],plan_sha256=digest(plan),stages=stages,
            maximum_retained_upper=maximum,physical_cost=plan["physical_cost"],
            owner_operations_total=1+plan["generation_owner_operations"]+
                plan["cleanup_owner_operations"]+plan["close_owner_operations"]))
    return dict(schema="hepta.copy-three-retained-bounds.v1",authority="DENY_ALL",
        source_generation=source_identity(),scope_sha256=scope.identity(),plans=rows,
        all_prefixes_bound=max(r["maximum_retained_upper"] for r in rows),
        maximum_retained_bytes=MAX_RETAINED,no_acknowledgement_credit=True,
        old_storage_v2_three_member_qualification=False)

def compact(scope,t):
    s=scope.record()
    r=dict(schema="hepta.copy-three-storage-proof.v1",authority="DENY_ALL",
        source_generation=source_identity(),scope_sha256=scope.identity(),full_table_sha256=digest(t),
        profile=CONTROL_PROFILE,wire=WIRE,owner_file=s["owner_file"],run_id=s["run_id"],
        batch_id=s["batch_id"],objective_digest=s["objective_digest"],
        binding_scope=s["binding_scope"],local_frontiers=s["local_frontiers"],tickets=s["tickets"],
        snapshots=s["snapshots"],outbox=s["outbox"],current_retained_bytes=s["current_retained_bytes"],
        maximum_retained_bytes=s["maximum_retained_bytes"],remaining=s["remaining"],
        used_operations_post_admit=1,maximum_operations=32,
        producer_observation_sha256=digest(s.get("producers")),
        plan_bounds=[{k:p[k] for k in ("key","plan_sha256","maximum_retained_upper")} for p in t["plans"]],
        all_prefixes_bound=t["all_prefixes_bound"],proof_is_not_an_owner_ticket=True)
    raw=canonical(r)
    if len(raw)>MAX_PROOF_BYTES:raise Unsupported("complete persisted proof, no off-ledger prerequisite")
    return raw.decode()

def prove(joint):
    s=capture_joint(joint);t=table(s);text=compact(s,t);assert_current(s,joint)
    return dict(authority="DENY_ALL",scope=s,table=t,storage_proof_json=text)
