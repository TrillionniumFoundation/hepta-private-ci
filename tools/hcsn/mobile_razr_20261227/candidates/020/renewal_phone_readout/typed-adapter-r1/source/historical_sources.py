"""Read only the two exact, already-retained phone episodes. No generic JSON authority."""
from pathlib import Path
import hashlib
import json
import math
from phone_stem_contracts import (
    _SEAL, Binding, Outcome, Refused, VerifiedCorpus, digest, float_hash,
    need, original_features, OLD_MODEL_SHA)

CORPUS_PIN = "045c1028e4dff94f762d82b02c69b8fe932f75876777f07181f6c1236c0ef0a8"
NOTES_SUMMARY = "66d4ab9ef5ac71c593bc7a5c097d807a264f608d2260d54f073a3c62027c10cb"
NOTES_ACCEPTANCE = "32491e7687d98e1d2770e9785d8848de23d727bcad75e5c7576b13965f073b4d"

def _json(raw):
    def bad(value):
        raise Refused("NONFINITE_JSON")
    try:
        return json.loads(raw, parse_constant=bad)
    except (UnicodeError, json.JSONDecodeError):
        raise Refused("ORIGINAL_JSON_REQUIRED")

def _read(root, original_root, spec, loaded, provenance):
    nominal = Path(spec.get("host_path", spec["path"]))
    try:
        relative = nominal.relative_to(original_root)
    except ValueError:
        raise Refused("SOURCE_OUTSIDE_ORIGINAL_TASK")
    actual = root / relative
    need(actual.is_file() and actual.resolve() == actual, "REGULAR_CANONICAL_SOURCE_REQUIRED")
    raw = actual.read_bytes()
    need(len(raw) == spec["bytes"] and hashlib.sha256(raw).hexdigest() == spec["sha256"],
         "ORIGINAL_SOURCE_SHA_CHANGED")
    key = str(relative)
    if key in loaded:
        need(loaded[key] == raw, "SOURCE_ALIAS_CHANGED")
    else:
        loaded[key] = raw
        provenance.append({"relative_path": key, "bytes": len(raw), "sha256": spec["sha256"]})
    return raw

def _same_scope(value, binding, authorization, display):
    expected = {"task_id": binding.task_id, "generation": binding.generation,
                "owner_sha256": binding.owner_sha256, "target_sha256": binding.target_sha256,
                "authorization_sha256": authorization, "display_id": display}
    need(type(value) is dict and all(type(value.get(k)) is type(v) and value[k] == v for k,v in expected.items()),
         "HISTORICAL_SCOPE_MISMATCH")

def _scope_observation(value, binding, authorization, display):
    _same_scope(value, binding, authorization, display)
    need(value.get("complete") is True and value.get("observation_alone_grants_input") is False,
         "COMPLETE_NONAUTHORIZING_OBSERVATION")
    need(type(value.get("started_elapsed_ms")) is int and type(value.get("finished_elapsed_ms")) is int and
         value["started_elapsed_ms"] <= value["finished_elapsed_ms"] < binding.original_deadline_ms,
         "OBSERVATION_ORIGINAL_TIME_BOUND")

def _numeric_candidates(events, forwards, task, runtime):
    candidates = [x for x in events if x["kind"] == "actual_hcsn_numeric_candidate"]
    forwards = sorted(forwards, key=lambda x: x[0]["sequence"])
    need(len(candidates) == len(forwards) > 0, "FORWARD_CANDIDATE_COUNT")
    pairs = {}
    for i, (c, (f, source_sha)) in enumerate(zip(candidates, forwards), 1):
        need(f["sequence"] == i and f["task_id"] == task and f["runtime_generation"] == runtime,
             "FORWARD_TASK_RUNTIME_SEQUENCE")
        need(f.get("model_sha256") == OLD_MODEL_SHA and c.get("checkpoint_sha256") == OLD_MODEL_SHA,
             "ORIGINAL_CHECKPOINT")
        need(f.get("cpu_fallback") is False and f.get("grants_action_authority") is False and
             f.get("state_committed_by_this_provider") is False, "NUMERIC_PROVIDER_NONAUTHORIZING")
        n = f["numeric"]
        for a,b in (("features","features"),("parent_state","state_before"),
                    ("next_state","state_after"),("heads","heads")):
            need(c[a] == n[b], "NUMERIC_ARRAY_JOIN")
        for a,b in (("features","input_sha256"),("state_before","state_before_sha256"),
                    ("state_after","state_after_sha256"),("heads","heads_sha256")):
            need(float_hash(n[a]) == n[b], "NUMERIC_ARRAY_SHA")
        original_features(c["features"])
        need(len(c["parent_state"]) == len(c["next_state"]) == 64 and len(c["heads"]) == 28,
             "LEGACY_NUMERIC_STATE_HEAD_SHAPE")
        need(c.get("same_parent_state_for_all_candidates") is True and c.get("grants_input_authority") is False,
             "COUNTERFACTUAL_NOT_AUTHORITY")
        pairs[id(c)] = (source_sha, float_hash(c["parent_state"]))
    return candidates, pairs

