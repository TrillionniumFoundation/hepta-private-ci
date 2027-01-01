"""Explicit future 027 HTP Notes consumer; original GPU module is unchanged.

Original literal parsing, typed children, edits, saved/reopened readback, exact
numeric fields and owner-event linkage are retained from the pinned consumer.
Only this module admits the HTP316 profile and new controller route.
"""
import json

import math

import re

import htp316_receipt_contract as c
import htp316_native_journal as native

PROFILE=c.PROFILE

PACKAGE=c.PACKAGE

RUNTIME=c.RUNTIME

WORKFLOW_SCHEMA="hepta.notally-write-workflow.v1"

PLAN_SCHEMA="hepta.notally-write-plan.v1"

CHILD_SCHEMA="hepta.notally-write-child.v1"

STEPS=(("click","create_note"),("type","title_value"),("type","body_value"),
       ("back","leave_created_editor"),("click","reopen_exact_title"))

ID=c.ID

UUID=c.UUID

MAX_FILES=c.MAX_FILES

MAX_RECORD_BYTES=4194304

need=c.need

integer=c.integer

exact_id=c.exact_id

digest=c.digest

sha=c.text_sha

_original=None

_spec=None

_journal_identity=None

def configure(original_notally_api,model_spec,journal_identity,installed_deployment):
    global _original,_spec,_journal_identity,_deployment
    need(_original is None and original_notally_api is not None and type(model_spec) is c.ModelSpec
         and callable(journal_identity),"CONFIGURED_ONCE_WITH_PINNED_INPUTS")
    for name in ("flat_proposal","original_literal_fields","hcsn_quoted_owner_literal_v1",
                 "require_record","same_json","same_scope","readback","validate_notally_edit","original_json_record"):
        helper=getattr(original_notally_api,name,None);need(callable(helper),"ORIGINAL_HELPER_"+name)
        globals()[name]=helper
    _deployment=c.deployment(installed_deployment)
    _original=original_notally_api;_spec=model_spec;_journal_identity=journal_identity

def applies(terminal,state=None):
    if type(terminal) is not dict or terminal.get("model_profile")!=PROFILE:return False
    if state is not None and not c.selected(state):return False
    work=terminal.get("notally_tool_workflow")
    return type(work) is dict and work.get("schema")==WORKFLOW_SCHEMA

def _scope(terminal,task):
    need(type(terminal) is dict and exact_id(task) and terminal.get("task_id")==task
         and terminal.get("model_profile")==PROFILE,"ORIGINAL_TASK_SCOPE")
    work=terminal.get("notally_tool_workflow");need(type(work) is dict and work.get("schema")==WORKFLOW_SCHEMA,"ORIGINAL_WORKFLOW_SCOPE")
    binding=work.get("binding")
    need(type(binding) is dict and binding.get("task_id")==task and binding.get("target_package")==PACKAGE
         and type(binding.get("target_user")) is int and binding["target_user"]==10
         and integer(binding.get("display_id")) and binding["display_id"]>1
         and exact_id(work.get("workflow_id")) and exact_id(binding.get("parent_model_run_id"))
         and digest(binding.get("owner_sha256")),"ORIGINAL_WORKFLOW_BINDING")
    cleanup=terminal.get("model_cleanup")
    need(type(cleanup) is dict and cleanup.get("task_id")==task and exact_id(cleanup.get("generation"))
         and cleanup["generation"]!=task,"ORIGINAL_MODEL_GENERATION")
    return work,binding,cleanup

def paths_for(terminal,task):
    work,binding,cleanup=_scope(terminal,task)
    base="files/general-app-v1/"+task+"/";mid=binding["parent_model_run_id"];wid=work["workflow_id"]
    paths=[base+"notally-plan-"+wid+".json",base+"notally-workflow-"+wid+".json",
           base+"hcsn-note-macro-"+mid+".json"]
    need(exact_id(binding.get("request_observation_id")),"PATH_ORIGINAL_CONTEXT")
    paths.append(base+"observation-"+binding["request_observation_id"]+".json")
    children=work.get("children");need(type(children) is list and len(children)<=5,"PATH_CHILD_BOUND")
    seen=set()
    for index,record in enumerate(children,1):
        need(type(record) is dict and all(type(record.get(k)) is dict for k in ("child","source","returned_receipt")),"PATH_CHILD")
        child,source,receipt=record["child"],record["source"],record["returned_receipt"]
        cid,oid,attempt=child.get("child_id"),source.get("observation_id"),receipt.get("attempt_id")
        need(exact_id(cid) and exact_id(oid) and c.uuid(attempt) and attempt not in seen
             and child.get("child_index")==index and child.get("workflow_id")==wid
             and child.get("parent_model_run_id")==mid and receipt.get("task_id")==task,"PATH_CHILD_IDENTITY")
        seen.add(attempt);paths.extend([base+"notally-child-"+cid+".claim.json",
          base+"observation-"+oid+".json",base+"attempt-"+attempt+".result.json"])
        if child.get("action")=="type":
            need(index in (2,3) and child.get("semantic_role")=={2:"title_value",3:"body_value"}[index]
                 and receipt.get("tool_workflow")==child,"PATH_ACTUAL_EDIT")
            paths.append(base+"edit-rpc-"+attempt+".json")
    policy=work.get("hcsn_policy");need(type(policy) is dict and policy.get("schema")==c.POLICY_SCHEMA,"PATH_NEW316_POLICY")
    events=policy.get("events");need(type(events) is list and len(events)<=c.MAX_CANDIDATES+6,"PATH_POLICY_EVENT_BOUND")
    for event in events:
        need(type(event) is dict,"PATH_EVENT_OBJECT")
        if event.get("kind")=="actual_leased_stem_numeric_candidate":oid=event.get("observation_id")
        elif event.get("kind")=="independent_effect_readback":
            frame=event.get("actual_observation");need(type(frame) is dict,"PATH_ACTUAL_EFFECT_FRAME");oid=frame.get("observation_id")
        elif event.get("kind")=="original_tool_internal_save_and_leave":oid=event.get("observation_id")
        else:raise ValueError("LEASED316_PROOF_PATH_UNKNOWN_EVENT_KIND")
        need(exact_id(oid),"PATH_REAL_OBSERVATION");paths.append(base+"observation-"+oid+".json")
    for row in (work.get("final_observation"),{"observation_id":terminal.get("last_observation_id")}):
        if row is not None:
            need(type(row) is dict and exact_id(row.get("observation_id")),"PATH_FINAL_OBSERVATION")
            paths.append(base+"observation-"+row["observation_id"]+".json")
    gpu="files/hcsn-model-runs-v1/"+cleanup["generation"]+"/"
    paths.extend([gpu+"LEASED-HTP-READY.json",gpu+"LEASED-HTP-CLEANUP.json",gpu+"HTP-RUNTIME-BINDING.json"])
    forwards=policy.get("actual_htp_model_forwards")
    need(integer(forwards) and 16<=forwards<=c.MAX_FORWARDS,"BOUNDED_HTP_JOURNAL_PLAN")
    paths.extend(gpu+name for name in native.expected_journal_names(forwards))
    paths=list(dict.fromkeys(paths));need(len(paths)<=MAX_FILES,"PATH_TOTAL_BOUND")
    return paths

def bind_paths(terminal,state):
    need(applies(terminal,state) and state.get("start_attempted") is True,"STARTED_ORIGINAL_WORKFLOW")
    task=state.get("general_task_id");work,binding,cleanup=_scope(terminal,task)
    need(binding["owner_sha256"]==state.get("instruction_sha256") and type(state.get("instruction")) is str
         and sha(state["instruction"])==binding["owner_sha256"],"ORIGINAL_OWNER_INSTRUCTION")
    cleanup_paths(terminal,state)
    paths=paths_for(terminal,task);state["leased_htp316_evidence_paths"]=paths
    return paths

def parse_record(raw,relative):
    limit=65536 if "/hcsn-model-runs-v1/" in relative else MAX_RECORD_BYTES
    return c.strict_json(raw,limit)

def _exact_record(data,path,expected_sha=None):
    need(_original is not None,"ORIGINAL_BYTE_READER_REQUIRED")
    value,wire,_=_original.original_json_record(data,path)
    # The raw record, its digest and parsed value must all identify the same bytes.
    need(type(wire) is str,"ORIGINAL_UTF8_WIRE")
    parsed=c.strict_json(wire.encode("utf-8","strict"))
    need(parsed==value and c.sha(wire.encode("utf-8","strict"))==data["files"][path]["sha256"],"STRICT_ORIGINAL_JSON_VALUE_AND_HASH")
    if expected_sha is not None:need(data["files"][path]["sha256"]==expected_sha,"ORIGINAL_FILE_HASH")
    return parsed

