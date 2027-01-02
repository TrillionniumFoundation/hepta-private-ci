"""Three fixed original parameter-owner transactions; production adoption zero."""
import json
import signal
import struct
import sys
from pathlib import Path
from qualification_common import need,wire,sha,COMPILER
from real_fields import NAMES,ENTRY,FIELDS
from parameter_clone import final_clone_check

SLOTS={"page":"pocket768-bd719729-isolated-sdk-v1/page",
       "transition":"pocket768-bd719729-isolated-sdk-v1/transition"}
ARTIFACT_SHA={"page":"f301cf5b182efa262f63e8a30513d2118cf68337eef6307b0ffe301c1e7d9e01",
             "transition":"5817a22c811fc477822d0093336386bcb41600e7f118a98880144316d1426816"}
SIGNALS={signal.SIGALRM,signal.SIGTERM,signal.SIGXCPU}

def acquire(b,service,slot,label):
    b.due(45)
    b.record({"event":"FRESH_LEASE_ACQUIRE_INTENT","label":label,"slot":slot})
    # A pending owner signal cannot lose a returned lease before registration.
    previous=signal.pthread_sigmask(signal.SIG_BLOCK,SIGNALS)
    try:
        b.lease_counts["acquire_attempts"]+=1
        lease=service.acquire_slot(slot)
        b.acquired.append({"service":service,"label":label,"lease":lease,"released":False,
                           "release_attempted":False,"release_api_entered":False,
                           "release_unknown":False,"release_state":"NOT_ATTEMPTED"})
        b.lease_counts["acquire_completed"]+=1
        if label=="guard":b.guard_lease=lease
        else:b.parameter_leases[label]=lease
    finally:signal.pthread_sigmask(signal.SIG_SETMASK,previous)
    b.record({"event":"FRESH_LEASE_ACQUIRE_RETURN","label":label,"lease":lease})
    return lease

def make_parameter_service(b):
    from hepta.hia_agent_service import HIAAgentService
    need(b.parameter_service is None and b.parameter_clone.is_dir() and b.parameter_before,
         "CLONE_BASELINE_BEFORE_PARAMETER_CONSTRUCTOR")
    b.parameter_counts["constructor_attempts"]+=1
    b.parameter_service=HIAAgentService.__new__(HIAAgentService)
    HIAAgentService.__init__(b.parameter_service,b.parameter_clone,artifact_roots=(b.artifact_root,))
    b.parameter_counts["constructor_completed"]+=1
    s=b.parameter_service
    need(s.identities==b.service.identities and s.profiles==b.service.profiles,
         "SAME_ORIGINAL_COMPILER_INSTALLATION_AND_PROFILES")
    need(all(getattr(s,n) is None for n in ("producer","hosted_scalar","typed_workspace",
         "complete_pipeline_source","scalar_call_execution","_slot_result","_candidate_budget","_slot_ledger")),
         "FORMAL_UNSELECTED_PARAMETER_SERVICE")
    s._reject_hosted_execution()
    need(not s._scalar_delivery() and not s._checked_execution(),"NO_PARAMETER_EXECUTION_BYPASS")
    q=b.parameter_qualification
    for label in ("page","transition"):
        subject=q["subjects"][label]
        need(subject["slot"]==SLOTS[label] and subject["qualified_artifact"]["sha256"]==ARTIFACT_SHA[label],
             "ORIGINAL_PARAMETER_SLOT_AND_CODE")
        old=subject["released_qualification_lease"]
        row=s.store.db.execute("SELECT active FROM leases WHERE id=?",(old["id"],)).fetchone()
        need(row is not None and row[0]==0,"OLD_QUALIFICATION_LEASE_NOT_REUSED")
        raw,_=s.store.get(subject["qualification_receipt"]);receipt=json.loads(raw)
        need(sha(raw)==subject["qualification_receipt"]["sha256"] and
             receipt["evaluation"]==subject["evaluation"] and receipt["release"]["released"] is True,
             "ORIGINAL_QUALIFICATION_RECEIPT")
        data,metadata,_=s._native(subject["qualified_artifact"])
        context=s._context(metadata["context"])
        need(sha(data)==ARTIFACT_SHA[label] and metadata["context"]==subject["context"] and
             metadata["output_kind"]=="shared" and
             type(context["budget"]["max_native_wall_ms"]) is int and
             0<context["budget"]["max_native_wall_ms"]<=10000 and
             int(context["budget"]["max_memory_bytes"])<=268435456,"FORMAL_RETAINED_NATIVE_LIMITS")
        lease=acquire(b,s,subject["slot"],label)
        need(lease["id"] not in {x["id"] for x in b.parameter_before["leases"]["rows"]} and
             lease["artifact"]==subject["qualified_artifact"] and lease["generation"]=="1",
             "FRESH_PARAMETER_LEASE_SAME_RETAINED_CODE")
    return s