def _batch(items, observation, binding, authorization, display, pairs, evidence):
    _scope_observation(observation, binding, authorization, display)
    need(len(items) >= 2 and sum(x.get("selected") is True for x in items) == 1,
         "ONE_LEGACY_SELECTED_PER_BATCH")
    need(len({pairs[id(x)][1] for x in items}) == 1, "SAME_PARENT_CANDIDATES")
    rows = []
    for item in items:
        need(item["observation_id"] == observation["observation_id"] and
             item["graph_sha256"] == observation["graph_sha256"], "CANDIDATE_OBSERVATION_JOIN")
        need(observation["finished_elapsed_ms"] < item["original_deadline_elapsed_ms"] <=
             min(binding.original_deadline_ms, observation["finished_elapsed_ms"] + 1500),
             "CANDIDATE_ORIGINAL_DEADLINE")
        selected = item.get("selected", False)
        need(type(selected) is bool, "SELECTED_FLAG_TYPE")
        role = item.get("candidate_role", item.get("role"))
        need(type(role) is str, "ORIGINAL_TYPED_ROLE")
        rows.append((original_features(item["features"]), role, selected,
            pairs[id(item)][0], pairs[id(item)][1], observation["graph_sha256"]))
    return {"kind":"candidate_batch","elapsed_ms":observation["finished_elapsed_ms"],
        "event_id":digest(["candidate",binding.episode_id,observation["observation_id"]]),
        "rows":tuple(rows), "evidence_sha256":tuple(evidence)+tuple(pairs[id(x)][0] for x in items)}

def _fact(binding, kind, outcome, role, time, evidence, *, source_key, head=None):
    need(type(time) is int and 0 <= time < binding.original_deadline_ms, "FACT_ORIGINAL_DEADLINE")
    labels = []
    if head is not None:
        need(outcome is Outcome.VERIFIED_SUCCESS, "NO_UNVERIFIED_ACTION_LABEL")
        labels.append({"label_kind":"verified_environment_effect","legacy_head_index":head,
            "role":role,"source_fact_sha256":evidence[0]})
    return {"kind":kind,"outcome":outcome,"semantic_role":role,"elapsed_ms":time,
            "event_id":digest([binding.episode_id,kind,source_key]),
            "evidence_sha256":tuple(evidence),"supervision":tuple(labels)}

