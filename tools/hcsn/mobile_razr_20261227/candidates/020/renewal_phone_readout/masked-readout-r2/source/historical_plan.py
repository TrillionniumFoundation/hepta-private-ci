"""Build exact offline numerical events from the sealed historical corpus.

Only source-verified effects bind a prior candidate to a supervised coordinate.
The real action sequence is teacher-forced; no candidate is chosen by this new head.
"""
import hashlib,io,struct
import json
from phone_stem_contracts import VerifiedCorpus,Refused,need
ROLE={
 "create_note":("CREATE",21),"title_value":("TITLE",22),"body_value":("BODY",22),
 "reopen_exact_title":("REOPEN",21),"goal_verified":("FINISH",23),
 "dismiss_authentication":("DISMISS_AUTHENTICATION",21)}
KINDS={"candidate_batch":1,"effect":2,"terminal":3,"retired":4,"unknown":5}
def prepare(corpus):
    need(type(corpus) is VerifiedCorpus,"ACTUAL_SEALED_CORPUS_REQUIRED")
    complete=corpus.successful_episodes()
    need(len(complete)==1 and len(corpus.episodes())==2,"EXACT_AVAILABLE_EPISODE_PARTITION")
    buf=io.BytesIO();buf.write(b"HPSR0001")
    def integer(v):buf.write(struct.pack(">i",v))
    def long(v):buf.write(struct.pack(">q",v))
    def text(v):
        b=v.encode("utf-8");need(0<len(b)<=4096,"BOUNDED_PLAN_TEXT");integer(len(b));buf.write(b)
    integer(len(corpus.episodes()));episodes=[];candidates={};labels=[];source_events={}
    for identity in corpus.episodes():
        l=corpus.ledger(identity,historical_only=True)
        events=[l.encode(e) for e in corpus.events(identity)]
        train=identity in complete;pending=None
        text(identity);buf.write(struct.pack(">?",train));long(events[0]["original_deadline_ms"]);integer(len(events))
        for e in events:
            kind=e["kind"];adopt=-1;sign=e.get("receipt_input",0)
            source_events[e["event_id"]]={"episode_id":identity,"kind":kind,"original_elapsed_ms":e["original_elapsed_ms"],"source_evidence_sha256":e["source_evidence_sha256"]}
            if kind=="candidate_batch":
                pending=e
                for index,row in enumerate(e["candidate_rows"]):
                    key=e["event_id"]+":"+str(index)
                    need(key not in candidates,"UNIQUE_CANDIDATE_PLAN")
                    candidates[key]={"episode_id":identity,"event_id":e["event_id"],"row_index":index,
                       "legacy_role":row["legacy_role"],"legacy_selected":row["legacy_selected"],
                       "partition":"train" if train else "protect","supervision":None,
                       "unexecuted_is_not_negative":True,"original_numeric_source_sha256":row["source_numeric_sha256"],"original_graph_sha256":row["source_graph_sha256"]}
            elif kind in ("effect","terminal"):
                need(sign==1,"ONLY_PRESENT_ORIGINAL_SUCCESS_EFFECTS")
                ss=e["supervision"]
                if ss:
                    need(len(ss)==1 and pending is not None,"ONE_ORIGINAL_EFFECT_PER_SELECTED_CANDIDATE")
                    label=ss[0];role=e["semantic_role"]
                    need(role in ROLE and label["role"]==role and label["legacy_head_index"]==ROLE[role][1] and
                         label["label_kind"]=="verified_environment_effect" and
                         label["source_fact_sha256"] in e["source_evidence_sha256"],"ORIGINAL_EFFECT_LABEL_JOIN")
                    matches=[i for i,r in enumerate(pending["candidate_rows"]) if r["legacy_selected"] and r["legacy_role"]==ROLE[role][0]]
                    need(len(matches)==1,"EXACT_EXECUTED_PRECEDING_CANDIDATE")
                    adopt=matches[0];key=pending["event_id"]+":"+str(adopt)
                    target={"head":ROLE[role][1],"target":1.0,"fact_event_id":e["event_id"],
                        "fact_sha256":label["source_fact_sha256"],"semantic_role":role,
                        "candidate_key":key,"episode_id":identity,"partition":"train" if train else "protect",
                        "future_effect_not_in_candidate_x0":True,"model_output_used_as_target":False}
                    need(candidates[key]["supervision"] is None,"EFFECT_NOT_REUSED")
                    candidates[key]["supervision"]=target;labels.append(target);pending=None
                else:
                    need(kind=="effect" and e["semantic_role"]=="leave_created_editor" and pending is None,
                         "INTERNAL_BACK_NOT_MODEL_CLICK_TARGET")
            else:
                need(sign==0 and not e["supervision"] and e["receipt_features32"] is None,"NEUTRAL_HAS_NO_TARGET_OR_FACT")
                pending=None
            integer(e["ordinal"]);integer(KINDS[kind]);text(e["event_id"]);text(e.get("semantic_role") or "candidate")
            long(e["original_elapsed_ms"]);integer(adopt);integer(sign)
            if kind=="candidate_batch":
                integer(len(e["candidate_rows"]))
                for row in e["candidate_rows"]:
                    text(row["legacy_role"]);buf.write(struct.pack(">?",row["legacy_selected"]))
                    x=row["features32"];need(len(x)==32 and x[0]==0 and x[31]==1,"CANDIDATE_X0_NOT_INTENT")
                    buf.write(struct.pack(">32d",*x))
        need(pending is None,"ORIGINAL_EPISODE_CLOSED")
        episodes.append({"episode_id":identity,"partition":"train" if train else "protect",
            "original_complete_success":train,"whole_episode":True,"event_count":len(events)})
    need(len(candidates)==16 and len(labels)==6 and sum(x["partition"]=="train" for x in labels)==5,"EXACT_REAL_LABEL_INVENTORY")
    raw=buf.getvalue()
    plan={"schema":"hepta.phone-stem.masked-historical-plan.v1","episodes":episodes,
      "candidates":candidates,"source_events":source_events,"labels":labels,"training_target_count":5,"protection_only_effect_annotations":1,
      "binary_sha256":hashlib.sha256(raw).hexdigest(),"binary_bytes":len(raw),
      "feature_clock":"original elapsed milliseconds converted to seconds from the first episode observation; candidate siblings share last adopted parent",
      "state_rule":"adopt only the branch linked to the next source-verified original effect; then advance one isolated receipt event",
      "back_rule":"original internal BACK advances receipt only; no model CLICK supervision",
      "planning_and_retired_rule":"unverified candidate branches discarded without state adoption",
      "teacher_forced_historical_replay":True,"new_model_selected_actions":False,
      "independent_complete_success_holdout":0,"business_adoption_allowed":False}
    return raw,plan
