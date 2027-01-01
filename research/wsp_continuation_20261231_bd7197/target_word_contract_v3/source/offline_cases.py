"""Finite offline tests over saved byte fixtures; no SDK, SQL or native calls."""
from __future__ import annotations
import json
import struct
from types import SimpleNamespace
import pocket_scorer3_bytes as P
import lower_to_existing_stage as L
from always_restore_flow import drive_once

IR_MUTATIONS = (
 "swapped_write_digests","fixed_digest_without_lf","owner_digest_with_lf",
 "bool_index","bool_old_word","bool_new_word","float_new_word",
 "negative_index","index_768","negative_word","word_2pow32",
 "quiet_nan","signaling_nan","positive_infinity","negative_infinity",
 "reverse_edits","duplicate_edit","missing_edit","wrong_finite_old_word",
 "bool_factor_span","bool_factor_shape","restore_false","production_true",
 "caller_numeric_pass_field","noncanonical_trailing_lf","duplicate_json_key",
 "json_nan_constant","wrong_candidate_digest","head_missing_field",
 "head_extra_field","head_wrong_artifact_sha","head_wrong_artifact_id",
 "head_wrong_artifact_uri","head_wrong_binding","head_stale_generation","head_stale_epoch")
COUNTER_MUTATIONS = ("bool_generation","bool_epoch","bool_byte_length",
                     "negative_generation","negative_epoch","generation_overflow")
PLAN_CASES = ("lookalike_plan_type","selected_non_A_byte","child_non_A_byte",
              "snapshot_changed","selected_truncated","bool_span",
              "bool_edit_tuple","wrong_parent_anchor")
WORD_CASES = ("positive_zero","negative_zero","min_positive_subnormal","max_finite",
              "quiet_nan","positive_infinity","negative_infinity")
FLOW_CASES = ("numeric_pass","numeric_fail","candidate_retention_fails",
 "numeric_before_start_fails","numeric_closed_fails","numeric_unknown_fails",
 "fact_identity_fails","stage_unknown","stage_rejected","staged_missing_head",
 "restore_unknown","restore_wrong_reply","container_restore_retention_fails",
 "postcommit_unknown","finally_note_fails","stage_intent_note_fails",
 "stage_nondict_reply","stage_unknown_status","stage_malformed_rejection")

def cp(x):
    return json.loads(L.owner_wire(x))

def demand(ok, code):
    if not ok:
        raise AssertionError(code)

def fresh_counts():
    return {"cases_started":0,"cases_completed":0,
      "original_FixedPlan_constructor_attempts":0,"original_FixedPlan_constructor_returns":0,
      "lowering_attempts":0,"lowering_returns":0,"expected_lowering_rejections":0,
      "expected_original_plan_rejections":0,
      "auxiliary_word_domain_cases":0,"control_flow_simulation_cases":0,
      "simulated_stage_method_calls":0,"simulated_restore_method_calls":0,
      "simulated_postcommit_method_calls":0,
      "in_memory_u32_stores":0,"in_memory_original_containers_restored":0,
      "in_memory_injected_failures":0,
      "actual_SDK_imports":0,"actual_native_calls":0,"actual_SQL_operations":0,
      "model_forwards":0,"gradients":0,"RNG_calls":0,"production_adoptions":0}

def construct(counts, **kw):
    counts["original_FixedPlan_constructor_attempts"] += 1
    plan=P.FixedPlan(**kw)
    counts["original_FixedPlan_constructor_returns"] += 1
    return plan