def _finite_owner(owner,proposal):
    parsed=hcsn_quoted_owner_literal_v1(owner)
    need(parsed is not None and proposal=={"tool":"write_note","title":parsed["title"],"content":parsed["content"]},"COMPLETE_FINITE_OWNER_LITERAL")

def _nodes(observed):
    nodes=observed.get("nodes");need(type(nodes) is list and len(nodes)<=4096,"ACTUAL_AX_NODE_BOUND")
    result={}
    for node in nodes:
        need(type(node) is dict and type(node.get("id")) is str and re.fullmatch(r"n[0-9]+",node["id"])
             and node["id"] not in result,"ACTUAL_UNIQUE_AX_NODE")
        result[node["id"]]=node
    return result

def _feature_input(observed,binding,role,phase,goal,completed,role_count,snapshot,task_started):
    need(integer(snapshot) and observed["finished_elapsed_ms"]<=snapshot
         <min(binding["original_work_deadline"],observed["finished_elapsed_ms"]+1500),"REAL_FEATURE_SNAPSHOT_TIME")
    need(integer(task_started) and 0<=task_started<=snapshot<binding["original_work_deadline"],"REAL_TASK_FEATURE_CLOCK")
    feature=[0.0]*32;feature[1]=1.0
    feature[4 if phase=="CREATE" else 5 if phase in ("TITLE","BODY") else 6 if phase=="REOPEN" else 7]=1.0
    head={"OBSERVE":20,"CREATE":21,"TITLE":22,"BODY":22,"REOPEN":21,"FINISH":23}[role]
    feature[13]=int(observed.get("back_node") is not None or observed.get("scoped_system_back_available") is True)
    feature[14:17]=[1.0]*3;feature[17]=int(role in ("TITLE","BODY"));feature[18]=int(goal);feature[19]=int(completed>0)
    feature[head]=1.0;feature[24]=.5 if role_count>1 else 0.0
    feature[25]=c.f32((5-completed)/5.0)
    feature[26]=c.f32((binding["original_work_deadline"]-snapshot)/(binding["original_work_deadline"]-task_started))
    feature[27]=0.0 if role in ("OBSERVE","FINISH") else c.f32(.2)
    feature[29]=feature[31]=1.0
    return feature

_CANDIDATE_FIELDS={"kind","task_id","owner_round_id","owner_candidate_id","feature_snapshot_elapsed_ms",
 "observation_id","graph_sha256","candidate_role","node_id","stem_sha256","phone_head_sha256","neutral_input32",
 "features71","phone_heads28","candidate_state_sha256","committed_parent_state_sha256","state_values","state_scalar",
 "score","selected_head_index","abstain_head_index","original_deadline_elapsed_ms","grants_input_authority",
 "same_parent_state_for_all_candidates","numeric_state_committed"}

_SELECTED_FIELDS={"selected","margin","minimum_score","minimum_margin"}

def validate_candidate_group(data,base,binding,rows,phase,completed,goal,task_started):
    need(type(rows) is list and 2<=len(rows)<=33 and all(type(row) is dict for row in rows),"BOUNDED_CANDIDATE_GROUP")
    oid=rows[0].get("observation_id");rid=rows[0].get("owner_round_id")
    need(exact_id(oid) and c.uuid(rid),"CANDIDATE_ORIGINAL_IDENTITIES")
    observed=_exact_record(data,base+"observation-"+oid+".json");same_scope(observed,binding,True)
    need(observed.get("observation_id")==oid and integer(observed.get("started_elapsed_ms"))
         and integer(observed.get("finished_elapsed_ms"))
         and observed["started_elapsed_ms"]<=observed["finished_elapsed_ms"],"CANDIDATE_ACTUAL_OBSERVATION")
    nodes=_nodes(observed)
    clicks,edits=observed.get("click_nodes"),observed.get("editable_nodes")
    need(type(clicks) is list and type(edits) is list and len(set(clicks))==len(clicks)
         and len(set(edits))==len(edits) and all(x in nodes for x in clicks+edits),"OBSERVED_ACTION_SETS")
    sem=observed.get("notes_semantics")
    c.equal_fields(sem,{"schema":"hepta.general-notes-semantics.v1","supported_installation":True,
       "owner_sha256":binding["owner_sha256"],"target_sha256":binding["target_sha256"],
       "graph_sha256":observed["graph_sha256"],"window_set_sha256":observed["window_set_sha256"],
       "raw_nodes_preserved":True,"mapping_is_business_success_proof":False},"OBSERVED_NOTE_SEMANTICS")
    role_count=len(rows)-1
    if phase=="FINISH":
        need(role_count==1 and observed.get("goal_verified") is True,"ORIGINAL_GOAL_FINISH_ONLY")
        expected_nodes=[None]
    else:
        bindings=sem.get("bindings");need(type(bindings) is list and len(bindings)<=4096,"NOTE_ROLE_BINDINGS")
        wanted={"CREATE":"create_note","TITLE":"title_value","BODY":"body_value","REOPEN":"reopen_exact_title"}[phase]
        offered=edits if phase in ("TITLE","BODY") else clicks
        expected_nodes=[x.get("node_id") for x in bindings if type(x) is dict and x.get("role")==wanted and x.get("node_id") in offered]
        need(len(expected_nodes)==role_count and len(set(expected_nodes))==role_count,"COMPLETE_REAL_ROLE_CANDIDATES")
    need([x.get("candidate_role") for x in rows]==[phase]*role_count+["OBSERVE"]
         and {x.get("node_id") for x in rows[:-1]}==set(expected_nodes),"ORIGINAL_CANDIDATE_ROLE_DOMAIN")
    selected=[];ids=set();scores=[];snapshot=rows[0].get("feature_snapshot_elapsed_ms");parent=rows[0].get("committed_parent_state_sha256")
    need(digest(parent),"COMMITTED_PARENT_HASH")
    for index,row in enumerate(rows):
        chosen=row.get("selected") is True
        need(set(row)==_CANDIDATE_FIELDS|(_SELECTED_FIELDS if chosen else set()),"EXACT_CANDIDATE_FIELDS")
        role=row["candidate_role"];head={"OBSERVE":20,"CREATE":21,"TITLE":22,"BODY":22,"REOPEN":21,"FINISH":23}[role]
        c.equal_fields(row,{"kind":"actual_leased_stem_numeric_candidate","task_id":binding["task_id"],
          "owner_round_id":rid,"feature_snapshot_elapsed_ms":snapshot,"observation_id":oid,"graph_sha256":observed["graph_sha256"],
          "stem_sha256":c.STEM_SHA,"phone_head_sha256":c.HEAD_SHA,"state_values":316,"state_scalar":"f64",
          "selected_head_index":head,"abstain_head_index":27,
          "original_deadline_elapsed_ms":min(binding["original_work_deadline"],observed["finished_elapsed_ms"]+1500),
          "grants_input_authority":False,"same_parent_state_for_all_candidates":True,"numeric_state_committed":False,
          "committed_parent_state_sha256":parent},"EXACT_ORIGINAL_CANDIDATE")
        cid=row.get("owner_candidate_id");need(c.uuid(cid) and cid not in ids and digest(row.get("candidate_state_sha256")),"DISTINCT_CANDIDATE_ID")
        ids.add(cid)
        expected=_feature_input(observed,binding,role,phase,goal,completed,role_count,snapshot,task_started)
        if role in ("OBSERVE","FINISH"):need(row.get("node_id") is None,"NO_FAKE_NODE")
        else:
            node=nodes.get(row.get("node_id"))
            need(node is not None and node.get("visible") is True and node.get("enabled") is True and node.get("password") is False,"SAFE_ORIGINAL_CANDIDATE_NODE")
            expected[8:13]=[1.0,1.0,int(node["id"] in edits),int(node["id"] in clicks),int(node.get("scrollable") is True)]
        need(c.vector(row["neutral_input32"],32,True)==expected and row["neutral_input32"][0]==0,"EXACT_REAL_NEUTRAL32")
        c.phone_readout(row["features71"],row["phone_heads28"],_spec)
        score=row["phone_heads28"][head]-row["phone_heads28"][27]
        need(c.finite(row.get("score")) and row["score"]==score,"EXACT_RAW_HEAD_SCORE")
        scores.append(score)
        if chosen:selected.append(index)
    need(len(selected)==1 and selected[0]<role_count,"ONE_REAL_SELECTED_ROLE")
    index=selected[0];winner=rows[index];best=scores[index];second=max(x for i,x in enumerate(scores) if i!=index)
    need(best>=.5 and best-second>=c.f32(.1) and winner["margin"]==best-second
         and winner["minimum_score"]==.5 and winner["minimum_margin"]==c.f32(.1),"ORIGINAL_SELECTION_SCORE_AND_MARGIN")
    return {"round_id":rid,"observation":observed,"rows":rows,"chosen":winner,"phase":phase,"completed":completed}