def _verify_notes(summary, acceptance, work, terminal, originals, forwards, source_sha):
    """Uses the pinned independent 312-check acceptance, plus exact effect joins."""
    need(summary.get("historical_business_effects_verified") is True and
         acceptance.get("historical_business_effects_verified") is True,
         "ORIGINAL_HISTORICAL_ACCEPTANCE_REQUIRED")
    need(acceptance.get("current_input_admission_verified") is False and
         acceptance.get("grants_input_or_cleanup_authority") is False and
         acceptance.get("original_receipts_rewritten") is False and
         acceptance.get("controller_modified") is False, "HISTORICAL_ONLY_BOUNDARY")
    need(acceptance.get("original_files_verified") == 43 and acceptance.get("checks_passed") == 312,
         "ORIGINAL_ACCEPTANCE_SCOPE")
    need(summary["host_verification"]["unmodified_C18_pure_helpers"] ==
         ["validate_hcsn_model","original_literal_fields","validate_notally_edit (2)","readback (2)"],
         "ORIGINAL_HELPERS_RETAINED")
    need(summary["original_live_consumer"]["accepted"] is False and
         summary["original_live_consumer"]["error"] == "HCSN_NOTE_PROOF_ORIGINAL_CONTROLLER_SCOPE",
         "ORIGINAL_LIVE_REJECTION_RETAINED")
    b = work["binding"]
    binding = Binding(digest(["notes",b["task_id"]]), b["task_id"], b["owner_sha256"],
        b["generation"], b["runtime_generation"], b["target_sha256"], b["original_work_deadline"])
    for k in ("task_id","owner_sha256","generation","runtime_generation","target_sha256"):
        need(acceptance[k] == getattr(binding,k), "NOTES_ACCEPTANCE_IDENTITY")
    need(work.get("goal_verified") is True and terminal.get("goal_verified") is True and
         terminal.get("tool_workflow_complete") is True and terminal.get("cleanup_known") is True,
         "NOTES_REAL_TERMINAL_GOAL")
    need(work.get("external_model_used") is False and work.get("physical_input_count") == 0,
         "NOTES_LOCAL_BACKGROUND_SCOPE")
    children=work["children"]; accepted=acceptance["children"]
    need(len(children)==len(accepted)==5, "NOTES_EXACT_FIVE_CHILDREN")
    events=work["hcsn_policy"]["events"]
    candidates,pairs=_numeric_candidates(events,forwards,binding.task_id,binding.runtime_generation)
    need(len(candidates)==12 and work["hcsn_policy"]["phase_decisions"]==6, "NOTES_NUMERIC_COUNTS")
    base="files/general-app-v1/"+binding.task_id+"/"
    def original(name):
        need(base+name in originals,"NOTES_ORIGINAL_FILE_MISSING")
        return originals[base+name]
    empty=hashlib.sha256(b"").hexdigest()
    title=hashlib.sha256(acceptance["title"].encode()).hexdigest()
    body=hashlib.sha256(acceptance["content"].encode()).hexdigest()
    expected=[("click","create_note",False,True,empty,empty,21),
              ("type","title_value",False,True,title,empty,22),
              ("type","body_value",False,True,title,body,22),
              ("back","leave_created_editor",True,False,empty,empty,None),
              ("click","reopen_exact_title",False,True,title,body,21)]
    result=[]; effect_count=0; seen_attempts=set(); last_state=None
    i=0
    while i<len(events):
        e=events[i]
        if e["kind"]=="actual_hcsn_numeric_candidate":
            group=[e];i+=1
            while i<len(events) and events[i]["kind"]=="actual_hcsn_numeric_candidate" and events[i]["observation_id"]==e["observation_id"]:
                group.append(events[i]);i+=1
            observation,obs_sha=original("observation-"+e["observation_id"]+".json")
            result.append(_batch(group,observation,binding,b["authorization_sha256"],b["display_id"],
                                 pairs,[source_sha,obs_sha,NOTES_ACCEPTANCE]))
            continue
        if e["kind"]=="independent_effect_readback":
            idx=e["child_index"]
            need(type(idx) is int and idx==effect_count+1 and 1<=idx<=5,"NOTES_EFFECT_ORDER")
            childrec=children[idx-1]; child=childrec["child"]; receipt=childrec["returned_receipt"]
            att=accepted[idx-1]; action,role,home,editor,th,ch,head=expected[idx-1]
            need(child["child_index"]==idx and child["semantic_role"]==role and child["action"]==action and
                 e["child_id"]==child["child_id"],"NOTES_CHILD_ROLE_JOIN")
            actual_receipt,receipt_sha=original("attempt-"+receipt["attempt_id"]+".result.json")
            need(actual_receipt==receipt and receipt_sha==childrec["returned_receipt_sha256"]==
                 e["accepted_dispatch_sha256"]==att["receipt_sha256"],"NOTES_ACCEPTED_EFFECT_SHA")
            _same_scope(receipt,binding,b["authorization_sha256"],b["display_id"])
            need(receipt.get("accepted") is True and receipt.get("dispatch_attempted") is True and
                 receipt.get("physical_input") is False and "error" not in receipt and
                 receipt["attempt_id"]==att["attempt_id"] and receipt["attempt_id"] not in seen_attempts,
                 "NOTES_ACCEPTED_EFFECT_OR_DUPLICATE")
            seen_attempts.add(receipt["attempt_id"])
            frame=e["actual_observation"]; observation,obs_sha=original("observation-"+frame["observation_id"]+".json")
            _scope_observation(observation,binding,b["authorization_sha256"],b["display_id"])
            need(e.get("verified") is True and frame["graph_sha256"]==observation["graph_sha256"] and
                 frame["started_elapsed_ms"]==observation["started_elapsed_ms"] and
                 frame["completed_elapsed_ms"]==observation["finished_elapsed_ms"] and
                 receipt["finished_elapsed_ms"]<=frame["started_elapsed_ms"],"NOTES_FRESH_EFFECT_JOIN")
            need(frame["home"] is home and frame["editor"] is editor and
                 frame["title_sha256"]==th and frame["content_sha256"]==ch,"NOTES_EFFECT_FIELD_HASHES")
            need(e.get("numeric_state_committed") is (idx!=4),"NOTES_BACK_NOT_MODEL_CLICK")
            if idx!=4:
                selected=[x for x in candidates if x["observation_id"]==child["source_observation_id"] and x.get("selected") is True]
                need(len(selected)==1 and float_hash(selected[0]["next_state"])==e["state_sha256"],
                     "NOTES_EFFECT_SELECTED_STATE")
                last_state=e["state_sha256"]
            else:
                need(last_state==e["state_sha256"],"NOTES_BACK_STATE_UNCHANGED")
            result.append(_fact(binding,"effect",Outcome.VERIFIED_SUCCESS,role,frame["completed_elapsed_ms"],
                [receipt_sha,obs_sha,source_sha,NOTES_ACCEPTANCE],source_key=receipt["attempt_id"],head=head))
            effect_count+=1
        else:
            need(e["kind"]=="original_tool_internal_save_and_leave","NOTES_UNRECOGNIZED_EVENT")
        i+=1
    need(effect_count==5,"NOTES_EFFECT_COUNT")
    need(acceptance["model_verification"]["final_state_commit_after_goal"] is True,
         "NOTES_VERIFIED_FINAL_COMMIT")
    final=acceptance["readbacks"]
    need(len(final)==2 and final[-1]["kind"]=="task_final","NOTES_TWO_FINAL_READBACKS")
    result.append(_fact(binding,"terminal",Outcome.VERIFIED_SUCCESS,"goal_verified",
        final[-1]["finished_elapsed_ms"],[original("RESULT.json")[1],final[-1]["sha256"],NOTES_ACCEPTANCE],
        source_key=final[-1]["observation_id"],head=23))
    return binding,result