def load_fixtures(raws, counts):
    actual=json.loads(raws["TRANSACTIONS_RESULT.original.json"])
    result={}
    child=raws["CHILD.adapter.safetensors"]
    snapshot=raws["SNAPSHOT_MANIFEST.original.json"]
    for selection in ("DIRECT_RIDGE","BP_FIXED_BRIER"):
        row=next(x for x in actual["case_results"] if x["selection"]==selection)
        head=json.loads(raws[selection+".READY_HEAD.derived.json"])
        demand(L.owner_wire(head)==L.owner_wire(row["stage"]["parent"]),"HEAD_FROM_ORIGINAL_TYPED_PARENT")
        selected=raws[selection+".adapter.safetensors"]
        binding=cp(head["tensor_binding"])
        binding.pop("independent_admission_sha256")
        binding["numeric_contract_id"]=None
        binding["numeric_contract_sha256"]=None
        start,end=binding["a_span"]
        # Derived constructor input, NOT a recovered independently stored
        # binding_json file. Original full-container/snapshot hashes still bind.
        kw={"name":selection,"before_adapter":child,"selected_adapter":selected,
            "before_a":child[start:end],"selected_a":selected[start:end],
            "a_start":start,"a_end":end,
            "edits":tuple(tuple(x) for x in row["stage"]["edits"]),
            "snapshot_manifest_raw":snapshot,"binding_json":P.canonical(binding)}
        plan=construct(counts,**kw)
        result[selection]={"plan":plan,"kw":kw,"head":head,"record":row}
    return result

def base_ir(f):
    p,h=f["plan"],f["head"];edits=[list(x) for x in p.edits]
    return {"schema":L.IR_SCHEMA,"selection":p.name,
      "stage_key":"target-word-offline-fixture/"+p.name,
      "expected_head":cp(h),"factor":{"name":L.A_NAME,"dtype":"f32le",
        "shape":[1,768],"bytes":3072,"adapter_byte_span":[p.a_start,p.a_end]},
      "edits":edits,"candidate_a_sha256":L.digest(p.selected_a),
      "selected_adapter_sha256":P.SELECTED[p.name],
      "starting_child_adapter_sha256":P.CHILD_SHA,
      "fixed_plan_write_set_sha256":L.digest(L.owner_wire(edits)+b"\n"),
      "owner_write_set_sha256":L.digest(L.owner_wire(edits)),
      "numeric_contract_sha256":h["tensor_binding"]["numeric_contract_sha256"],
      "supplemental_numeric_evidence_sha256":"0"*64,
      "mode":"buffer","always_restore":True,"production_adoption_admitted":False}

def offline_apply_restore(plan, counts, inject):
    """Private host clone only; never a native patch or published candidate."""
    image=bytearray(plan.before_adapter)
    for index,old,new in plan.edits:
        demand(struct.unpack_from("<I",image,plan.a_start+4*index)[0]==old,
               "ALL_OLD_WORDS_CHECKED_BEFORE_ANY_HOST_STORE")
    try:
        for index,old,new in plan.edits:
            struct.pack_into("<I",image,plan.a_start+4*index,new)
            counts["in_memory_u32_stores"]+=1
        demand(bytes(image)==plan.selected_adapter,"EXACT_FULL_CONTAINER_AFTER_OFFLINE_STORES")
        if inject:
            counts["in_memory_injected_failures"]+=1
            raise RuntimeError("PLANNED_IN_MEMORY_POST_PATCH_FAILURE")
    except RuntimeError as exc:
        demand(inject and str(exc)=="PLANNED_IN_MEMORY_POST_PATCH_FAILURE",
               "ONLY_DECLARED_HOST_FAILURE")
    finally:
        for index,old,new in plan.edits:
            struct.pack_into("<I",image,plan.a_start+4*index,old)
            counts["in_memory_u32_stores"]+=1
        demand(bytes(image)==plan.before_adapter,"ALL_ORIGINAL_BYTES_RESTORED_IN_HOST_FINALLY")
        counts["in_memory_original_containers_restored"]+=1
    return {"host_memory_only":True,"native_patch":False,"all_container_bytes_restored":True,
            "injected_body_failure":inject,"restored_container_sha256":L.digest(bytes(image))}