_FRAME_FIELDS=("observation_id","graph_sha256","window_set_sha256","window_id","task_id_android",
               "started_elapsed_ms","completed_elapsed_ms","home","editor","title_sha256","content_sha256")

_EFFECT_FIELDS={"kind","child_id","child_index","accepted_dispatch_sha256","actual_observation",
                "verified","numeric_state_committed","state_sha256"}

def validate_effect(data,base,binding,event,record,index,proposal):
    need(type(event) is dict and set(event)==_EFFECT_FIELDS,"EXACT_EFFECT_FIELDS")
    child,receipt=record["child"],record["returned_receipt"]
    c.equal_fields(event,{"kind":"independent_effect_readback","child_id":child["child_id"],"child_index":index,
      "accepted_dispatch_sha256":record["returned_receipt_sha256"],"verified":True,"numeric_state_committed":index!=4},"ORIGINAL_EFFECT_CHILD")
    need(digest(event.get("state_sha256")) and c.uuid(receipt.get("attempt_id"))
         and digest(record.get("returned_receipt_sha256")),"ORIGINAL_EFFECT_IDENTITIES")
    actual_receipt=_exact_record(data,base+"attempt-"+receipt["attempt_id"]+".result.json",record["returned_receipt_sha256"])
    need(same_json(receipt,actual_receipt) and receipt.get("accepted") is True
         and receipt.get("dispatch_attempted") is True and receipt.get("physical_input") is False
         and receipt.get("actor_kind")=="tool_workflow" and receipt.get("model_issued") is False
         and "error" not in receipt,"ORIGINAL_ACCEPTED_INPUT_BYTES")
    same_scope(receipt,binding)
    frame=event["actual_observation"]
    need(type(frame) is dict and set(frame)==set(_FRAME_FIELDS) and exact_id(frame.get("observation_id"))
         and frame["observation_id"] not in (child.get("source_observation_id"),receipt.get("fresh_observation_id"))
         and type(frame.get("home")) is bool and type(frame.get("editor")) is bool
         and digest(frame.get("title_sha256")) and digest(frame.get("content_sha256")),"INDEPENDENT_EFFECT_FRAME")
    observed=_exact_record(data,base+"observation-"+frame["observation_id"]+".json")
    same_scope(observed,binding,True)
    fields={"observation_id":frame["observation_id"],"graph_sha256":frame["graph_sha256"],
       "window_set_sha256":frame["window_set_sha256"],"window_id":frame["window_id"],
       "task_id_android":frame["task_id_android"],"started_elapsed_ms":frame["started_elapsed_ms"],
       "finished_elapsed_ms":frame["completed_elapsed_ms"]}
    c.equal_fields(observed,fields,"EFFECT_ORIGINAL_OBSERVATION_BYTES")
    need(integer(receipt.get("finished_elapsed_ms")) and integer(frame["started_elapsed_ms"])
         and integer(frame["completed_elapsed_ms"])
         and receipt["finished_elapsed_ms"]<=frame["started_elapsed_ms"]<=frame["completed_elapsed_ms"]
         <binding["original_work_deadline"],"INDEPENDENT_READ_AFTER_REAL_INPUT_RETURN")
    sem=observed.get("notes_semantics");need(type(sem) is dict,"ACTUAL_NOTE_EFFECT_SEMANTICS")
    c.equal_fields(sem,{"schema":"hepta.general-notes-semantics.v1","owner_sha256":binding["owner_sha256"],
      "target_sha256":binding["target_sha256"],"graph_sha256":frame["graph_sha256"],
      "window_set_sha256":frame["window_set_sha256"],"home":frame["home"],"editor":frame["editor"],
      "supported_installation":True,"raw_nodes_preserved":True},"INDEPENDENT_NOTE_EFFECT_BINDING")
    entry=sem.get("entry_text")
    need(type(entry) is dict and entry.get("raw_node_text_modified") is False,"ACTUAL_UNMODIFIED_EFFECT_TEXT")
    nodes=_nodes(observed)
    meanings=sem.get("bindings");need(type(meanings) is list,"ACTUAL_EFFECT_ROLES")
    for which,frame_key in (("title","title_sha256"),("body","content_sha256")):
        raw_text=entry.get("raw_"+which+"_text");text=entry.get("interpreted_"+which+"_text")
        hint=entry.get("raw_"+which+"_hint");empty=entry.get(which+"_hint_interpreted_as_empty")
        need(type(raw_text) is str and type(text) is str and type(hint) is str and type(empty) is bool
             and entry.get("raw_"+which+"_sha256")==sha(raw_text)
             and entry.get("interpreted_"+which+"_sha256")==sha(text)
             and frame[frame_key]==sha(text),"EFFECT_FRAME_MATCHES_ACTUAL_TEXT")
        if frame["editor"]:
            # A completed Notes goal intentionally offers no further action roles.
            # Readback still consumes the original visible editor nodes directly.
            resource=PACKAGE+":id/"+("EnterTitle" if which=="title" else "EnterBody")
            ids=[n["id"] for n in nodes.values() if n.get("resource")==resource
                 and n.get("class")=="android.widget.EditText" and n.get("visible") is True]
            need(len(ids)==1,"ONE_ACTUAL_EDITOR_FIELD")
            node=nodes[ids[0]]
            offered=[b.get("node_id") for b in meanings if type(b) is dict and b.get("role")==which+"_value"]
            need(not offered or offered==ids,"OPTIONAL_ACTION_ROLE_MATCHES_RAW_EDITOR")
            need(node.get("text")==raw_text and node.get("hint")==hint and node.get("editable") is True
                 and node.get("password") is False and node.get("visible") is True,"RAW_AX_EFFECT_FIELD")
            if empty:
                need(text=="" and raw_text==hint and node.get("showing_hint_text") is True,"ORIGINAL_HINT_EMPTY_MAPPING")
            else:need(text==raw_text,"EXACT_NONHINT_EDITOR_TEXT")
        else:need(text==raw_text=="" and empty is False,"HOME_HAS_NO_EDITOR_TEXT")
    progress=sem.get("progress");need(type(progress) is dict and progress.get("owner_sha256")==binding["owner_sha256"],"ORIGINAL_NOTE_PROGRESS")
    need(progress.get("create_accepted") is True and progress.get("blank_editor_observed") is True,"ORIGINAL_CREATED_BLANK_NOTE")
    if index==4:
        need(frame["home"] is True and frame["editor"] is False and progress.get("leave_editor_accepted") is True,"ORIGINAL_SAVE_AND_LEAVE_READBACK")
    else:
        need(frame["home"] is False and frame["editor"] is True,"ACTUAL_EDITOR_EFFECT")
        expected_title="" if index==1 else proposal["title"]
        expected_body="" if index in (1,2) else proposal["content"]
        need(frame["title_sha256"]==sha(expected_title) and frame["content_sha256"]==sha(expected_body),"EXACT_EFFECT_TEXT")
    if index>=2:
        need(progress.get("title_type_accepted") is True and progress.get("title_observed_in_editor") is True,"ORIGINAL_TITLE_EFFECT")
    if index>=3:need(progress.get("body_type_accepted") is True,"ORIGINAL_BODY_EFFECT")
    if index==5:
        need(progress.get("reopen_exact_title_accepted") is True and observed.get("goal_verified") is True,"ACTUAL_REOPEN_GOAL")
        readback(observed.get("goal_proof"),binding,proposal,None)
    # Frame.evidence() has this fixed order and only ASCII IDs, hashes, ints and bools.
    frame_wire=json.dumps({k:frame[k] for k in _FRAME_FIELDS},ensure_ascii=False,separators=(",",":"),allow_nan=False)
    receipt_sha=sha(binding["task_id"]+"\n"+receipt["attempt_id"]+"\n"+child["child_id"]+"\n"+frame_wire)
    return {"event":event,"frame":frame,"receipt":receipt,"receipt_sha256":receipt_sha,"child":child,"observed":observed}

