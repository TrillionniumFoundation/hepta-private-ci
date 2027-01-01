"""Strict read-only original Notes/state316 receipt consumer.

No input, cleanup, model execution or task authority is obtained from these
records. Complete business validation retains the original Notally helpers.
"""
import json
import math
import re
import leased_stem_receipt_contract as c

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

def configure(original_notally_api,model_spec,journal_identity):
    global _original,_spec,_journal_identity
    need(_original is None and original_notally_api is not None and type(model_spec) is c.ModelSpec
         and callable(journal_identity),"CONFIGURED_ONCE_WITH_PINNED_INPUTS")
    for name in ("flat_proposal","original_literal_fields","hcsn_quoted_owner_literal_v1",
                 "require_record","same_json","same_scope","readback","validate_notally_edit","original_json_record"):
        helper=getattr(original_notally_api,name,None);need(callable(helper),"ORIGINAL_HELPER_"+name)
        globals()[name]=helper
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

def cleanup_paths(terminal,state):
    need(c.selected(state) and state.get("start_attempted") is True and type(terminal) is dict
         and terminal.get("model_profile")==PROFILE and terminal.get("task_id")==state.get("general_task_id"),"CLEANUP_PATH_ORIGINAL_TASK")
    cleanup=terminal.get("model_cleanup")
    need(type(cleanup) is dict and cleanup.get("task_id")==state["general_task_id"],"CLEANUP_PATH_TASK")
    if cleanup.get("generation") is None:
        c.equal_fields(cleanup,{"cleanup_known":True,"process_started":False,"process_exit_observed":False,
          "exit_code":None,"generation":None,"receipt_valid":True,"receipt_sha256":None},"ORIGINAL_NO_WORKER_SUMMARY")
        return []
    need(exact_id(cleanup.get("generation")) and cleanup["generation"]!=state["general_task_id"],"CLEANUP_PATH_GENERATION")
    old=state.get("leased316_model_generation")
    need(old is None or old==cleanup["generation"],"MODEL_GENERATION_CANNOT_CHANGE")
    state["leased316_model_generation"]=cleanup["generation"]
    base="files/hcsn-model-runs-v1/"+cleanup["generation"]+"/"
    paths=[base+"LEASED-READY.json",base+"LEASED-CLEANUP.json"]
    current=state.get("leased316_evidence_paths",[])
    need(type(current) is list and len(current)<=MAX_FILES,"BOUNDED_PRIOR_PATHS")
    state["leased316_evidence_paths"]=list(dict.fromkeys(current+paths))
    return paths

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
    paths.extend([gpu+"LEASED-READY.json",gpu+"LEASED-CLEANUP.json"])
    paths=list(dict.fromkeys(paths));need(len(paths)<=MAX_FILES,"PATH_TOTAL_BOUND")
    return paths

def bind_paths(terminal,state):
    need(applies(terminal,state) and state.get("start_attempted") is True,"STARTED_ORIGINAL_WORKFLOW")
    task=state.get("general_task_id");work,binding,cleanup=_scope(terminal,task)
    need(binding["owner_sha256"]==state.get("instruction_sha256") and type(state.get("instruction")) is str
         and sha(state["instruction"])==binding["owner_sha256"],"ORIGINAL_OWNER_INSTRUCTION")
    cleanup_paths(terminal,state)
    paths=paths_for(terminal,task);state["leased316_evidence_paths"]=paths
    return paths

def allowed_path(relative,state):
    if type(relative) is not str or not c.selected(state) or state.get("start_attempted") is not True:return False
    task=state.get("general_task_id");generation=state.get("leased316_model_generation");paths=state.get("leased316_evidence_paths")
    if not exact_id(task) or not exact_id(generation) or type(paths) is not list or len(paths)>MAX_FILES or relative not in paths:return False
    base="files/general-app-v1/"+task+"/"
    if relative.startswith(base):
        return re.fullmatch(r"(?:notally-(?:plan|workflow)-"+ID+r"\.json|notally-child-"+ID+r"\.claim\.json|observation-"+ID+r"\.json|attempt-"+UUID+r"\.result\.json|edit-rpc-"+UUID+r"\.json|hcsn-note-macro-"+ID+r"\.json)",relative[len(base):]) is not None
    gpu="files/hcsn-model-runs-v1/"+generation+"/"
    return relative in (gpu+"LEASED-READY.json",gpu+"LEASED-CLEANUP.json")