def lower(counts, raw, plan, head, *, rejected=False):
    counts["lowering_attempts"]+=1
    try:
        v=L.lower_ir(raw,original_fixed_plan=plan,observed_ready_head=head)
    except L.IRRejected as exc:
        demand(rejected,"UNEXPECTED_LOWERING_REJECTION")
        counts["expected_lowering_rejections"]+=1
        return {"expected_rejection":True,"rejection_type":type(exc).__name__,"code":str(exc)}
    counts["lowering_returns"]+=1
    demand(not rejected,"INVALID_IR_WAS_ACCEPTED")
    s=v["binding_sidecar"];a=v["original_stage_arguments"]
    demand(s["numeric_evidence_verified_by_this_function"] is False
           and s["stage_or_native_called"] is False and s["always_restore"] is True
           and s["production_adoption_admitted"] is False,
           "LOWERING_MUST_NOT_ISSUE_AUTHORITY")
    demand(a["edits"]==[list(x) for x in plan.edits]
           and L.owner_wire(a["expected"])==L.owner_wire(head)
           and a["candidate_sha256"]==L.digest(plan.selected_a),"EXACT_LOWERED_ARGUMENTS")
    demand(s["owner_write_set_sha256"]!=s["fixed_plan_write_set_sha256"],
           "THE_TWO_ORIGINAL_ENCODINGS_MUST_REMAIN_DISTINCT")
    return {"expected_rejection":False,"owner_write_set_sha256":s["owner_write_set_sha256"],
      "fixed_plan_write_set_sha256":s["fixed_plan_write_set_sha256"],
      "numeric_evidence_verified":False,"stage_or_native_called":False}

def mutate_ir(name, ir):
    x=cp(ir);e=x["edits"]
    if name=="swapped_write_digests":
        x["owner_write_set_sha256"],x["fixed_plan_write_set_sha256"]=x["fixed_plan_write_set_sha256"],x["owner_write_set_sha256"]
    elif name=="fixed_digest_without_lf":x["fixed_plan_write_set_sha256"]=x["owner_write_set_sha256"]
    elif name=="owner_digest_with_lf":x["owner_write_set_sha256"]=x["fixed_plan_write_set_sha256"]
    elif name=="bool_index":e[0][0]=False
    elif name=="bool_old_word":e[0][1]=True
    elif name=="bool_new_word":e[0][2]=True
    elif name=="float_new_word":e[0][2]=float(e[0][2])
    elif name=="negative_index":e[0][0]=-1
    elif name=="index_768":e[0][0]=768
    elif name=="negative_word":e[0][2]=-1
    elif name=="word_2pow32":e[0][2]=1<<32
    elif name=="quiet_nan":e[0][2]=0x7fc00000
    elif name=="signaling_nan":e[0][2]=0x7f800001
    elif name=="positive_infinity":e[0][2]=0x7f800000
    elif name=="negative_infinity":e[0][2]=0xff800000
    elif name=="reverse_edits":e.reverse()
    elif name=="duplicate_edit":e.insert(0,e[0][:])
    elif name=="missing_edit":e.pop()
    elif name=="wrong_finite_old_word":e[0][1]^=1
    elif name=="bool_factor_span":x["factor"]["adapter_byte_span"][0]=True
    elif name=="bool_factor_shape":x["factor"]["shape"][0]=True
    elif name=="restore_false":x["always_restore"]=False
    elif name=="production_true":x["production_adoption_admitted"]=True
    elif name=="caller_numeric_pass_field":x["caller_numeric_pass"]=True
    elif name=="noncanonical_trailing_lf":return L.owner_wire(x)+b"\n"
    elif name=="duplicate_json_key":return L.owner_wire(x)[:-1]+b',"mode":"buffer"}'
    elif name=="json_nan_constant":return L.owner_wire(x)[:-1]+b',"bad":NaN}'
    elif name=="wrong_candidate_digest":x["candidate_a_sha256"]="0"*64
    elif name=="head_missing_field":x["expected_head"].pop("pending_stage")
    elif name=="head_extra_field":x["expected_head"]["caller_extra"]=0
    elif name=="head_wrong_artifact_sha":x["expected_head"]["artifact"]["sha256"]="0"*64
    elif name=="head_wrong_artifact_id":x["expected_head"]["artifact"]["id"]+=".stale"
    elif name=="head_wrong_artifact_uri":x["expected_head"]["artifact"]["uri"]+=".stale"
    elif name=="head_wrong_binding":x["expected_head"]["tensor_binding"]["page_words"]=769
    elif name=="head_stale_generation":x["expected_head"]["generation"]+=1
    elif name=="head_stale_epoch":x["expected_head"]["epoch"]+=1
    else:raise AssertionError("UNKNOWN_STATIC_IR_CASE")
    return L.owner_wire(x)