_TRACE_FIELDS={"schema","state_abi","task_id","owner_sha256","model_run_id","background_generation","display_id",
 "target_package","task_started_elapsed_ms","original_task_deadline_elapsed_ms","owner_thread_id","core_id",
 "model_id","phone_head_id","runtime_profile","state_sha256","state_values","state_scalar","round_count",
 "actual_gpu_forward_calls","effect_commits","state_revision","state_cursor","receipt_fact","receipt_cursor",
 "retired","events","serializes_actual_owner_events","serialized_record_grants_authority","physical_input_authority"}

_TRACE_FIELDS |= {"actual_htp_model_forwards","native_hardware_counts_inferred_from_model_forwards"}

_TRACE_EVENT_FIELDS={"sequence","kind","round_id","candidate_id","parent_state_sha256","state_sha256",
 "state_revision","state_cursor","elapsed_ms","fact","attempt_id","receipt_sha256"}

def validate_owner_trace(trace,groups,effects,binding,model_run,ids,thread,ready):
    need(type(trace) is dict and set(trace)==_TRACE_FIELDS,"EXACT_OWNED_TRACE_FIELDS")
    count=sum(len(group["rows"]) for group in groups)
    c.equal_fields(trace,{"schema":c.TRACE_SCHEMA,"state_abi":c.STATE_ABI,"task_id":binding["task_id"],
      "owner_sha256":binding["owner_sha256"],"model_run_id":model_run,"background_generation":binding["generation"],
      "display_id":binding["display_id"],"target_package":PACKAGE,
      "original_task_deadline_elapsed_ms":binding["original_work_deadline"],"owner_thread_id":thread,
      "core_id":ids["core_id"],"model_id":ids["model_id"],"phone_head_id":ids["phone_head_id"],
      "runtime_profile":ready["runtime_profile"],"state_values":316,"state_scalar":"f64",
      "round_count":6,"actual_gpu_forward_calls":0,"actual_htp_model_forwards":count+4,
      "native_hardware_counts_inferred_from_model_forwards":False,"effect_commits":4,"state_revision":4,"state_cursor":8,
      "receipt_fact":1,"receipt_cursor":7,"retired":True,"serializes_actual_owner_events":True,
      "serialized_record_grants_authority":False,"physical_input_authority":False},"EXACT_ORIGINAL_OWNED_TRACE")
    started=trace.get("task_started_elapsed_ms")
    need(integer(started) and 0<=started<=ready["ready_elapsed_ms"],"ORIGINAL_TASK_STARTED_BEFORE_READY")
    rows=trace.get("events")
    need(type(rows) is list and len(rows)==count+21 and len(rows)<=c.MAX_TRACE_EVENTS,"OWNED_TRACE_COMPLETE_EVENT_COUNT")
    position=0;previous=started;round_ids=set();candidate_ids=set();attempts=set();receipts=set()
    state=ready["state_sha256"];revision=cursor=0;last_commit=ready["ready_elapsed_ms"]
    def event(kind,round_id,candidate,parent,state_sha,rev,cur,fact=0,attempt=None,receipt=None):
        nonlocal position,previous
        need(position<len(rows),"MISSING_OWNED_EVENT");row=rows[position];position+=1
        need(type(row) is dict and set(row)==_TRACE_EVENT_FIELDS,"EXACT_OWNED_EVENT_FIELDS")
        c.equal_fields(row,{"sequence":position,"kind":kind,"round_id":round_id,"candidate_id":candidate,
          "parent_state_sha256":parent,"state_sha256":state_sha,"state_revision":rev,"state_cursor":cur,
          "fact":fact,"attempt_id":attempt,"receipt_sha256":receipt},"OWNED_EVENT_IDENTITY_OR_ADVANCE")
        elapsed=row.get("elapsed_ms")
        need(integer(elapsed) and previous<=elapsed<binding["original_work_deadline"],"ORIGINAL_MONOTONIC_EVENT_TIME")
        previous=elapsed;return row
    for group_index,group in enumerate(groups):
        rid=group["round_id"];observed=group["observation"];chosen=group["chosen"]
        need(c.uuid(rid) and rid not in round_ids,"DISTINCT_ORIGINAL_ROUND");round_ids.add(rid)
        need(observed["started_elapsed_ms"]>=last_commit,"FRESH_OBSERVATION_AFTER_PRIOR_ATOMIC_COMMIT")
        opened=event("round_open",rid,None,state,state,revision,cursor)
        need(observed["finished_elapsed_ms"]<=opened["elapsed_ms"]
             and group["rows"][0]["feature_snapshot_elapsed_ms"]<=opened["elapsed_ms"],"OWNED_ROUND_FOLLOWS_REAL_OBSERVATION")
        expected_fact=0 if revision==0 else 1
        for row in group["rows"]:
            cid=row["owner_candidate_id"]
            need(cid not in candidate_ids and row["committed_parent_state_sha256"]==state,"SAME_PARENT_AND_DISTINCT_CANDIDATE")
            candidate_ids.add(cid)
            produced=event("candidate_uncommitted",rid,cid,state,row["candidate_state_sha256"],revision,cursor+1)
            need(produced["elapsed_ms"]<row["original_deadline_elapsed_ms"]
                 and row["features71"][68]==expected_fact
                 and row["features71"][69]==int(expected_fact==0),"UNCOMMITTED_CANDIDATE_DEADLINE_AND_RECEIPT")
        selected=event("selection_uncommitted",rid,chosen["owner_candidate_id"],state,state,revision,cursor)
        need(selected["elapsed_ms"]<chosen["original_deadline_elapsed_ms"],"ORIGINAL_SELECTED_DEADLINE")
        if group_index==0:
            event("uninvoked_discard_no_state_commit",rid,chosen["owner_candidate_id"],state,state,revision,cursor)
            last_commit=previous
        elif group_index==5:
            need(chosen["candidate_role"]=="FINISH","UNCOMMITTED_FINISH_SELECTION")
        else:
            child_index={1:1,2:2,3:3,4:5}[group_index];effect=effects[child_index]
            child,receipt,frame=effect["child"],effect["receipt"],effect["frame"]
            need(chosen["node_id"]==child.get("node_id")
                 and chosen["observation_id"]==child.get("source_observation_id"),"SELECTED_ORIGINAL_TYPED_CHILD")
            attempt=receipt["attempt_id"];receipt_sha=effect["receipt_sha256"]
            need(attempt not in attempts and receipt_sha not in receipts,"NO_REPLAYED_INPUT_OR_EFFECT")
            attempts.add(attempt);receipts.add(receipt_sha)
            dispatched=event("actual_dispatch_uncommitted",rid,chosen["owner_candidate_id"],state,state,revision,cursor,attempt=attempt)
            need(dispatched["elapsed_ms"]>=receipt["finished_elapsed_ms"],"OWNED_DISPATCH_AFTER_ORIGINAL_RETURN")
            next_state=effect["event"]["state_sha256"]
            committed=event("verified_effect_commit",rid,chosen["owner_candidate_id"],state,next_state,revision+1,cursor+2,
                            fact=1,attempt=attempt,receipt=receipt_sha)
            need(frame["completed_elapsed_ms"]<=committed["elapsed_ms"]
                 <min(binding["original_work_deadline"],frame["completed_elapsed_ms"]+1500),"ORIGINAL_EFFECT_NUMERIC_DEADLINE")
            state=next_state;revision+=1;cursor+=2;last_commit=committed["elapsed_ms"]
            if child_index==3:
                need(effects[4]["event"]["numeric_state_committed"] is False
                     and effects[4]["event"]["state_sha256"]==state,"BACK_CANNOT_ADVANCE_STATE")
    need(position==len(rows) and len(attempts)==4 and len(receipts)==4
         and trace["state_sha256"]==state and revision==4 and cursor==8,"NO_EXTRA_COMMIT_OR_UNOWNED_EVENT")
    return {"state_sha256":state,"candidate_forwards":count,"receipt_forwards":4,"model_forwards":count+4,
            "last_event_elapsed_ms":previous,"state_cursor":cursor,"state_revision":revision}