def masked_targets(replay,plan,corpus):
    unused,expected=prepare(corpus)
    need(json.dumps(plan,sort_keys=True,allow_nan=False)==json.dumps(expected,sort_keys=True,allow_nan=False),
         "MASKED_PLAN_MUST_MATCH_ORIGINAL_SEALED_CORPUS")
    need(replay.get("pass") is True and replay.get("teacher_forced_historical_replay") is True and
         replay.get("input_sha256")==plan["binary_sha256"],"ACTUAL_REPLAY_PLAN_JOIN")
    features=[];targets=[];mask=[];protection=[];keys=[]
    for row in replay["rows"]:
        features.append(row["features71"]);y=[None]*28;m=[False]*28;p=[h not in (21,22,23) for h in range(28)]
        key=row["event_id"]+":"+str(row["row_index"]);keys.append(key)
        if row["kind"]=="candidate":
            need(key in plan["candidates"],"REPLAY_CANDIDATE_IN_PLAN")
            source=plan["candidates"][key]
            need(row["episode_id"]==source["episode_id"] and row["role"]==source["legacy_role"] and
                 row["legacy_selected"] is source["legacy_selected"],"REPLAY_CANDIDATE_IDENTITY")
            label=source["supervision"]
            if source["partition"]=="protect":p=[True]*28
            if label and label["partition"]=="train":
                y[label["head"]]=label["target"];m[label["head"]]=True
                p=[h!=label["head"] for h in range(28)]
        else:
            need(row["kind"]=="receipt" and row["receipt"]==1,"ONLY_REAL_RECEIPT_FEATURES")
            p=[True]*28
        targets.append(y);mask.append(m);protection.append(p)
    need(len(keys)==len(set(keys))==23 and sum(sum(m) for m in mask)==5,"EXACT_REPLAY_AND_TARGET_COUNT")
    need(sum(sum(p) for p in protection)==618 and sum(not a and not b for m,p in zip(mask,protection) for a,b in zip(m,p))==21,"EXPLICIT_REAL_PROTECTION_UNKNOWN_INVENTORY")
    return features,targets,mask,protection,keys