def mutate_counter(name, head):
    h=cp(head)
    changes={"bool_generation":("generation",False),"bool_epoch":("epoch",False),
      "bool_byte_length":("byte_length",True),"negative_generation":("generation",-1),
      "negative_epoch":("epoch",-1),"generation_overflow":("generation",1<<63)}
    k,v=changes[name];h[k]=v
    return h

def plan_case(name, f, counts):
    p=f["plan"];kw=dict(f["kw"]);ir=base_ir(f)
    if name=="lookalike_plan_type":
        fake=SimpleNamespace(**{k:getattr(p,k) for k in kw},binding=p.binding)
        return lower(counts,L.owner_wire(ir),fake,f["head"],rejected=True)
    if name=="selected_non_A_byte":
        b=bytearray(kw["selected_adapter"]);b[-1]^=1;kw["selected_adapter"]=bytes(b)
    elif name=="child_non_A_byte":
        b=bytearray(kw["before_adapter"]);b[-1]^=1;kw["before_adapter"]=bytes(b)
    elif name=="snapshot_changed":kw["snapshot_manifest_raw"]+=b" "
    elif name=="selected_truncated":kw["selected_adapter"]=kw["selected_adapter"][:-1]
    elif name=="bool_span":kw["a_start"]=True
    elif name=="bool_edit_tuple":
        v=list(kw["edits"]);demand(v[0][0]==0,"ORIGINAL_FIRST_EDIT_IS_ZERO")
        v[0]=(False,v[0][1],v[0][2]);kw["edits"]=tuple(v)
    elif name=="wrong_parent_anchor":
        v=json.loads(kw["binding_json"]);v["parent_effective_anchors"]["scorer.3"]["sha256"]="0"*64
        kw["binding_json"]=P.canonical(v)
    else:raise AssertionError("UNKNOWN_STATIC_PLAN_CASE")
    try:q=construct(counts,**kw)
    except P.BindingError as exc:
        demand(name!="bool_edit_tuple","BOOL_PLAN_FIXTURE_CONSTRUCTOR_CHANGED")
        counts["expected_original_plan_rejections"]+=1
        return {"expected_rejection":True,"rejection_type":type(exc).__name__,"code":str(exc)}
    demand(name=="bool_edit_tuple","CORRUPTED_ORIGINAL_PLAN_ACCEPTED")
    # Original tuple equality regards False==0. Strict integer-wire equality
    # in lowering rejects this direct-constructor case without changing owner.
    return lower(counts,L.owner_wire(ir),q,f["head"],rejected=True)