def _policy_groups(data,base,binding,work,policy,proposal,task_started):
    events=policy.get("events")
    need(type(events) is list and 18<=len(events)<=c.MAX_CANDIDATES+6 and all(type(x) is dict for x in events),"BOUNDED_POLICY_EVENTS")
    children=work.get("children");need(type(children) is list and len(children)==5,"FIVE_ORIGINAL_CHILDREN")
    index=0;groups=[];effects={};seen_observations=set()
    def group(phase,completed,goal=False):
        nonlocal index
        need(index<len(events) and events[index].get("kind")=="actual_leased_stem_numeric_candidate","EXPECTED_NUMERIC_ROUND")
        rid=events[index].get("owner_round_id");rows=[]
        while index<len(events) and events[index].get("kind")=="actual_leased_stem_numeric_candidate" and events[index].get("owner_round_id")==rid:
            rows.append(events[index]);index+=1
        result=validate_candidate_group(data,base,binding,rows,phase,completed,goal,task_started)
        oid=result["observation"]["observation_id"]
        need(oid not in seen_observations,"FRESH_DISTINCT_POLICY_OBSERVATION");seen_observations.add(oid);groups.append(result)
    def effect(child_index):
        nonlocal index
        need(index<len(events),"MISSING_INDEPENDENT_EFFECT")
        value=validate_effect(data,base,binding,events[index],children[child_index-1],child_index,proposal)
        index+=1;effects[child_index]=value
    group("CREATE",0)
    group("CREATE",0);effect(1)
    group("TITLE",1);effect(2)
    group("BODY",2);effect(3)
    need(index<len(events),"MISSING_ORIGINAL_TOOL_BACK");back=events[index];index+=1
    child=children[3]["child"]
    c.equal_fields(back,{"kind":"original_tool_internal_save_and_leave","child_id":child["child_id"],
      "observation_id":children[3]["source"]["observation_id"],"graph_sha256":children[3]["source"]["graph_sha256"],
      "hcsn_separate_action_issued":False,"fake_clickable_node":False,"parent_hcsn_tool":"write_note",
      "original_dispatch_required":True},"BACK_REMAINS_ORIGINAL_TOOL_STEP")
    need(set(back)=={"kind","child_id","observation_id","graph_sha256","hcsn_separate_action_issued",
                    "fake_clickable_node","parent_hcsn_tool","original_dispatch_required"},"EXACT_BACK_FIELDS")
    effect(4)
    group("REOPEN",4);effect(5)
    group("FINISH",5,True)
    need(index==len(events) and len({v["frame"]["observation_id"] for v in effects.values()})==5,"NO_ADDITIONAL_OR_REUSED_POLICY_EFFECT")
    return groups,effects

_CLEANUP_FIELDS={"cleanup_known","process_started","process_exit_observed","exit_code","generation",
                 "task_id","receipt_valid","receipt_sha256"}

def _optional_record(data,path):
    return _exact_record(data,path) if path in data.get("files",{}) else None