def _verify_jd(work, terminal, originals, forwards, workflow_sha):
    """Historical auth-close witness only. It does not certify the failed JD goal."""
    base="files/general-app-v1/"+work["task_id"]+"/"
    def original(name):
        need(base+name in originals,"JD_ORIGINAL_FILE_MISSING")
        return originals[base+name]
    ev=work["events"]
    commits=[x for x in ev if x["kind"]=="verified_effect_numeric_commit"]
    returned=[x for x in ev if x["kind"]=="original_dispatch_returned"]
    fresh=[x for x in ev if x["kind"]=="fresh_effect_read"]
    retired=[x for x in ev if x["kind"]=="unclaimed_home_proposal_retired_for_new_round"]
    need(len(commits)==len(returned)==len(fresh)==len(retired)==1,"JD_EXACT_AUTH_PREFIX_AND_RETIREMENT")
    r=retired[0]
    binding=Binding(digest(["jd",work["task_id"]]),work["task_id"],work["owner_sha256"],
        work["generation"],work["runtime_generation"],work["target_sha256"],r["original_work_deadline_elapsed_ms"])
    need(work.get("authentication_performed") is False and work.get("goal_verified") is False and
         work.get("external_model_used") is False and work.get("old_llm_used") is False and
         work.get("actual_gpu_forward_calls")==4 and work.get("typed_numeric_decisions")==2,
         "JD_ACTUAL_PARTIAL_SCOPE")
    need(terminal.get("goal_verified") is False and terminal.get("cleanup_known") is True,
         "JD_FAILED_GOAL_NOT_NEGATIVE_EFFECT")
    candidates,pairs=_numeric_candidates(ev,forwards,binding.task_id,binding.runtime_generation)
    need(len(candidates)==4,"JD_FOUR_CANDIDATES")
    commit=commits[0];ret=returned[0]
    receipt,receipt_sha=original("attempt-"+ret["attempt_id"]+".result.json")
    source,source_sha=original("observation-"+candidates[0]["observation_id"]+".json")
    after,after_sha=original("observation-"+commit["observation_id"]+".json")
    authorization=receipt["authorization_sha256"];display=work["display_id"]
    _same_scope(receipt,binding,authorization,display)
    _scope_observation(source,binding,authorization,display)
    _scope_observation(after,binding,authorization,display)
    need(ret["receipt"]==receipt and ret["receipt_sha256"]==receipt_sha==commit["accepted_receipt_sha256"],
         "JD_RETURN_COMMIT_BYTES")
    need(receipt.get("accepted") is True and receipt.get("dispatch_attempted") is True and
         receipt.get("physical_input") is False and "error" not in receipt and
         receipt.get("action")=="click" and receipt.get("model_issued") is True and
         receipt.get("actor_kind")=="hcsn_numeric_typed_proposal" and
         receipt.get("replay_allowed") is False,"JD_ORIGINAL_ACCEPTED_CLICK")
    need(candidates[0].get("selected") is True and candidates[0]["role"]=="DISMISS_AUTHENTICATION" and
         candidates[0]["selected_head_index"]==21 and candidates[0]["model_run_id"]==
         ret["model_run_id"]==receipt["model_run_id"]==commit["model_run_id"],"JD_AUTH_NUMERIC_ORIGIN")
    proposal,proposal_sha=original("hcsn-jd-proposal-"+receipt["model_run_id"]+".json")
    need(proposal_sha==receipt["model_receipt_sha256"]==ret["proposal_sha256"] and
         proposal["selected_numeric_candidate"]==candidates[0],"JD_PROPOSAL_EXACT_SHA")
    need(commit["verified_effect_attempt_id"]==receipt["attempt_id"] and
         commit["role"]=="DISMISS_AUTHENTICATION" and commit.get("numeric_state_committed") is True and
         float_hash(candidates[0]["next_state"])==commit["state_sha256"] and
         candidates[0]["next_state"]==candidates[2]["parent_state"],"JD_VERIFIED_STATE_COMMIT")
    need(receipt["observation_id"]==source["observation_id"] and
         receipt["source_graph_sha256"]==source["graph_sha256"],"JD_SOURCE_JOIN")
    own=receipt["window_ownership"]; final=receipt["final_input_read"]
    need(final.get("complete") is True and final.get("freshness_ms")==2500 and
         final.get("freshness_origin")=="actual_final_read_start" and
         final.get("complete_graph_equality_required") is True and
         final.get("target_continuity")=="unchanged_complete_graph" and
         final.get("proof_renewed") is False and final.get("input_or_model_replayed") is False and
         final.get("graph_reads")==1,"JD_ORIGINAL_FINAL_INPUT_GUARDS")
    need(final["expected_graph_sha256"]==final["graph_sha256"]==source["graph_sha256"] and
         final["expected_window_set_sha256"]==final["window_set_sha256"]==source["window_set_sha256"] and
         final["original_window_ownership"]==own,"JD_FINAL_INPUT_GRAPH_OWNERSHIP_JOIN")
    need(own["generation"]==binding.generation and own["target_identity_sha256"]==binding.target_sha256 and
         own["display_id"]==display and own["window_id"]==receipt["window_id"]==source["window_id"] and
         own["task_id"]==receipt["task_id_android"]==source["task_id_android"]==after["task_id_android"] and
         own["user_id"]==10 and own["user_serial"]==10 and own["full_uid"]==1010487 and
         own.get("serialized_token_is_authority") is False and own.get("grants_action_authority") is False,
         "JD_OWNED_UID_DISPLAY_TASK")
    need(source["finished_elapsed_ms"]<=final["original_observation_finished_elapsed_ms"]<=
         final["started_elapsed_ms"]<=final["finished_elapsed_ms"]<final["read_deadline_elapsed_ms"]<=
         min(final["original_preparation_deadline_elapsed_ms"],own["expires_elapsed_ms"],binding.original_deadline_ms) and
         final["finished_elapsed_ms"]-final["started_elapsed_ms"]<2500 and
         final["finished_elapsed_ms"]<=receipt["finished_elapsed_ms"]<=after["started_elapsed_ms"],
         "JD_ORIGINAL_CLOCK_NO_RENEWAL")
    for observation,truth in ((source,True),(after,False)):
        auth=observation["ordinary_authentication_surface_restriction"]
        ro=observation["read_only_authentication_restriction"]
        _same_scope(auth,binding,authorization,display)
        need(auth.get("authentication_page") is truth and ro.get("authentication_page") is truth and
             ro.get("authentication_performed") is False and auth["package"]=="com.jingdong.app.mall" and
             auth["profile_user_id"]==10 and auth["full_uid"]==1010487 and
             auth["window_id"]==observation["window_id"] and auth["task_id_android"]==observation["task_id_android"] and
             auth["graph_sha256"]==ro["graph_sha256"]==observation["graph_sha256"] and
             auth["window_set_sha256"]==ro["window_set_sha256"]==observation["window_set_sha256"] and
             auth.get("grants_action_authority") is False and ro.get("grants_action_authority") is False,
             "JD_AUTH_SCOPE_AND_FRESH_FALSE")
    node_id=receipt["proposed_node_id"]
    nodes=[n for n in source["nodes"] if n["id"]==node_id]
    need(len(nodes)==1 and source["ordinary_authentication_surface_restriction"]["observed_dismiss_nodes"]==[node_id]
         and source["read_only_authentication_restriction"]["observed_dismiss_nodes"]==[node_id],
         "JD_UNIQUE_REAL_DISMISS")
    n=nodes[0]
    need(n.get("visible") is True and n.get("enabled") is True and n.get("clickable") is True and
         n.get("editable") is False and n.get("password") is False and n.get("description")=="关闭" and
         n.get("resource")=="com.jd.lib.login.feature:id/fu" and n["window"]==source["window_id"],
         "JD_REAL_CLOSE_NODE")
    fa=final["ordinary_authentication_surface_restriction"];_same_scope(fa,binding,authorization,display)
    need(fa.get("authentication_page") is True and fa["observed_dismiss_nodes"]==[node_id] and
         fa["graph_sha256"]==source["graph_sha256"] and fa["full_uid"]==1010487,
         "JD_FINAL_AUTH_DISMISS_PROOF")
    need(fresh[0]["expected_effect"]=="DISMISS_AUTHENTICATION" and fresh[0]["effect_readback_condition"] is True and
         fresh[0]["observation_id"]==after["observation_id"] and fresh[0]["graph_sha256"]==after["graph_sha256"],
         "JD_FRESH_EFFECT_EVENT")
    for k in ("claim_stamp_seen","retired_proposal_dispatch_attempted","numeric_state_committed",
              "input_replayed","old_proposal_deadline_extended","dispatch_gate_replaced",
              "task_or_lease_replaced","serialized_evidence_grants_authority"):
        need(r.get(k) is False,"JD_UNCLAIMED_RETIREMENT_BOUNDARY")
    need(r.get("old_pending_retired") is True and r.get("live_gate_unchanged") is True and
         r["model_run_id"]==candidates[2]["model_run_id"] and r["observation_id"]==after["observation_id"] and
         r["retired_proposal_action_attempts"]==
         r["retired_proposal_consumed_attempts"]==0 and r["maximum_retirements"]==1 and
         r["numeric_state_sha256"]==commit["state_sha256"],"JD_RETIREMENT_IS_NOT_INPUT_FAILURE")
    result=[_batch(candidates[:2],source,binding,authorization,display,pairs,[workflow_sha,source_sha,proposal_sha]),
        _fact(binding,"effect",Outcome.VERIFIED_SUCCESS,"dismiss_authentication",after["finished_elapsed_ms"],
              [receipt_sha,after_sha,workflow_sha],source_key=receipt["attempt_id"],head=21),
        _batch(candidates[2:],after,binding,authorization,display,pairs,[workflow_sha,after_sha]),
        _fact(binding,"retired",Outcome.RETIRED_UNCLAIMED,"open_search_not_dispatched",r["retired_elapsed_ms"],
              [workflow_sha],source_key=r["retirement_id"])]
    last=[x for x in ev if x["kind"]=="fresh_home_new_round_read"]
    need(len(last)==1 and last[0].get("numeric_state_committed") is False,"JD_NO_POST_RETIRE_COMMIT")
    failed,failed_sha=original("observation-"+last[0]["observation_id"]+".json")
    _scope_observation(failed,binding,authorization,display)
    result.append(_fact(binding,"unknown",Outcome.UNKNOWN,"workflow_stopped_without_query_effect",
        failed["finished_elapsed_ms"],[failed_sha,workflow_sha,original("RESULT.json")[1]],
        source_key=last[0]["observation_id"]))
    return binding,result