class SimulatedPorts:
    """Deterministic control-flow double; saved reply objects, no real owner."""
    def __init__(self, name, f, counts):
        self.name,self.f,self.counts=name,f,counts
        self.closed=True;self.events=[]
    def note(self,event):
        self.events.append(event)
        if self.name=="finally_note_fails" and event=="FINALLY_ENTERED":
            raise RuntimeError("SIMULATED_FINALLY_NOTE_FAILURE")
        if self.name=="stage_intent_note_fails" and event=="STAGE_CALL_INTENT":
            raise RuntimeError("SIMULATED_PRE_STAGE_NOTE_FAILURE")
    def stage(self):
        self.counts["simulated_stage_method_calls"]+=1
        if self.name=="stage_unknown":raise RuntimeError("SIMULATED_STAGE_RETURN_UNKNOWN")
        if self.name=="stage_rejected":return {"status":"rejected"}
        if self.name=="stage_nondict_reply":return ["staged"]
        if self.name=="stage_unknown_status":return {"status":"unrecognized_stage_result"}
        if self.name=="stage_malformed_rejection":
            return {"status":"rejected","code":False,"message":[],"head":None}
        q=cp(self.f["record"]["stage"])
        if self.name=="staged_missing_head":q["head"]=None
        return q
    def validate_stage(self,q):
        demand(q["status"]=="staged","SAVED_STAGE_REPLY")
    def retain_and_check_candidate(self,head):
        if self.name=="candidate_retention_fails":raise RuntimeError("SIMULATED_RETENTION_FAILURE")
        return self.f["plan"].selected_adapter
    def numeric_fact(self,head,raw):
        if self.name=="numeric_unknown_fails":
            self.closed=False;raise RuntimeError("SIMULATED_NUMERIC_TERMINATION_UNKNOWN")
        if self.name in ("numeric_before_start_fails","numeric_closed_fails"):
            raise RuntimeError("SIMULATED_KNOWN_CLOSED_NUMERIC_FAILURE")
        return {"numeric_fact_is_acceptance_authority":False,
                "numeric_pass":self.name!="numeric_fail","simulated":True}
    def validate_fact_identity(self,head,raw,fact):
        if self.name=="fact_identity_fails":raise RuntimeError("SIMULATED_BAD_FACT_IDENTITY")
        demand(fact["numeric_fact_is_acceptance_authority"] is False,"NO_MOCK_ACCEPTANCE_AUTHORITY")
    def numeric_scope_closed_for_restore(self):
        return self.closed
    def always_restore(self,head):
        self.counts["simulated_restore_method_calls"]+=1
        if self.name=="restore_unknown":raise RuntimeError("SIMULATED_RESTORE_RETURN_UNKNOWN")
        q=cp(self.f["record"]["decision"])
        if self.name=="restore_wrong_reply":q["status"]="quality_accepted"
        return q
    def retain_and_check_restoration(self,q):
        if self.name=="container_restore_retention_fails":raise RuntimeError("SIMULATED_CONTAINER_RECEIPT_FAILURE")
        demand(q["complete_parent_restored"] is True,"SAVED_RESTORE_REPLY")
    def observe_original_commit(self):
        self.counts["simulated_postcommit_method_calls"]+=1
        if self.name=="postcommit_unknown":raise RuntimeError("SIMULATED_POSTCOMMIT_RETURN_UNKNOWN")
        return self.f["record"]["terminal_observation"]

def flow_case(name, f, counts):
    counts["control_flow_simulation_cases"]+=1;ports=SimulatedPorts(name,f,counts)
    q=drive_once(ports)
    demand(q["finally_entered"] is True,"FINALLY_MUST_RUN")
    demand(q["positive_acceptance_calls"]==q["production_adoption_count"]==0,"NO_POSITIVE_BRANCH")
    no_restore={"numeric_unknown_fails","stage_unknown","stage_rejected",
                "staged_missing_head","stage_intent_note_fails",
                "stage_nondict_reply","stage_unknown_status","stage_malformed_rejection"}
    demand(q["restore_attempts"]==(0 if name in no_restore else 1),"EXPECTED_RESTORE_ATTEMPTS")
    demand(q["pass"]==(name in ("numeric_pass","numeric_fail")),"EXPECTED_FLOW_PASS")
    unknown={"numeric_unknown_fails","stage_unknown","stage_rejected",
      "stage_nondict_reply","stage_unknown_status","stage_malformed_rejection","staged_missing_head",
      "restore_unknown","restore_wrong_reply","container_restore_retention_fails","postcommit_unknown"}
    demand(q["unknown_preserved"]==(name in unknown),"UNKNOWN_MUST_NOT_BE_PROMOTED")
    demand(q["stage_rejection_independently_closed"] is False,
           "NO_REJECTION_CLOSURE_AUTHORITY_IN_THIS_COMPONENT")
    if name in ("stage_rejected","stage_nondict_reply","stage_unknown_status",
                "stage_malformed_rejection"):
        demand(q["stage_attempted"] and q["stage_returned"]
          and not q["stage_completed"] and q["restore_attempts"]==0
          and q["unknown_preserved"],"RETURNED_BUT_UNCONFIRMED_STAGE_IS_UNKNOWN")
    if name in ("numeric_pass","numeric_fail","finally_note_fails"):
        demand(q["complete_container_restore_confirmed"] and q["postcommit_observation_returned"],
               "RESTORE_DOES_NOT_DEPEND_ON_NUMERIC_PASS_OR_NOTE")
    return {"simulated_not_native":True,"flow":q,"event_names":ports.events}