def validate(data, state, identity, owner, terminal, control):
    """Return true completion evidence, or raise. Never change original control cleanup."""
    need(type(terminal.get('grounding_rejections',[])) is list and terminal.get('grounding_rejections',[])==[], 'NOTALLY_NO_GROUNDING_REJECTION_IN_TYPED_BRANCH')
    need(terminal.get('tool_workflow_complete') is True
         and terminal.get('model_reported_complete') is False
         and terminal.get('goal_verified') is True and terminal.get('cleanup_known') is True
         and terminal.get('error') is None and terminal.get('external_model_used') is False
         and terminal.get('physical_input_count') == 0
         and terminal.get('model_rounds') == 1 and terminal.get('action_attempts') == 5,
         'PARENT_TERMINAL')
    need(_original is not None and applies(terminal,state),'ORIGINAL_316_CONSUMER_SCOPE')
    profile=PROFILE;compute='npu'
    need(control.get('cleanup_known') is True and control.get('active') is False
         and control.get('target_verified') is True,'ORIGINAL_CONTROLLER_SCOPE')
    c.runtime_configuration(data.get('runtime'))
    task = state.get('general_task_id')
    work = terminal.get('notally_tool_workflow')
    need(type(work) is dict and work.get('schema') == WORKFLOW_SCHEMA, 'WORKFLOW')
    binding = work.get('binding')
    need(type(binding) is dict and exact_id(work.get('workflow_id')), 'BINDING')
    target = identity['target']; journal = identity['raw_journal']
    expected = {'task_id':task,'generation':identity['generation'],
        'owner_sha256':state['instruction_sha256'],'target_sha256':target['wire_bytes_sha256'],
        'authorization_sha256':journal['authorization_sha256'],'owner_uid':_deployment.app_uid,'target_user':10,
        'target_uid':target['uid'],'target_package':PACKAGE,'display_id':identity['display_id'],
        'runtime_generation':terminal['runtime_generation'],'runtime_config_sha256':owner['runtime_config_sha256'],
        'original_work_deadline':journal['expires_elapsed_ms']-30000,
        'serialized_binding_grants_authority':False}
    need(target.get('package') == PACKAGE and target.get('user') == 10
         and integer(binding.get('display_id')) and binding['display_id'] > 1
         and all(binding.get(k) == v and type(binding.get(k)) is type(v) for k,v in expected.items()),
         'ORIGINAL_BOUND_IDENTITIES')
    need(owner.get('owner') == state['instruction'] and sha(state['instruction']) == state['instruction_sha256']
         and owner.get('model_profile') == profile and owner.get('compute') == compute
         and owner.get('runtime_generation') == binding['runtime_generation']
         and state['start_settings']['files']['runtime']['sha256'] == binding['runtime_config_sha256']
         and exact_id(binding.get('parent_model_run_id')) and exact_id(binding.get('request_observation_id'))
         and digest(binding.get('model_receipt_sha256')), 'ORIGINAL_OWNER_RUNTIME_MODEL')
    need(work.get('actor_kind') == 'tool_workflow' and work.get('model_decisions') == 1
         and work.get('child_dispatch_calls') == 5 and work.get('accepted_child_inputs') == 5
         and work.get('maximum_inputs') == 5 and work.get('goal_verified') is True
         and work.get('model_reported_complete') is False and work.get('cleanup_known') is False
         and work.get('cleanup_claimed') is False and work.get('automatic_retry') is False
         and work.get('physical_input_count') == 0 and work.get('external_model_used') is False
         and work.get('failure_code') is None and work.get('terminal_record_grants_authority') is False,
         'WORKFLOW_RESULT')
    began, deadline = work.get('began_elapsed_ms'), work.get('deadline_elapsed_ms')
    need(integer(began) and integer(deadline) and 0 <= began < deadline
         and deadline == min(binding['original_work_deadline'],began+120000), 'ORIGINAL_DEADLINE')
    taskbase = 'files/general-app-v1/'+task+'/'
    wid, mid = work['workflow_id'], binding['parent_model_run_id']
    stored = require_record(data,taskbase+'notally-workflow-'+wid+'.json')
    need(stored == work, 'WORKFLOW_RECORD_CHANGED')
    plan = require_record(data,taskbase+'notally-plan-'+wid+'.json')
    need(plan.get('schema') == 'hepta.notally-model-proposal-binding.v1' and plan.get('binding') == binding
         and plan.get('workflow_id') == wid and plan.get('model_run_id') == mid
         and plan.get('model_receipt_sha256') == binding['model_receipt_sha256']
         and plan.get('model_decisions') == 1 and plan.get('child_actor_kind') == 'tool_workflow'
         and plan.get('proposal_is_business_success') is False and plan.get('serialized_record_grants_authority') is False
         and plan.get('external_model_used') is False and plan.get('physical_input_count') == 0, 'PLAN_RECORD')
    raw = plan.get('raw_model_output'); proposal = flat_proposal(raw)
    field_sources = None
    _finite_owner(state['instruction'],proposal)
    original_literal_fields(state['instruction'],proposal,field_sources)
    need(plan.get('raw_model_output_sha256') == sha(raw), 'MODEL_RAW_HASH')
    pe = work.get('plan')
    need(pe == plan.get('proposal') and type(pe) is dict and pe.get('schema') == PLAN_SCHEMA
         and pe.get('tool') == 'write_note' and pe.get('raw_proposal_sha256') == sha(raw)
         and pe.get('title_sha256') == sha(proposal['title']) and pe.get('content_sha256') == sha(proposal['content'])
         and pe.get('title_utf8_bytes') == len(proposal['title'].encode())
         and pe.get('content_utf8_bytes') == len(proposal['content'].encode())
         and pe.get('model_values_grant_authority') is False, 'PLAN_VALUES')
    model_source = validate_leased_model(data,state,terminal,binding,plan,raw)
    steps = terminal.get('steps')
    need(type(steps) is list and len(steps) == 1 and type(steps[0]) is dict
         and steps[0].get('actor_kind') == 'tool_workflow' and steps[0].get('model_issued') is False
         and steps[0].get('workflow') == work, 'ONE_MODEL_PLAN_WORKFLOW_AGGREGATE')
    children = work.get('children')
    need(type(children) is list and len(children) == 5, 'FIVE_CHILDREN')
    childids, observations, attempts = set(),set(),set()
    edit_commits = []
    previous = began
    for index,(record,(action,role)) in enumerate(zip(children,STEPS),1):
        child, source, receipt = record['child'],record['source'],record['returned_receipt']
        need(child.get('schema') == CHILD_SCHEMA and child.get('workflow_id') == wid
             and child.get('child_index') == index and child.get('actor_kind') == 'tool_workflow'
             and child.get('model_issued') is False and child.get('parent_model_run_id') == mid
             and child.get('proposal_sha256') == sha(raw) and child.get('semantic_role') == role
             and child.get('action') == action and child.get('original_workflow_deadline') == deadline
             and child.get('replay_allowed') is False and child.get('serialized_record_grants_authority') is False,
             'CHILD_LINEAGE_'+str(index))
        cid, oid, attempt = child.get('child_id'),source.get('observation_id'),receipt.get('attempt_id')
        need(exact_id(cid) and cid not in childids and exact_id(oid) and oid not in observations
             and child.get('source_observation_id') == oid and type(attempt) is str
             and re.fullmatch(UUID,attempt) and attempt not in attempts, 'UNIQUE_CHILD')
        childids.add(cid);observations.add(oid);attempts.add(attempt)
        start,end=source.get('started_elapsed_ms'),source.get('completed_elapsed_ms')
        need(integer(start) and integer(end) and previous <= start <= end < deadline, 'CHILD_CAPTURE_ORDER')
        previous=end
        claim = require_record(data,taskbase+'notally-child-'+cid+'.claim.json')
        need(claim.get('schema') == 'hepta.notally-workflow-child-claim.v1' and claim.get('binding') == binding
             and claim.get('tool_workflow') == child and claim.get('source') == source
             and claim.get('dispatch_attempted') is False and claim.get('input_authority_granted') is False
             and claim.get('automatic_retry') is False, 'CHILD_ORIGINAL_CLAIM')
        observed = require_record(data,taskbase+'observation-'+oid+'.json')
        same_scope(observed,binding,True)
        need(observed.get('observation_id') == oid and observed.get('graph_sha256') == source.get('graph_sha256')
             and observed.get('window_set_sha256') == source.get('window_set_sha256')
             and observed.get('started_elapsed_ms') == start and observed.get('finished_elapsed_ms') == end,
             'CHILD_CAPTURE_JOIN')
        need(digest(record.get('returned_receipt_sha256')), 'CHILD_RETURN_HASH_REQUIRED')
        actual = require_record(data,taskbase+'attempt-'+attempt+'.result.json',record['returned_receipt_sha256'])
        need(actual == receipt, 'CHILD_RETURN_BYTES')
        same_scope(receipt,binding)
        need(receipt.get('schema') == 'hepta.general-app-action-attempt.v1'
             and receipt.get('model_run_id') == mid and receipt.get('parent_model_run_id') == mid
             and receipt.get('model_receipt_sha256') == binding['model_receipt_sha256']
             and receipt.get('observation_id') == oid and receipt.get('graph_sha256') == source.get('graph_sha256')
             and receipt.get('action') == action and receipt.get('display_id') == binding['display_id']
             and receipt.get('accepted') is True and receipt.get('dispatch_attempted') is True
             and receipt.get('physical_input') is False and 'error' not in receipt
             and receipt.get('actor_kind') == 'tool_workflow' and receipt.get('model_issued') is False
             and receipt.get('tool_workflow') == child, 'CHILD_ACCEPTED_ORIGINAL_RETURN')
        if action != 'back':
            need(receipt.get('node_id') == child.get('node_id'), 'CHILD_NODE')
        if action == 'type':
            text = proposal['title' if index == 2 else 'content']
            need(child.get('value_sha256') == sha(text) and receipt.get('text_sha256') == sha(text)
                 and receipt.get('text_utf8_bytes') == len(text.encode()), 'EXACT_CHILD_TEXT')
            edit_commits.append(validate_notally_edit(data,binding,identity,receipt,text,role,deadline))
        else:
            need(child.get('value_sha256') is None, 'NO_EXTRA_CHILD_TEXT')
    need(len(edit_commits) == 2 and len({v['request_id'] for v in edit_commits}) == 2,
         'TWO_DISTINCT_EDIT_COMMITS')
    final = work.get('final_observation')
    need(type(final) is dict and exact_id(final.get('observation_id')) and final['observation_id'] not in observations,
         'NEW_REOPEN_OBSERVATION')
    finalrecord = require_record(data,taskbase+'observation-'+final['observation_id']+'.json')
    same_scope(finalrecord,binding,True)
    need(finalrecord.get('observation_id') == final['observation_id']
         and finalrecord.get('graph_sha256') == final.get('graph_sha256')
         and finalrecord.get('started_elapsed_ms') == final.get('started_elapsed_ms')
         and finalrecord.get('finished_elapsed_ms') == final.get('completed_elapsed_ms')
         and integer(final.get('started_elapsed_ms')) and integer(final.get('completed_elapsed_ms'))
         and previous <= final['started_elapsed_ms'] <= final['completed_elapsed_ms'] < deadline
         and final.get('title_sha256') == sha(proposal['title']) and final.get('content_sha256') == sha(proposal['content']),
         'FINAL_REOPEN_CAPTURE')
    readback(finalrecord.get('goal_proof'),binding,proposal,field_sources)
    last = terminal.get('last_observation_id')
    need(exact_id(last) and last not in observations and last != final['observation_id'], 'INDEPENDENT_TASK_FINAL_READ')
    need(digest(terminal.get('last_observation_sha256')), 'LAST_OBSERVATION_HASH_REQUIRED')
    lastrecord = require_record(data,taskbase+'observation-'+last+'.json',terminal['last_observation_sha256'])
    same_scope(lastrecord,binding,True)
    need(lastrecord.get('goal_proof') == terminal.get('result_proof') and lastrecord.get('goal_verified') is True,
         'PERSISTED_TASK_READBACK')
    readback(terminal.get('result_proof'),binding,proposal,field_sources)
    return {'verified':True,'evidence_route':c.ROUTE,'schema':'hepta.leased-stem-htp-notally-controller-completion.v1','task_id':task,
        'workflow_id':wid,'parent_model_run_id':mid,'model_decisions':1,'accepted_tool_children':5,
        'owner_sha256':binding['owner_sha256'],'model_receipt_sha256':binding['model_receipt_sha256'],
        'title_sha256':sha(proposal['title']),'content_sha256':sha(proposal['content']),
        'physical_input_count':0,'model_reported_complete':False,'cleanup_proof_from_original_controller':True,
        'notally_edit_commits':edit_commits,'actual_edit_virtual_key_events_accepted':4,
        'proof_grants_input_or_cleanup_authority':False,'workflow_schema':WORKFLOW_SCHEMA,
        'model_source':model_source,'sources':paths_for(terminal,task)}

_deployment=None


def cleanup_paths(terminal, state):
    """Discover files without establishing cleanup or granting authority."""
    need(c.selected(state) and state.get("start_attempted") is True, "EXPLICIT_NEW_HTP_CONTROLLER_ROUTE")
    work, binding, summary = _scope(terminal, state.get("general_task_id"))
    generation = summary["generation"]
    old = state.get("leased_htp316_model_generation")
    need(old is None or old == generation, "HTP_MODEL_GENERATION_CANNOT_CHANGE")
    state["leased_htp316_model_generation"] = generation
    paths = paths_for(terminal, state["general_task_id"])
    state["leased_htp316_evidence_paths"] = paths
    return paths