def release_if_safe(b):
    need(sys.getprofile() is None,"RELEASE_WITHOUT_TARGET_PROFILE")
    known=(not b.release_blocked and not b.unknown and not b.active_frames and
           not any(r.get("release_attempted",False) and not r["released"] for r in b.acquired) and
           (b.lease_custody is None or b.lease_custody.quiescent()) and
           all(x["state"] in ("READY","RESTORED") for x in b.owner_states))
    if not known:
        b.release_blocked=True
        if not getattr(b,"recovery_record_attempted",False):
            b.recovery_record_attempted=True
            b.write_json("RECOVERY_REQUIRED.private.json",{
              "schema":"hepta.original379-real3.recovery-required.v1",
              "release_state":"UNKNOWN_OR_BLOCKED",
              "owners":b.owner_states,
              "leases":[{k:v for k,v in r.items() if k!="service"} for r in b.acquired],
              "native_custody":b.lease_custody.summary() if b.lease_custody else None,
              "automatic_retry":False,"release_not_claimed":True,
              "release_attempts_never_replayed":True,
              "unknown_effects_not_repaired_by_host_byte_copy":True})
            b.recovery_record_written=True
        return False
    for item in reversed(b.acquired):
        if item["released"]:continue
        if item.get("release_attempted",False):
            item["release_unknown"]=True;b.release_blocked=True
            return False
        b.due(2)
        previous=signal.pthread_sigmask(signal.SIG_BLOCK,SIGNALS)
        try:
            # Register before the durable intent and API entry. Even a failed
            # intent write is not retried by the worker's second finally.
            item["release_attempted"]=True
            item["release_state"]="ATTEMPT_REGISTERED"
            try:
                b.record({"event":"LEASE_RELEASE_INTENT","label":item["label"],
                          "lease":item["lease"],"attempt_registered":True,
                          "automatic_retry":False})
                item["release_api_entered"]=True
                b.lease_counts["release_attempts"]+=1
                result=item["service"].release_slot(item["lease"])
                item["released"]=(type(result) is dict and result.get("released") is True)
                item["release_unknown"]=not item["released"]
                item["release_state"]="RELEASED" if item["released"] else "UNKNOWN"
                b.release_blocked=b.release_blocked or item["release_unknown"]
                b.lease_counts["release_completed"]+=int(item["released"])
            except BaseException:
                item["release_unknown"]=True;item["release_state"]="UNKNOWN"
                b.release_blocked=True
                raise
        finally:signal.pthread_sigmask(signal.SIG_SETMASK,previous)
        b.record({"event":"LEASE_RELEASE_RETURN","label":item["label"],"result":result})
        need(item["released"],"ACTUAL_LEASE_RELEASE")
    return True