def case_catalogue():
    out=[{"id":"VALID/"+n,"kind":"accept_exact_saved_plan"} for n in ("DIRECT_RIDGE","BP_FIXED_BRIER")]
    out += [{"id":"IR/"+n,"kind":"reject_mutated_ir"} for n in IR_MUTATIONS]
    out += [{"id":"COUNTER/"+n,"kind":"reject_counter_type_or_range"} for n in COUNTER_MUTATIONS]
    out += [{"id":"EPOCH/"+n,"kind":"synthetic_counter_boundary"}
            for n in ("last_two_increments_available","only_one_increment_available","no_increment_available")]
    out += [{"id":"GENERATION/"+n,"kind":"negative_only_signed_generation_boundary"}
            for n in ("maximum_signed_generation","maximum_generation_last_two_epochs")]
    out += [{"id":"IDENTITY/"+n,"kind":"identity_without_authority"}
            for n in ("alternate_evidence_sha","alternate_stage_key")]
    out += [{"id":"PLAN/"+n,"kind":"original_plan_or_lowering_rejection"} for n in PLAN_CASES]
    out += [{"id":"WORDS/"+n,"kind":"auxiliary_F32_bit_domain_not_a_candidate"} for n in WORD_CASES]
    out += [{"id":"FLOW/"+n,"kind":"simulated_saved_reply_control_flow"} for n in FLOW_CASES]
    return out