def allowed_path(relative, state):
    if type(relative) is not str or not c.selected(state) or state.get("start_attempted") is not True:
        return False
    task, generation = state.get("general_task_id"), state.get("leased_htp316_model_generation")
    paths = state.get("leased_htp316_evidence_paths")
    if not exact_id(task) or not exact_id(generation) or type(paths) is not list or len(paths) > MAX_FILES or relative not in paths:
        return False
    base = "files/general-app-v1/" + task + "/"
    if relative.startswith(base):
        return re.fullmatch(r"(?:notally-(?:plan|workflow)-"+ID+r"\.json|notally-child-"+ID+r"\.claim\.json|observation-"+ID+r"\.json|attempt-"+UUID+r"\.result\.json|edit-rpc-"+UUID+r"\.json|hcsn-note-macro-"+ID+r"\.json)", relative[len(base):]) is not None
    base = "files/hcsn-model-runs-v1/" + generation + "/"
    if not relative.startswith(base):
        return False
    name = relative[len(base):]
    return (name in {"LEASED-HTP-READY.json", "LEASED-HTP-CLEANUP.json", "HTP-RUNTIME-BINDING.json"}
            or re.fullmatch(r"HTP-[0-9]{12}-(?:open|begin_event|dense|retire|close)\.json", name) is not None)


def _wire(data, path):
    parsed = _exact_record(data, path)
    value, wire, unused = _original.original_json_record(data, path)
    raw = wire.encode("utf-8", "strict")
    need(parsed == value and c.sha(raw) == data["files"][path]["sha256"], "ORIGINAL_WIRE_RECHECK")
    return raw


def _native_windows(trace, groups, effects, ready, binding):
    """Join native windows to actual owner IDs and independent effect times."""
    candidates = {(row["owner_round_id"], row["owner_candidate_id"]): row
                  for group in groups for row in group["rows"]}
    commits = {effect["receipt"]["attempt_id"]: effect for index, effect in effects.items() if index != 4}
    windows = []
    previous = ready["ready_elapsed_ms"]
    for row in trace["events"]:
        if row["kind"] in ("candidate_uncommitted", "verified_effect_commit"):
            key = (row["round_id"], row["candidate_id"])
            need(key in candidates, "NUMERIC_EVENT_HAS_REAL_OWNER_CANDIDATE")
            if row["kind"] == "candidate_uncommitted":
                lower, deadline = previous, candidates[key]["original_deadline_elapsed_ms"]
            else:
                effect = commits.get(row["attempt_id"])
                need(effect is not None and effect["receipt_sha256"] == row["receipt_sha256"], "NUMERIC_RECEIPT_EVENT_JOIN")
                lower = max(previous, effect["frame"]["completed_elapsed_ms"])
                deadline = min(binding["original_work_deadline"], effect["frame"]["completed_elapsed_ms"] + 1500)
            windows.append({"kind": row["kind"], "round_id": row["round_id"], "candidate_id": row["candidate_id"],
                            "lower_elapsed_ms": lower, "upper_elapsed_ms": row["elapsed_ms"],
                            "deadline_elapsed_ms": deadline})
        previous = row["elapsed_ms"]
    need(len(windows) == len(candidates) + 4, "ALL_AND_ONLY_OWNED_NUMERIC_EVENTS")
    return windows


def validate_leased_model(data, state, terminal, binding, plan, raw):
    need(_spec is not None and _deployment is not None, "PINNED_MODEL_AND_INSTALLED_DEPLOYMENT_REQUIRED")
    task, mid = binding["task_id"], binding["parent_model_run_id"]
    work, unused, cleanup = _scope(terminal, task)
    policy = work.get("hcsn_policy")
    base = "files/general-app-v1/" + task + "/"
    model_base = "files/hcsn-model-runs-v1/" + cleanup["generation"] + "/"
    need(plan.get("context_observation_used_as_model_input") is False
         and plan.get("model_input_captured_after_initialization") is True
         and all(k not in plan for k in ("lfm_note_proposal", "qwen_note_proposal", "mobi_note_proposal", "mini5_note_proposal")),
         "DISTINCT_FRESH_HTP316_ORIGIN")
    macro = _exact_record(data, base + "hcsn-note-macro-" + mid + ".json", binding["model_receipt_sha256"])
    c.equal_fields(macro, {"schema": "hepta.leased-stem-owned-note-proposal.v1", "task_id": task,
        "owner_sha256": binding["owner_sha256"], "model_run_id": mid, "checkpoint_sha256": c.STEM_SHA,
        "phone_head_sha256": c.HEAD_SHA, "edit_epoch": None, "backend": c.BACKEND, "state_values": 316, "state_scalar": "f64",
        "legacy_state64_used": False, "high_level_tool": "write_note", "literal_parameters_from_complete_owner": True,
        "contains_controlled_save_and_leave_substep": True, "tool_internal_back_is_model_click": False,
        "raw_tool_proposal": raw, "raw_tool_proposal_sha256": sha(raw), "grants_input_authority": False,
        "external_model_used": False, "old_llm_used": False}, "EXACT_HTP316_MACRO")
    need(same_json(plan.get("hcsn_note_proposal"), macro), "MACRO_ORIGINAL_PLAN_BYTES")
    c.equal_fields(policy, {"schema": c.POLICY_SCHEMA, "checkpoint_sha256": c.STEM_SHA, "phone_head_sha256": c.HEAD_SHA,
        "edit_epoch": None, "state_values": 316, "state_scalar": "f64", "model_run_id": mid, "high_level_hcsn_tool": "write_note",
        "phase_decisions": 6, "independently_verified_inputs": 5, "terminal_goal_verified": True,
        "effect_commits": 4, "state_revision": 4, "state_cursor": 8, "numeric_goal_committed_without_dispatch": False,
        "legacy_state64_used": False, "back_is_original_tool_internal_step": True, "back_encoded_as_clickable_node": False,
        "general_language_model_claimed": False, "external_model_used": False, "old_llm_used": False,
        "actual_gpu_forward_calls": 0, "native_hardware_counts_inferred_from_model_forwards": False}, "EXACT_HTP316_POLICY")
    trace = policy.get("owned_state_trace")
    need(type(trace) is dict, "ACTUAL_HTP_OWNER_TRACE_REQUIRED")
    rt_raw = _wire(data, model_base + "HTP-RUNTIME-BINDING.json")
    runtime, runtime_sha = c.runtime_binding(rt_raw, binding, cleanup["generation"], _deployment)
    ready = _exact_record(data, model_base + "LEASED-HTP-READY.json")
    ids, thread = c.model_identity(ready, binding, cleanup["generation"], _spec, runtime, runtime_sha, _deployment)
    c.equal_fields(ready, {"stage": "ready_after_actual_htp_affine_and_original_hia", "readiness_is_business_success": False,
        "numeric_state_committed": False, "actual_htp_model_forwards": 0, "effect_commits": 0, "state_cursor": 0,
        "state_sha256": c.initial_state_sha(ids["core_id"], _spec), "hia316_numeric_guard_calls": [0, 1, 0, 0, 0, 0],
        "actual_accepted_dense_calls": 0, "actual_complete_numeric_events": 0}, "ACTUAL_AFFINE_ONLY_READY")
    need(integer(ready.get("ready_elapsed_ms")) and integer(ready.get("request_deadline_elapsed_ms"))
         and 0 <= ready["ready_elapsed_ms"] < ready["request_deadline_elapsed_ms"] <= binding["original_work_deadline"],
         "ORIGINAL_HTP_INITIALIZATION_DEADLINE")
    proposal = flat_proposal(raw)
    groups, effects = _policy_groups(data, base, binding, work, policy, proposal, trace.get("task_started_elapsed_ms"))
    first = groups[0]["chosen"]
    need(same_json(macro.get("actual_numeric_selection"), first)
         and plan.get("model_input_observation_id") == first["observation_id"]
         and first["observation_id"] != binding["request_observation_id"]
         and groups[0]["observation"]["started_elapsed_ms"] >= ready["ready_elapsed_ms"],
         "ACTUAL_FRESH_POST_INITIALIZATION_MODEL_INPUT")
    context = _exact_record(data, base + "observation-" + binding["request_observation_id"] + ".json")
    same_scope(context, binding, True)
    need(integer(context.get("finished_elapsed_ms")) and context["finished_elapsed_ms"] <= trace["task_started_elapsed_ms"],
         "ORIGINAL_CONTEXT_RETAINED")
    chain = validate_owner_trace(trace, groups, effects, binding, mid, ids, thread, ready)
    forwards, candidates = chain["model_forwards"], chain["candidate_forwards"]
    need(policy.get("actual_htp_model_forwards") == forwards and policy.get("state_sha256") == chain["state_sha256"]
         and policy.get("runtime_profile") == ready["runtime_profile"] and policy.get("model_id") == ids["model_id"],
         "POLICY_OWNER_TRACE_AND_RUNTIME_AGREE")
    need(groups[-1]["observation"]["observation_id"] == work["final_observation"]["observation_id"]
         and work["final_observation"]["observation_id"] != effects[5]["frame"]["observation_id"], "FRESH_FINISH_AFTER_COMMIT")
    need(type(cleanup) is dict and set(cleanup) == _CLEANUP_FIELDS and digest(cleanup.get("receipt_sha256")),
         "EXACT_HTP_CLEANUP_SUMMARY")
    c.equal_fields(cleanup, {"cleanup_known": True, "receipt_valid": True, "process_started": False,
        "process_exit_observed": False, "exit_code": None, "task_id": task}, "ACTUAL_KNOWN_INPROCESS_CLEANUP")
    clean = _exact_record(data, model_base + "LEASED-HTP-CLEANUP.json", cleanup["receipt_sha256"])
    clean_ids, unused = c.model_identity(clean, binding, cleanup["generation"], _spec, runtime, runtime_sha, _deployment, thread)
    need(clean_ids == ids, "SAME_RUNTIME_CLEANUP")
    c.equal_fields(clean, {"stage": "htp_owned_cleanup_completed", "initialization_attempted": True, "ready_observed": True,
        "native_cleanup_known": True, "process_exit_observed": False, "model_slot_release_permitted_by_cleanup": True,
        "actual_htp_model_forwards": forwards, "effect_commits": 4, "state_cursor": 8, "state_sha256": chain["state_sha256"],
        "hia316_numeric_guard_calls": [candidates, 1 + 4 * forwards, forwards, forwards, forwards, 4]}, "ACTUAL_HIA316_CLEANUP")
    need(integer(clean.get("ended_elapsed_ms")) and clean["ended_elapsed_ms"] >= chain["last_event_elapsed_ms"],
         "CLEANUP_AFTER_LAST_OWNER_EVENT")
    names = native.expected_journal_names(forwards)
    existing = {path[len(model_base):] for path in data["files"] if path.startswith(model_base)
                and re.fullmatch(r"HTP-[0-9]+-(?:open|begin_event|dense|retire|close)\.json", path[len(model_base):])}
    need(existing == set(names), "NO_MISSING_OR_EXTRA_NATIVE_CALL_RECORD")
    native_files = {name: _wire(data, model_base + name) for name in names}
    windows = _native_windows(trace, groups, effects, ready, binding)
    native_proof = native.validate_journal(native_files, runtime, runtime_sha, _deployment, ready, clean, windows)
    c.equal_fields(clean, {"actual_accepted_dense_calls": native_proof["accepted_dense_receipts_checked"],
        "actual_complete_numeric_events": native_proof["complete_numeric_events_checked"]}, "NATIVE_AND_JAVA_COUNTS_AGREE")
    return {"provider": "explicit_htp316_owner_native_and_original_notes_receipt_join", "profile": PROFILE,
        "stem_sha256": c.STEM_SHA, "phone_head_sha256": c.HEAD_SHA, "model_id": ids["model_id"],
        "model_generation": cleanup["generation"], "runtime_binding_sha256": runtime_sha,
        "state_values": 316, "state_scalar": "f64", "candidate_forwards": candidates,
        "independent_receipt_forwards": 4, "actual_htp_model_forwards": forwards,
        "native_receipt_content_check": native_proof, "original_tool_inputs": 5, "effect_state_commits": 4,
        "final_state_cursor": 8, "numeric_goal_committed_without_dispatch": False,
        "host_readout_consistency_checked": True, "owned_state_hash_chain_verified": True,
        "full_state_tensor_replay": False, "hia316_numeric_fences_verified": True,
        "hardware_precision_observed": False, "native_hardware_counts_inferred_from_model_forwards": False,
        "cpu_dense_fallback": False, "legacy_state64_used": False, "external_model_used": False,
        "old_llm_used": False, "general_language_model_claimed": False}