def parse_record(raw,relative):
    limit=65536 if "/hcsn-model-runs-v1/" in relative else MAX_RECORD_BYTES
    return c.strict_json(raw,limit)

def _exact_record(data,path,expected_sha=None):
    need(_original is not None,"ORIGINAL_BYTE_READER_REQUIRED")
    value,wire,_=_original.original_json_record(data,path)
    # The raw record, its digest and parsed value must all identify the same bytes.
    need(type(wire) is str,"ORIGINAL_UTF8_WIRE")
    parsed=c.strict_json(wire.encode("utf-8","strict"))
    need(parsed==value,"STRICT_ORIGINAL_JSON_VALUE")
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
      "round_count":6,"actual_gpu_forward_calls":count+4,"effect_commits":4,"state_revision":4,"state_cursor":8,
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
    return {"state_sha256":state,"candidate_forwards":count,"receipt_forwards":4,"gpu_forwards":count+4,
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

def validate_leased_model(data,state,terminal,binding,plan,raw):
    need(_spec is not None,"PINNED_MODEL_PAYLOADS_REQUIRED")
    task,mid=binding["task_id"],binding["parent_model_run_id"]
    work,_,cleanup=_scope(terminal,task);policy=work.get("hcsn_policy")
    base="files/general-app-v1/"+task+"/";gpu="files/hcsn-model-runs-v1/"+cleanup["generation"]+"/"
    need(plan.get("context_observation_used_as_model_input") is False
         and plan.get("model_input_captured_after_initialization") is True
         and all(k not in plan for k in ("lfm_note_proposal","qwen_note_proposal","mobi_note_proposal","mini5_note_proposal")),"DISTINCT_FRESH316_ORIGIN")
    macro=_exact_record(data,base+"hcsn-note-macro-"+mid+".json",binding["model_receipt_sha256"])
    c.equal_fields(macro,{"schema":"hepta.leased-stem-owned-note-proposal.v1","task_id":task,
      "owner_sha256":binding["owner_sha256"],"model_run_id":mid,"checkpoint_sha256":c.STEM_SHA,
      "phone_head_sha256":c.HEAD_SHA,"edit_epoch":None,"backend":c.BACKEND,"state_values":316,"state_scalar":"f64",
      "legacy_state64_used":False,"high_level_tool":"write_note","literal_parameters_from_complete_owner":True,
      "contains_controlled_save_and_leave_substep":True,"tool_internal_back_is_model_click":False,
      "raw_tool_proposal":raw,"raw_tool_proposal_sha256":sha(raw),"grants_input_authority":False,
      "external_model_used":False,"old_llm_used":False},"EXACT_316_MACRO")
    need(same_json(plan.get("hcsn_note_proposal"),macro),"MACRO_ORIGINAL_PLAN_BYTES")
    c.equal_fields(policy,{"schema":c.POLICY_SCHEMA,"checkpoint_sha256":c.STEM_SHA,"phone_head_sha256":c.HEAD_SHA,
      "edit_epoch":None,"state_values":316,"state_scalar":"f64","model_run_id":mid,"high_level_hcsn_tool":"write_note",
      "phase_decisions":6,"independently_verified_inputs":5,"terminal_goal_verified":True,"effect_commits":4,
      "state_revision":4,"state_cursor":8,"numeric_goal_committed_without_dispatch":False,"legacy_state64_used":False,
      "back_is_original_tool_internal_step":True,"back_encoded_as_clickable_node":False,
      "general_language_model_claimed":False,"external_model_used":False,"old_llm_used":False},"EXACT_NEW316_POLICY")
    trace=policy.get("owned_state_trace");need(type(trace) is dict,"REAL_OWNER_TRACE_REQUIRED")
    ready=_exact_record(data,gpu+"LEASED-READY.json");ids,thread=c.model_identity(ready,binding,cleanup["generation"],_spec)
    c.equal_fields(ready,{"stage":"ready_after_actual_shared_backend_initialization","numeric_probe_claimed":False,
      "numeric_state_committed":False,"actual_gpu_forward_calls":0,"effect_commits":0,"state_cursor":0,
      "state_sha256":c.initial_state_sha(ids["core_id"],_spec),"hia316_numeric_guard_calls":[0,1,0,0,0,0]},"ACTUAL_NONPROBE_READY")
    c.dense_diagnostics(ready.get("actual_dense_driver"),ids,_spec,0,False)
    need(integer(ready.get("ready_elapsed_ms")) and integer(ready.get("request_deadline_elapsed_ms"))
         and 0<=ready["ready_elapsed_ms"]<ready["request_deadline_elapsed_ms"]<=binding["original_work_deadline"],"ORIGINAL_INITIALIZATION_DEADLINE")
    proposal=flat_proposal(raw)
    groups,effects=_policy_groups(data,base,binding,work,policy,proposal,trace.get("task_started_elapsed_ms"))
    first=groups[0]["chosen"]
    need(same_json(macro.get("actual_numeric_selection"),first)
         and plan.get("model_input_observation_id")==first["observation_id"]
         and first["observation_id"]!=binding["request_observation_id"]
         and groups[0]["observation"]["started_elapsed_ms"]>=ready["ready_elapsed_ms"],"ACTUAL_FRESH_POST_INITIALIZATION_MODEL_INPUT")
    context=_exact_record(data,base+"observation-"+binding["request_observation_id"]+".json");same_scope(context,binding,True)
    need(integer(context.get("finished_elapsed_ms")) and context["finished_elapsed_ms"]<=trace["task_started_elapsed_ms"],"ORIGINAL_CONTEXT_RETAINED_WITHOUT_FALSE_MODEL_INPUT")
    chain=validate_owner_trace(trace,groups,effects,binding,mid,ids,thread,ready)
    need(policy.get("actual_gpu_forward_calls")==chain["gpu_forwards"]
         and policy.get("state_sha256")==chain["state_sha256"]
         and policy.get("runtime_profile")==ready["runtime_profile"] and policy.get("model_id")==ids["model_id"],"POLICY_AND_OWNER_TRACE_AGREE")
    need(groups[-1]["observation"]["observation_id"]==work["final_observation"]["observation_id"]
         and work["final_observation"]["observation_id"]!=effects[5]["frame"]["observation_id"],"FINISH_USES_FRESH_OBSERVATION_AFTER_COMMIT")
    clean=_exact_record(data,gpu+"LEASED-CLEANUP.json",cleanup.get("receipt_sha256"))
    clean_ids,_=c.model_identity(clean,binding,cleanup["generation"],_spec,thread);need(clean_ids==ids,"SAME_RUNTIME_CLEANUP")
    forwards=chain["gpu_forwards"];candidates=chain["candidate_forwards"]
    c.equal_fields(clean,{"stage":"leased_cleanup_completed","gl_initialization_attempted":True,"gl_ready_observed":True,
      "gl_cleanup_known":True,"model_slot_release_permitted_by_cleanup":True,"actual_gpu_forward_calls":forwards,
      "effect_commits":4,"state_cursor":8,"state_sha256":chain["state_sha256"],
      "hia316_numeric_guard_calls":[candidates,1+4*forwards,forwards,forwards,forwards,4]},"ACTUAL_HIA316_AND_KNOWN_CLEANUP")
    c.dense_diagnostics(clean.get("actual_dense_driver"),ids,_spec,11*forwards,True)
    need(integer(clean.get("ended_elapsed_ms")) and clean["ended_elapsed_ms"]>=chain["last_event_elapsed_ms"]
         and cleanup.get("cleanup_known") is True and cleanup.get("receipt_valid") is True
         and cleanup.get("process_started") is False and cleanup.get("process_exit_observed") is False
         and cleanup.get("exit_code") is None,"ORIGINAL_WORKER_CLEANUP_WITHOUT_FAKE_PROCESS")
    return {"provider":"leased_stem_typed_owner_trace_and_original_notes_receipt_join","profile":PROFILE,
      "stem_sha256":c.STEM_SHA,"phone_head_sha256":c.HEAD_SHA,"model_id":ids["model_id"],
      "model_generation":cleanup["generation"],"state_values":316,"state_scalar":"f64",
      "candidate_forwards":candidates,"independent_receipt_forwards":4,"actual_gpu_forwards":forwards,
      "actual_dense_kernel_completions":11*forwards,"policy_decisions":6,"original_tool_inputs":5,
      "effect_state_commits":4,"final_state_cursor":8,"numeric_goal_committed_without_dispatch":False,
      "host_readout_consistency_checked":True,"owned_state_hash_chain_verified":True,"full_state_tensor_replay":False,
      "hia316_numeric_fences_verified":True,"dense_scalar":"f32","state_arithmetic":"Java StrictMath f64",
      "cpu_dense_fallback":False,"npu_claimed":False,"legacy_state64_used":False,
      "external_model_used":False,"old_llm_used":False,"general_language_model_claimed":False}


_CLEANUP_FIELDS={"cleanup_known","process_started","process_exit_observed","exit_code","generation",
                 "task_id","receipt_valid","receipt_sha256"}

def _optional_record(data,path):
    return _exact_record(data,path) if path in data.get("files",{}) else None

def _cleanup_binding(data,state,task,summary):
    """Use the unchanged original journal verifier; no record becomes Authority."""
    base="files/general-app-v1/"+task+"/"
    terminal=_exact_record(data,base+"RESULT.json")
    owner=_exact_record(data,base+"task-owner.json")
    journal=_exact_record(data,base+"final-journal.json")
    identity=_journal_identity(journal,state)
    need(identity["task_id"]==task
         and terminal.get("task_id")==owner.get("task_id")==task
         and same_json(terminal.get("model_cleanup"),summary)
         and owner.get("owner")==state["instruction"]
         and owner.get("owner_sha256")==state["instruction_sha256"]
         and terminal.get("model_profile")==owner.get("model_profile")==PROFILE
         and owner.get("compute")=="gpu","ORIGINAL_CLEANUP_OWNER_AND_TERMINAL")
    need(terminal.get("runtime_generation")==owner.get("runtime_generation")
         and exact_id(owner.get("runtime_generation"))
         and digest(owner.get("runtime_config_sha256"))
         and state["start_settings"]["files"]["runtime"]["sha256"]==owner["runtime_config_sha256"],"ORIGINAL_CLEANUP_RUNTIME")
    target=identity["target"]
    need(target.get("package")==PACKAGE and type(target.get("user")) is int and target["user"]==10,
         "ORIGINAL_CLEANUP_TARGET")
    binding={"task_id":task,"owner_sha256":state["instruction_sha256"],"generation":identity["generation"],
      "display_id":identity["display_id"],"runtime_generation":owner["runtime_generation"],
      "runtime_config_sha256":owner["runtime_config_sha256"],
      "original_work_deadline":journal["expires_elapsed_ms"]-30000}
    return binding,journal,terminal

def _cleanup_kernel(value,spec):
    need(type(value) is str and len(value)<=16384,"BOUNDED_ACTUAL_DENSE_CLEANUP")
    prefix="shader="+c.SHADER_SHA+";weights="+spec.dense_weights_sha+";"
    need(value.startswith(prefix),"EXACT_CLEANUP_DENSE_PROGRAM")
    match=re.fullmatch(r"dispatchAttempts=([0-9]+);completedDense=([0-9]+);closed=true;cleanupKnown=true;profile=(.+)",
                       value[len(prefix):],re.S)
    need(match is not None,"REAL_CLOSED_DENSE_KERNEL")
    attempted,completed=int(match.group(1)),int(match.group(2))
    need(0<=completed<=attempted<=28600,"BOUNDED_ACTUAL_DENSE_COMPLETIONS")
    profile=match.group(3);c.dense_profile(profile)
    return {"dispatch_attempts":attempted,"completed_dense":completed,"dense_profile":profile}

def validate_cleanup(summary,task,data,state):
    """Verify the actual closed lease, including safe original pre-model failure.

    This does not prove business completion or numeric state advancement. The
    original controller independently proves display cleanup/current absence.
    """
    need(c.selected(state) and state.get("start_attempted") is True
         and task==state.get("general_task_id") and exact_id(task)
         and type(summary) is dict and set(summary)==_CLEANUP_FIELDS,"EXACT_ORIGINAL_CLEANUP_SUMMARY")
    c.equal_fields(summary,{"cleanup_known":True,"process_started":False,"process_exit_observed":False,
      "exit_code":None,"task_id":task,"receipt_valid":True},"KNOWN_INPROCESS_CLEANUP_ONLY")
    need(type(data) is dict and type(data.get("files")) is dict and data.get("active_present") is False,
         "ORIGINAL_CURRENT_JOURNAL_ABSENCE")
    base="files/general-app-v1/"+task+"/"
    terminal=_optional_record(data,base+"RESULT.json")
    if summary["generation"] is None:
        need(summary["receipt_sha256"] is None,"NO_WORKER_HAS_NO_RECEIPT")
        if terminal is None:
            route=_exact_record(data,"files/general-app-routing-v1/"+task+"/RESULT.json")
            need(route.get("task_id")==task and route.get("app_resource_created") is False
                 and route.get("model_task_begin_issued") is False and route.get("model_rounds")==0
                 and route.get("action_attempts")==0 and same_json(route.get("model_cleanup"),summary),
                 "ORIGINAL_PREPARATION_NO_WORKER")
        else:
            _,journal,terminal=_cleanup_binding(data,state,task,summary)
            need(journal.get("model_begin_attempted") is False and terminal.get("model_rounds")==0
                 and terminal.get("action_attempts")==0 and terminal.get("goal_verified") is False
                 and terminal.get("notally_tool_workflow") is None,"ORIGINAL_BUSINESS_NO_WORKER")
        return {"schema":"hepta.leased-stem-controller-cleanup.v1","task_id":task,"verified":True,
          "cleanup_known":True,"original_no_worker_sentinel":True,"business_success_claimed":False,
          "inference_contract_verified":False,"serialized_evidence_grants_authority":False}
    need(exact_id(summary["generation"]) and summary["generation"]!=task
         and digest(summary["receipt_sha256"]),"ORIGINAL_WORKER_AND_CLEANUP_HASH")
    binding,journal,terminal=_cleanup_binding(data,state,task,summary)
    need(journal.get("model_begin_attempted") is True,"ORIGINAL_MODEL_BEGIN")
    path="files/hcsn-model-runs-v1/"+summary["generation"]+"/LEASED-CLEANUP.json"
    need(allowed_path(path,state),"BOUND_CLEANUP_PATH")
    value=_exact_record(data,path,summary["receipt_sha256"])
    c.equal_fields(value,{"schema":c.MODEL_SCHEMA,"task_id":task,"worker_generation":summary["generation"],
      "runtime_generation":binding["runtime_generation"],"runtime_config_sha256":binding["runtime_config_sha256"],
      "model_profile":PROFILE,"architecture":c.ARCH,"stem_sha256":c.STEM_SHA,"phone_head_sha256":c.HEAD_SHA,
      "feature_abi":c.FEATURE_ABI,"state_abi":c.STATE_ABI,"input_features":32,"state_values":316,"state_scalar":"f64",
      "original_output_heads":28,"independent_phone_output_heads":28,"compute":"gpu","backend":c.BACKEND,
      "dense_scalar":"f32","state_arithmetic":"Java StrictMath f64","cpu_dense_fallback":False,
      "npu_claimed":False,"legacy_state64_used":False,"external_model_used":False,"old_llm_used":False,
      "process_started":False,"created_android_window":False,"grants_action_authority":False,
      "stage":"leased_cleanup_completed","gl_cleanup_known":True,"model_slot_release_permitted_by_cleanup":True},
      "EXACT_SAME_RUNTIME_CLEANUP")
    need(integer(value.get("owner_thread_id")) and value["owner_thread_id"]>0
         and integer(value.get("ended_elapsed_ms")) and value["ended_elapsed_ms"]>=journal["created_elapsed_ms"]
         and type(value.get("gl_initialization_attempted")) is bool
         and type(value.get("gl_ready_observed")) is bool and type(value.get("hia316_loaded")) is bool,
         "ACTUAL_WORKER_CLEANUP_FLAGS")
    if "owner_sha256" in value:
        c.equal_fields(value,{"owner_sha256":binding["owner_sha256"],"display_id":binding["display_id"],
          "display_lease_sha256":c.display_lease_sha(binding),"background_generation":binding["generation"],
          "package_name":PACKAGE,"original_task_deadline_elapsed_ms":binding["original_work_deadline"]},
          "ORIGINAL_TYPED_TASK_CLEANUP_SCOPE")
    else:
        need(not value["gl_initialization_attempted"] and not value["gl_ready_observed"]
             and not value["hia316_loaded"]
             and all(k not in value for k in ("display_id","display_lease_sha256","background_generation",
                     "package_name","original_task_deadline_elapsed_ms","runtime_profile","model_id",
                     "actual_dense_driver","actual_gpu_forward_calls","state_sha256","state_cursor")),
             "NO_BOUND_TASK_HAS_NO_NUMERIC_RUNTIME")
    if value["hia316_loaded"]:
        c.equal_fields(value,{"hia316_library_sha256":c.HIA_LIBRARY_SHA,"hia316_code_sha256":c.HIA_CODE_SHA},
                       "EXACT_LOADED_NATIVE_FENCE")
        counts=value.get("hia316_numeric_guard_calls")
        need(type(counts) is list and len(counts)==6 and all(integer(n) and 0<=n<=10401 for n in counts),
             "BOUNDED_ACTUAL_HIA_CALLS")
    else:
        need(value.get("hia316_library_sha256") is None and value.get("hia316_code_sha256") is None
             and "hia316_numeric_guard_calls" not in value and not value["gl_initialization_attempted"],
             "NO_LOADED_FENCE_HAS_NO_NUMERIC_GPU")
    kernel=None
    if value["gl_initialization_attempted"]:
        need(value["hia316_loaded"],"GPU_REQUIRES_ORIGINAL_NATIVE_FENCE")
        kernel=_cleanup_kernel(value.get("actual_dense_driver"),_spec)
    else:
        need(value["gl_ready_observed"] is False and all(k not in value for k in
             ("actual_dense_driver","runtime_profile","model_id","actual_gpu_forward_calls","effect_commits",
              "state_sha256","state_cursor")),"NO_INITIALIZATION_HAS_NO_MODEL_STATE")
    if "model_id" in value:
        ids,thread=c.model_identity(value,binding,summary["generation"],_spec)
        need(kernel is not None and kernel["dense_profile"]==ids["dense_profile"],"SAME_OWNER_DENSE_RUNTIME")
        for key,maximum in (("actual_gpu_forward_calls",2600),("effect_commits",40),("state_cursor",80)):
            need(integer(value.get(key)) and 0<=value[key]<=maximum,"BOUNDED_ORIGINAL_OWNER_"+key)
        need(digest(value.get("state_sha256")) and value["state_cursor"]==2*value["effect_commits"],
             "ORIGINAL_COMMIT_CURSOR")
    else:
        need(value["gl_ready_observed"] is False and all(k not in value for k in
             ("runtime_profile","actual_gpu_forward_calls","effect_commits","state_sha256","state_cursor")),
             "NO_OWNER_HAS_NO_COMMIT_STATE")
    ready_path="files/hcsn-model-runs-v1/"+summary["generation"]+"/LEASED-READY.json"
    ready=_optional_record(data,ready_path)
    if value["gl_ready_observed"]:need(ready is not None,"ORIGINAL_READY_REQUIRED")
    if ready is not None:
        ids,thread=c.model_identity(ready,binding,summary["generation"],_spec,value["owner_thread_id"])
        c.equal_fields(ready,{"stage":"ready_after_actual_shared_backend_initialization","numeric_probe_claimed":False,
          "numeric_state_committed":False,"actual_gpu_forward_calls":0,"effect_commits":0,"state_cursor":0,
          "state_sha256":c.initial_state_sha(ids["core_id"],_spec),"hia316_numeric_guard_calls":[0,1,0,0,0,0]},
          "ACTUAL_READY_IS_NOT_A_NUMERIC_SUCCESS")
        need(integer(ready.get("ready_elapsed_ms")) and integer(ready.get("request_deadline_elapsed_ms"))
             and journal["created_elapsed_ms"]<=ready["ready_elapsed_ms"]<ready["request_deadline_elapsed_ms"]
             <=binding["original_work_deadline"] and ready["ready_elapsed_ms"]<=value["ended_elapsed_ms"],
             "ACTUAL_READY_CLEANUP_TIME")
        c.dense_diagnostics(ready.get("actual_dense_driver"),ids,_spec,0,False)
    return {"schema":"hepta.leased-stem-controller-cleanup.v1","task_id":task,
      "model_generation":summary["generation"],"verified":True,"cleanup_known":True,
      "original_no_worker_sentinel":False,"receipt_sha256":summary["receipt_sha256"],
      "initialization_attempted":value["gl_initialization_attempted"],"ready_observed":value["gl_ready_observed"],
      "closed_dense_driver":kernel,"business_success_claimed":False,"inference_contract_verified":False,
      "serialized_evidence_grants_authority":False}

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
    profile=PROFILE;compute='gpu'
    need(control.get('cleanup_known') is True and control.get('active') is False
         and control.get('target_verified') is True,'ORIGINAL_CONTROLLER_SCOPE')
    need(data.get('runtime')==RUNTIME,'EXACT_316_RUNTIME')
    task = state.get('general_task_id')
    work = terminal.get('notally_tool_workflow')
    need(type(work) is dict and work.get('schema') == WORKFLOW_SCHEMA, 'WORKFLOW')
    binding = work.get('binding')
    need(type(binding) is dict and exact_id(work.get('workflow_id')), 'BINDING')
    target = identity['target']; journal = identity['raw_journal']
    expected = {'task_id':task,'generation':identity['generation'],
        'owner_sha256':state['instruction_sha256'],'target_sha256':target['wire_bytes_sha256'],
        'authorization_sha256':journal['authorization_sha256'],'owner_uid':10481,'target_user':10,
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
    return {'verified':True,'schema':'hepta.leased-stem-notally-controller-completion.v1','task_id':task,
        'workflow_id':wid,'parent_model_run_id':mid,'model_decisions':1,'accepted_tool_children':5,
        'owner_sha256':binding['owner_sha256'],'model_receipt_sha256':binding['model_receipt_sha256'],
        'title_sha256':sha(proposal['title']),'content_sha256':sha(proposal['content']),
        'physical_input_count':0,'model_reported_complete':False,'cleanup_proof_from_original_controller':True,
        'notally_edit_commits':edit_commits,'actual_edit_virtual_key_events_accepted':4,
        'proof_grants_input_or_cleanup_authority':False,'workflow_schema':WORKFLOW_SCHEMA,
        'model_source':model_source,'sources':paths_for(terminal,task)}