def run_all(raws, catalogue, counts, emit, due):
    demand(len(catalogue)==85 and catalogue==case_catalogue(),"EXACT_FROZEN_85_CASES")
    fixtures=load_fixtures(raws,counts);f=fixtures["DIRECT_RIDGE"]
    p,h=f["plan"],f["head"];ir=base_ir(f)
    for entry in catalogue:
        due();counts["cases_started"]+=1;kind,name=entry["id"].split("/",1)
        stores_before=counts["in_memory_u32_stores"]
        if kind=="VALID":
            v=fixtures[name]
            answer=lower(counts,L.owner_wire(base_ir(v)),v["plan"],v["head"])
            answer["host_only_word_reference"]=offline_apply_restore(v["plan"],counts,
                                                               name=="BP_FIXED_BRIER")
        elif kind=="IR":
            answer=lower(counts,mutate_ir(name,ir),p,h,rejected=True)
        elif kind=="COUNTER":
            hh=mutate_counter(name,h);xx=cp(ir);xx["expected_head"]=hh
            answer=lower(counts,L.owner_wire(xx),p,hh,rejected=True)
        elif kind=="EPOCH":
            value={"last_two_increments_available":(1<<64)-3,
                   "only_one_increment_available":(1<<64)-2,
                   "no_increment_available":(1<<64)-1}[name]
            hh=cp(h);hh["epoch"]=value;xx=cp(ir);xx["expected_head"]=hh
            answer=lower(counts,L.owner_wire(xx),p,hh,rejected=name!="last_two_increments_available")
            answer["synthetic_counter_fixture_not_actual_owner_epoch"]=True
        elif kind=="GENERATION":
            hh=cp(h);hh["generation"]=(1<<63)-1
            if name=="maximum_generation_last_two_epochs":hh["epoch"]=(1<<64)-3
            xx=cp(ir);xx["expected_head"]=hh
            answer=lower(counts,L.owner_wire(xx),p,hh)
            answer.update(synthetic_counter_fixture_not_actual_owner_head=True,
              counter_contract={"stage_generation_delta":0,"stage_epoch_delta":1,
                "AlwaysRestore_generation_delta":0,"AlwaysRestore_epoch_delta":1,
                "positive_acceptance_generation_delta_if_separately_authorized":1,
                "positive_acceptance_is_available_in_this_controller":False},
              actual_SQL_counter_operations=0)
        elif kind=="IDENTITY":
            xx=cp(ir)
            if name=="alternate_evidence_sha":xx["supplemental_numeric_evidence_sha256"]="1"*64
            else:xx["stage_key"]+="/second-unexecuted-key"
            answer=lower(counts,L.owner_wire(xx),p,h)
        elif kind=="PLAN":answer=plan_case(name,f,counts)
        elif kind=="WORDS":
            counts["auxiliary_word_domain_cases"]+=1
            bits={"positive_zero":0,"negative_zero":0x80000000,
              "min_positive_subnormal":1,"max_finite":0x7f7fffff,
              "quiet_nan":0x7fc00000,"positive_infinity":0x7f800000,"negative_infinity":0xff800000}[name]
            raw=struct.pack("<I",bits)+p.before_a[4:]
            try:got=L.bounded_words(raw)
            except L.IRRejected as exc:
                demand(name in ("quiet_nan","positive_infinity","negative_infinity"),"UNEXPECTED_BIT_REJECTION")
                answer={"expected_rejection":True,"code":str(exc),"synthetic_domain_only":True}
            else:
                demand(name not in ("quiet_nan","positive_infinity","negative_infinity")
                       and got[0]==bits and struct.pack("<I",got[0])==raw[:4],"EXACT_FINITE_WORD_BITS")
                answer={"expected_rejection":False,"target_word_hex":f"{bits:08x}",
                        "synthetic_domain_only":True,"fixed_candidate_authorized":False}
        elif kind=="FLOW":answer=flow_case(name,f,counts)
        else:raise AssertionError("UNKNOWN_FROZEN_CASE")
        if kind!="VALID":
            demand(counts["in_memory_u32_stores"]==stores_before,
                   "NO_HOST_PARAMETER_STORE_FOR_REJECTED_OR_AUXILIARY_CASE")
            answer["host_parameter_store_count"]=0
        due()
        emit({"id":entry["id"],"kind":entry["kind"],"case_pass":True,"detail":answer})
        counts["cases_completed"]+=1
    demand(counts["cases_completed"]==85 and counts["lowering_attempts"]==53
      and counts["lowering_returns"]==7 and counts["expected_lowering_rejections"]==46
      and counts["original_FixedPlan_constructor_attempts"]==9
      and counts["original_FixedPlan_constructor_returns"]==3
      and counts["expected_original_plan_rejections"]==6
      and counts["auxiliary_word_domain_cases"]==7
      and counts["control_flow_simulation_cases"]==19
      and counts["simulated_stage_method_calls"]==18
      and counts["simulated_restore_method_calls"]==11
      and counts["simulated_postcommit_method_calls"]==8,"COMPLETE_FROZEN_ACCOUNTING")
    demand(counts["in_memory_u32_stores"]==3072
      and counts["in_memory_original_containers_restored"]==2
      and counts["in_memory_injected_failures"]==1,"OFFLINE_REFERENCE_RESTORE_COUNTS")
    return {"complete":True,"component_pass":True,"cases":85,"counts":dict(counts),
      "binding_scope":"original raw containers/snapshot + original typed saved heads",
      "head_fixture_representation":"explicit derived JSON serialization, not original wire transport",
      "actual_HIA_roundtrip_proved":False,"positive_adoption_authorized":False}