def validate_cleanup(summary, task, data, state):
    """Cleanup-only readiness cannot become business completion.

    A partial-open or close-reconciliation journal needs a separate failure
    evidence route. This success consumer deliberately rejects that case.
    """
    need(c.selected(state) and state.get("general_task_id") == task, "EXPLICIT_HTP_CLEANUP_ROUTE")
    need(type(summary) is dict and set(summary) == _CLEANUP_FIELDS, "EXACT_HTP_CLEANUP_SUMMARY")
    c.equal_fields(summary, {"cleanup_known": True, "receipt_valid": True, "task_id": task,
        "process_started": False, "process_exit_observed": False, "exit_code": None}, "KNOWN_HTP_CLEANUP_REQUIRED")
    need(exact_id(summary.get("generation")) and digest(summary.get("receipt_sha256")), "HTP_SUCCESS_HAS_REAL_WORKER")
    base = "files/general-app-v1/" + task + "/"
    terminal = _exact_record(data, base + "RESULT.json")
    owner = _exact_record(data, base + "task-owner.json")
    journal = _exact_record(data, base + "final-journal.json")
    need(_journal_identity is not None, "ORIGINAL_CONTROLLER_JOURNAL_VERIFIER")
    identity = _journal_identity(journal, state)
    need(terminal.get("model_cleanup") == summary and identity.get("task_id") == task,
         "SAME_CONTROLLER_TERMINAL_CLEANUP")
    # No synthetic control object is passed to validate(). Controller cleanup
    # is established by its own verified receipt, separately from native close.
    need(data.get("active_present") is False and terminal.get("cleanup_known") is True,
         "ORIGINAL_CURRENT_JOURNAL_ABSENCE")
    work, binding, unused = _scope(terminal, task)
    need(owner.get("owner") == state.get("instruction") and owner.get("owner_sha256") == state.get("instruction_sha256")
         and owner.get("model_profile") == PROFILE and owner.get("compute") == "npu", "ORIGINAL_HTP_CLEANUP_OWNER")
    validate_cleanup_binding(binding, identity, owner, terminal, state)
    plan = _exact_record(data, base + "notally-plan-" + work["workflow_id"] + ".json")
    model = validate_leased_model(data, state, terminal, binding, plan, plan.get("raw_model_output"))
    return {"schema": "hepta.leased-stem-htp-controller-cleanup.v1", "task_id": task,
            "verified": True, "cleanup_known": True, "business_success_claimed": False,
            "inference_contract_verified": False, "receipt_sha256": summary["receipt_sha256"],
            "native_receipt_content_check": model["native_receipt_content_check"],
            "serialized_evidence_grants_authority": False}


def validate_cleanup_binding(binding, identity, owner, terminal, state):
    """Same independent controller anchors as the complete Notes validator."""
    need(_deployment is not None, "INDEPENDENT_CLEANUP_DEPLOYMENT")
    target, journal = identity["target"], identity["raw_journal"]
    need(target.get("package") == PACKAGE and type(target.get("user")) is int and target["user"] == 10,
         "EXACT_CLEANUP_TARGET")
    c.equal_fields(binding, {"task_id": state["general_task_id"], "generation": identity["generation"],
        "owner_sha256": state["instruction_sha256"], "target_sha256": target["wire_bytes_sha256"],
        "authorization_sha256": journal["authorization_sha256"], "owner_uid": _deployment.app_uid,
        "target_user": 10, "target_uid": target["uid"], "target_package": PACKAGE,
        "display_id": identity["display_id"], "runtime_generation": terminal["runtime_generation"],
        "runtime_config_sha256": owner["runtime_config_sha256"],
        "original_work_deadline": journal["expires_elapsed_ms"] - 30000,
        "serialized_binding_grants_authority": False}, "INDEPENDENT_CLEANUP_BINDING")
    need(owner.get("runtime_generation") == binding["runtime_generation"]
         and state["start_settings"]["files"]["runtime"]["sha256"] == binding["runtime_config_sha256"]
         and sha(state["instruction"]) == binding["owner_sha256"], "INDEPENDENT_CLEANUP_OWNER_RUNTIME")
