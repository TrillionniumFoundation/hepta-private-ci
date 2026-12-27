"""Three real arms. No physical rollout, actor, innovation or C0 is executed."""
from hashlib import sha256
import math
import numpy as np
import anchored_prefix as anchor_api
import conditional_repair as route
import video_residual as residual
import natural400_media as media
from fresh_observed import observations
from range_recovered_words import embedding_words

MODES=("fixed_no_repair","fixed_repair","paid_router")
PROFILE="natural400.fresh-visible-video.actual-three-arms.v2"

def identity(row):
    h=sha256((PROFILE+":"+row["anchor"].identity+":"+row["mode"]).encode("ascii"))
    h.update(repr(tuple(sorted(row["decision"].items()))).encode("ascii"))
    for a in row["outputs"]:h.update(repr(a.shape).encode("ascii")+a.tobytes(order="C"))
    for raw in row["emitted"]["payloads"]:h.update(len(raw).to_bytes(8,"big")+raw)
    h.update(repr(tuple(sorted(row["fees"].items()))).encode("ascii"))
    return h.hexdigest()

def execute(anchor,mode,*,meter):
    anchor_api.validate_anchor(anchor)
    if mode not in MODES:raise ValueError("No actual Hepta compatibility arm in this profile")
    visible=None if mode=="fixed_no_repair" else meter.call("fresh_visible_geometry",residual.geometry,anchor.packet)
    decision=meter.call("fresh_fixed_decision",route.choose,visible,anchor.owner.identity,mode)
    if decision["physical_edge"]:raise ValueError("Actual physical edge prohibited")
    root=tuple(a[0] for a in anchor.composition.head_tape.outputs)
    video=root[3];steps=[]
    if decision["repair"]:
        for index in range(residual.BLOCKS):
            step=meter.call("fresh_video_block",residual.repair_block,visible,video,index)
            steps.append(step);video=step.video
        meter.call("fresh_video_complete",residual.validate_completed,visible,root[3],tuple(steps),video)
    outputs=root[:3]+(video,)
    emitted=meter.call("fresh_actual_compose",media.compose,anchor.packet,outputs)
    if decision["repair"]:meter.call("fresh_hard_video_check",residual.verify_hard_video,visible,tuple(steps),emitted)
    fee=meter.call("fresh_path_tariff",anchor_api._path_fee,anchor.packet,decision)
    row={"profile":PROFILE,"anchor":anchor,"mode":mode,"decision":decision,"geometry":visible,
         "outputs":outputs,"emitted":emitted,"fees":fee,"repair_steps":tuple(steps),
         "actual_physical_ticks":0,"actual_actor_calls":0,"actual_innovation_calls":0,
         "actual_c0_calls":0,"target_accesses":0}
    row["identity"]=identity(row)
    meter.snapshot("fresh_complete_generation",row)
    anchor_api.validate_anchor(anchor)
    if len(steps)!=(16 if decision["repair"] else 0):raise ValueError("Returned block count differs")
    return row

def ready(cohort):
    if type(cohort) is not tuple or len(cohort)!=16:raise ValueError("All sixteen prospective rows")
    result=[];seen=set()
    for arms in cohort:
        if type(arms) is not tuple or tuple(r["mode"] for r in arms)!=MODES:raise ValueError("Ordered three complete arms")
        key=arms[0]["anchor"].identity;packet=arms[0]["anchor"].packet.identity
        if packet in seen:raise ValueError("Distinct actual observed rows")
        seen.add(packet)
        for row in arms:
            anchor_api.validate_anchor(row["anchor"])
            if row["profile"]!=PROFILE or row["anchor"].identity!=key or row["identity"]!=identity(row):
                raise ValueError("Complete returned generation changed")
            if any(row[k]!=0 for k in ("actual_physical_ticks","actual_actor_calls","actual_innovation_calls","actual_c0_calls","target_accesses")):
                raise ValueError("Actual three-arm scope changed")
        selected=arms[1] if arms[2]["decision"]["repair"] else arms[0]
        if arms[2]["emitted"]["payloads"]!=selected["emitted"]["payloads"]:
            raise ValueError("Same decision must yield the same hard payload")
        result.append({"anchor":key,"observation":packet,"generation_identities":tuple(r["identity"] for r in arms)})
    return {"schema":"natural400.fresh-generation-ready.v2","rows":tuple(result),
            "actual_bundles":48,"actual_hard_payloads":192,"target_reads":0,
            "hepta_compatibility_executed":False}

def run(owner,observed_root,observed_manifest_raw,observed_manifest_sha,
        encoded_root,encoded_manifest_raw,encoded_manifest_sha,*,meter):
    owner.validate()
    if owner.identity!=route.EXPECTED_OWNER:raise ValueError("Original accepted-text owner words")
    obs,meta=observations(observed_root,observed_manifest_raw,observed_manifest_sha)
    vectors,encoded=embedding_words(encoded_root,encoded_manifest_raw,encoded_manifest_sha,observed_manifest_sha)
    results=[]
    for index,((raws,row),embedding) in enumerate(zip(obs,vectors)):
        # IDs are provenance only and are not arguments to the encoder or generator.
        for mode,item in enumerate(encoded["rows"][index]["modalities"]):
            if item["input_sha256"]!=sha256(raws[mode]).hexdigest():raise ValueError("Observed payload and encoder input differ")
        packet=meter.call("fresh_admit_observed",media.admit_packet,raws)
        anchor=anchor_api.make_anchor(owner,embedding,packet,meter=meter)
        results.append(tuple(execute(anchor,mode,meter=meter) for mode in MODES))
    complete=tuple(results);gate=ready(complete)
    meter.snapshot("fresh_all_generation_before_targets",{"cohort":complete,"gate":gate,
        "observed_manifest_sha256":observed_manifest_sha,"encoder_manifest_sha256":encoded_manifest_sha,
        "actual_shared_root_count":16,"actual_full_head_examples":64,
        "deployment_each_arm_requires_its_own_root_work":True})
    return complete,gate