def one_field(b,name,backend,control):
    from native_owner_integration import NativeControlledPagedF32Owner
    from flat_field_owner import FixedFieldPlan,AlwaysRestoreIssuer
    plan=FixedFieldPlan(name,b.real["current"],b.real["candidates"][name],b.source_freeze["sha256"])
    issuer=AlwaysRestoreIssuer(plan);prefix="owner_"+name
    dbpath=b.out/prefix/"state.sqlite3";dbpath.parent.mkdir(mode=0o700)
    need(not dbpath.exists(),"NEW_FIELD_OWNER_DATABASE")
    state={"field":name,"state":"INITIALIZING","database":str(dbpath)}
    b.owner_states.append(state)
    owner=NativeControlledPagedF32Owner.__new__(NativeControlledPagedF32Owner);b.owners.append(owner)
    NativeControlledPagedF32Owner.__init__(owner,str(dbpath),backend,native_control=control,
                                         quality_issuer=issuer,recovery_issuer=None)
    current_ref=backend.put(plan.current,"real3-private-current-field",
                           {"plan":plan.binding,"production_applied":False})
    head=owner.initialize(current_ref,plan.tensor_binding())
    need(head["generation"]==head["epoch"]==0 and owner.read(head["artifact"])==plan.current,
         "ORIGINAL_OWNER_NEW_CURRENT_HEAD")
    state.update(state="READY",original_head=head,original_active_sha256=sha(plan.current))
    b.write_json(prefix+"/INITIAL_HEAD.private.json",head)
    policy=backend.put(issuer.policy_bytes(),"real3-engineering-rejection",{"plan":plan.binding})
    stage_key="original379-real3-bd719729-v2/"+name+"/stage"
    decision_key="original379-real3-bd719729-v2/"+name+"/always-restore"
    need(not owner.db.execute("SELECT 1 FROM operations WHERE request_key IN (?,?)",
                              (stage_key,decision_key)).fetchall(),"FRESH_KEYS_NO_REPLAY")
    staged=None;decision=None;post=None;guard=None;failure=None;restoration_error=None
    try:
        b.record({"event":"FIELD_STAGE_INTENT","field":name,"plan":plan.binding,
                  "stage_key":stage_key,"old_active_sha256":sha(plan.current)})
        state["state"]="STAGE_NOT_CONFIRMED"
        with b.lease_custody.operation(name,"stage"):
            staged=owner.stage(stage_key,head,b.parameter_leases["page"],plan.edits,
                               candidate_sha256=FIELDS[name],mode="buffer")
        need(staged.get("status")=="staged" and staged["active_parent_unchanged"] is True and
             staged["production_applied"] is False,"COMPLETE_ORIGINAL_STAGE")
        pending=owner.inspect()
        need(pending==staged["head"] and pending["epoch"]==1 and pending["generation"]==0 and
             owner.read(pending["artifact"])==plan.current,"CURRENT_STILL_ACTIVE_WHILE_STAGED")
        native_bytes=owner.read(staged["candidate_artifact"])
        need(native_bytes==plan.candidate,"COMPLETE_NATIVE_PAGE_MATCHES_FIXED_REAL_FIELD")
        state.update(state="STAGED",staged_head=pending,staged_candidate_sha256=sha(native_bytes))
        b.write_json(prefix+"/STAGE_RETURN.private.json",staged)
        b.write_bytes(prefix+"/ACTUAL_NATIVE_STAGED.f32le",native_bytes)
        # The candidate slice comes from the just-returned native page artifact.
        packet=b.real["packets"][name][:64]+native_bytes+b.real["packets"][name][448:]
        need(packet==b.real["packets"][name],"STAGED_PACKET_FULL_BYTE_IDENTITY")
        b.write_bytes(prefix+"/STAGED_GUARD_INPUT.raw",packet)
        b.record({"event":"STAGED_GUARD_INTENT","field":name,"packet_sha256":sha(packet)})
        with b.lease_custody.operation(name,"guard"):
            guard=b.service.invoke_lease(b.guard_lease,ENTRY,[
                {"bytes_hex":packet.hex()},{"byte_length":231296,"fill_byte":165}])
        b.write_json(prefix+"/GUARD_INVOCATION.private.json",guard)
        need(guard.get("termination_confirmed") is True and guard.get("status")=="returned" and
             guard.get("values")==[0] and type(guard["values"][0]) is int and
             guard.get("artifact")==b.guard_lease["artifact"] and
             guard.get("generation")==b.guard_lease["generation"],"REAL_NATIVE_GUARD_RETURN")
        buffers=guard.get("buffers")
        need(type(buffers) is list and len(buffers)==2 and
             [x["argument"] for x in buffers]==[0,1] and
             [x["kind"] for x in buffers]==["readbuf","mutbuf"],"FORMAL_GUARD_BUFFER_ARTIFACTS")
        observed=[b.service.store.get(x["artifact"])[0] for x in buffers]
        need(observed[0]==packet and observed[1]==b.real["outputs"][name],
             "COMPLETE_NATIVE_GUARD_PARITY_WITH_ORIGINAL_INTEGER_REFERENCE")
        b.write_bytes(prefix+"/ACTUAL_GUARD_OUTPUT.raw",observed[1])
        flags=struct.unpack_from("<16Q",observed[1])
        state["guard_math_pass"]=bool(flags[4])
        b.record({"event":"STAGED_GUARD_RETURN","field":name,"math_pass":bool(flags[4]),
                  "all379_output_bytes_equal":True,"backend_inference_proved":False})
    except BaseException as exc:
        failure={"type":type(exc).__name__,"message":str(exc)}
    finally:
        # A complete stage can outlive a failed post-stage observation/write.
        # Recover only its original durable reply through the public read-only
        # binding API; never infer completion from elapsed time or page bytes.
        if state["state"]=="STAGE_NOT_CONFIRMED" and b.lease_custody.quiescent():
            try:
                observed=owner.inspect()
                if (observed.get("state")=="quality_pending" and
                    observed.get("reservation") is None and
                    observed.get("pending_stage")==stage_key):
                    binding=owner.evidence_binding(decision_key,observed,policy)
                    need(binding["candidate"]["sha256"]==FIELDS[name] and
                         binding["parent"]["sha256"]==sha(plan.current) and
                         binding["tensor_binding"]==plan.tensor_binding() and
                         owner.read(binding["candidate"])==plan.candidate and
                         owner.read(observed["artifact"])==plan.current,
                         "SAVED_COMPLETE_STAGE_READONLY_RECOVERY_BINDING")
                    state.update(state="STAGED",staged_head=observed,
                                 recovered_from_original_complete_reply=True)
                elif (observed.get("state")=="ready" and observed.get("epoch")==0 and
                      observed.get("generation")==0 and observed.get("reservation") is None and
                      owner.read(observed["artifact"])==plan.current):
                    state["state"]="READY"
            except BaseException as exc:
                state["stage_readback_failure"]={"type":type(exc).__name__,"message":str(exc)}
        # Never repair an unknown transaction by writing host bytes. Only the
        # original owner/native inverse may restore a complete quiescent stage.
        if state["state"]=="STAGED" and b.lease_custody.quiescent():
            try:
                b.record({"event":"NEGATIVE_DECISION_INTENT","field":name,
                          "guard_error":failure,"quality_acceptance_authorized":False})
                with b.lease_custody.operation(name,"restore"):
                    decision=owner.decide(decision_key,state["staged_head"],policy)
                need(decision.get("status")=="quality_rejected_rolled_back" and
                     decision.get("complete_parent_restored") is True and
                     decision.get("production_applied") is False,"ORIGINAL_NATIVE_INVERSE_COMPLETE")
                restored=owner.read(decision["restored_artifact"])
                after=owner.inspect()
                need(restored==plan.current and owner.read(after["artifact"])==plan.current and
                     after["generation"]==0 and after["epoch"]==2 and after["state"]=="ready" and
                     after["reservation"] is None and after["candidate_artifact"] is None and
                     after["pending_stage"] is None and after["artifact"]==head["artifact"] and
                     after["tensor_binding"]==head["tensor_binding"] and after["byte_length"]==384,
                     "EXACT_ACTIVE_CURRENT_READBACK_AND_EPOCH")
                b.write_bytes(prefix+"/ACTUAL_NATIVE_RESTORED.f32le",restored)
                b.write_json(prefix+"/DECISION_RETURN.private.json",decision)
                with b.lease_custody.operation(name,"postcommit"):
                    post=owner.observe_control(decision_key)
                need(post["native_terminal_phase"]==6 and post["reply_or_head_modified"] is False and
                     owner.inspect()==after,"ORIGINAL_POST_COMMIT_NATIVE_ACK")
                state.update(state="RESTORED",final_head=after,active_sha256=sha(restored),
                             original_epoch_delta=2,original_generation_delta=0)
            except BaseException as exc:
                restoration_error={"type":type(exc).__name__,"message":str(exc)}
                state["state"]="RECOVERY_REQUIRED"
        elif state["state"]!="READY":
            state["state"]="RECOVERY_REQUIRED"
        b.write_json(prefix+"/TRANSACTION_TERMINAL.private.json",{
          "state":state,"failure":failure,"restoration_error":restoration_error,
          "decision":decision,"postcommit":post,"active_sha256_verified":state.get("active_sha256"),
          "original_current_sha256":sha(plan.current),"automatic_replay":False,
          "production_adoption":False,"guard_is_not_backend_or_quality_acceptance":True})
    need(failure is None and restoration_error is None and state["state"]=="RESTORED",
         "FIELD_TRANSACTION_FAILED_OR_REQUIRES_RECOVERY")
    return state