def load_corpus(root, manifest_path):
    root=Path(root).resolve(strict=True);manifest_path=Path(manifest_path)
    raw=manifest_path.read_bytes()
    need(hashlib.sha256(raw).hexdigest()==CORPUS_PIN,"TRUSTED_CORPUS_MANIFEST_REQUIRED")
    spec=_json(raw);original_root=Path(spec["original_root"])
    need(spec["schema"]=="hepta.phone-stem.audited-corpus-source-pins.v1","CORPUS_SCHEMA")
    loaded={};provenance=[];refs={}
    for key,item in spec["sources"].items():
        refs[key]=_read(root,original_root,item,loaded,provenance)
    summary=_json(refs["notes_summary"]);acceptance=_json(refs["notes_acceptance"])
    need(summary["full_acceptance"]["sha256"]==NOTES_ACCEPTANCE and
         spec["sources"]["notes_summary"]["sha256"]==NOTES_SUMMARY,"PINNED_HISTORICAL_ACCEPTANCE_CHAIN")
    originals={}
    for item in acceptance["original_files"]:
        b=_read(root,original_root,item,loaded,provenance)
        originals[item["path"]]=(_json(b),item["sha256"])
    for item in acceptance["pinned_inputs_and_consumers"]:
        _read(root,original_root,item,loaded,provenance)
    ntask=acceptance["task_id"];nbase="files/general-app-v1/"+ntask+"/"
    # Locate by exact schema rather than inventing a filename.
    works=[v for p,v in originals.items() if p.startswith(nbase) and v[0].get("schema")=="hepta.notally-write-workflow.v1"]
    need(len(works)==1,"ONE_ORIGINAL_NOTES_WORKFLOW")
    work,wsha=works[0];terminal=originals[nbase+"RESULT.json"][0]
    forwards=[v for p,v in originals.items() if v[0].get("stage")=="gpu_forward_completed" and v[0].get("task_id")==ntask]
    nb,ne=_verify_notes(summary,acceptance,work,terminal,originals,forwards,wsha)
    joriginal={}
    for item in spec["jd_originals"]:
        b=_read(root,original_root,item,loaded,provenance);joriginal[item["logical"]]=(_json(b),item["sha256"])
    jw=[v for p,v in joriginal.items() if p.endswith("/hcsn-jd-query.json")]
    need(len(jw)==1,"ONE_ORIGINAL_JD_WORKFLOW")
    jw,jsha=jw[0];jbase="files/general-app-v1/"+jw["task_id"]+"/"
    forwards=[v for p,v in joriginal.items() if v[0].get("stage")=="gpu_forward_completed" and v[0].get("task_id")==jw["task_id"]]
    jb,je=_verify_jd(jw,joriginal[jbase+"RESULT.json"][0],joriginal,forwards,jsha)
    corpus=VerifiedCorpus(_SEAL,provenance)
    corpus._add(_SEAL,nb,ne,True);corpus._add(_SEAL,jb,je,False)
    return corpus