def run_transactions(b):
    from leased_backend import LeasedBackend
    from flat_field_owner import TransitionOnlyControl
    from hepta.hia_agent_runner import run_native_batch
    from hepta.hia_agent_store import stable_read
    from lease_custody import LeaseCustody
    for name in ("leased_backend","flat_field_owner","native_owner_integration",
                 "paged_owner","owner_metadata_v2","f32_page","word_patch"):
        mod=sys.modules.get(name);expected=str(b.source_root/"source"/(name+".py"))
        need(mod is not None and getattr(mod,"__file__",None)==expected and
             getattr(getattr(mod,"__spec__",None),"origin",None)==expected and
             expected in b.frozen,"EXACT_ORIGINAL_OWNER_MODULE_PATH_"+name)
        b.bytes(expected)
    need(sys.getprofile() is None and b.guard_lease is not None and
         not b.unknown and not b.active_frames,"QUALIFICATION_CLOSED_BEFORE_OWNER_CALLS")
    b.lease_custody=LeaseCustody(b,run_native_batch,stable_read)
    rows=[];failure=None;released=False;custody=None
    try:
        service=make_parameter_service(b)
        backend=LeasedBackend(service)
        need(type(backend) is LeasedBackend and backend.page_hook is None,"ORIGINAL_BACKEND")
        control=TransitionOnlyControl(backend,b.parameter_leases["transition"],
                   b.parameter_qualification["subjects"]["transition"]["qualification_receipt"])
        for name in NAMES:rows.append(one_field(b,name,backend,control))
        need(len(backend.log)==15 and all(r["native_calls"]==1 for r in backend.log),"FIFTEEN_PRIMITIVES")
        b.write_json("PARAMETER_BACKEND_LOG.private.json",backend.log)
        custody=b.lease_custody.finalized()
    except BaseException as exc:failure={"type":type(exc).__name__,"message":str(exc)}
    finally:
        sys.setprofile(None);released=release_if_safe(b)
        b.write_json("OWNER_SCOPE_END.private.json",{
          "schema":"hepta.original379-real3.owner-scope-end.v1",
          "failure":failure,"owners":b.owner_states,"released":released,
          "lease_counts":b.lease_counts,"parameter_counts":b.parameter_counts,
          "lease_custody":b.lease_custody.summary(),"production_parameter_adoptions":0,
          "production_code_adoptions":0,"native_positive_acceptance_calls":0,
          "original_live_store_modified":False})
    need(failure is None and released and len(rows)==3,"THREE_COMPLETE_RESTORED_FIELDS")
    need(b.lease_counts["acquire_attempts"]==b.lease_counts["acquire_completed"]==
         b.lease_counts["release_attempts"]==b.lease_counts["release_completed"]==3,"THREE_RELEASED_LEASES")
    clone=final_clone_check(b,[x["id"] for x in b.parameter_leases.values()])
    guard_status=b.service.inspect_slot(b.guard_slot)
    need(guard_status["in_flight_leases"]==0 and
         guard_status["active_artifact"]==b.guard_lease["artifact"] and
         guard_status["current"]=={"generation":"1","epoch":"1"},"PRIVATE_GUARD_SLOT_NO_LEASE")
    return {"transactions":rows,"lease_custody":b.lease_custody.summary(),
       "lease_custody_artifact":custody,"parameter_clone_after":clone,
       "guard_slot_after":guard_status,"actual_owner_native_calls":18,
       "actual_staged_guard_calls":3,"actual_parameter_page_calls":6,
       "actual_parameter_transition_calls":9,"leases_acquired_and_released":3,
       "always_restored_to_original_current":True,"production_adoption":False}
