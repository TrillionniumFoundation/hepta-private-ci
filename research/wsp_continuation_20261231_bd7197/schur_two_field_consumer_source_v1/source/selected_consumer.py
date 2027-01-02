"""Two fixed completed same12 fields; original saved designs and unchanged C.score."""
import hashlib
import math
from consumer_io import need,digest,loads,archive,small_npz,npy_payload,records,finite_hex
from label_gate import project,train_before_labels
from metric_helpers import add,score_once,score_value,summaries,contrast
ARMS=("ORIGINAL_JOINT","ORIGINAL_INDEPENDENT","GAUSSIAN_MARGINAL_ONLY","GAUSSIAN_INDEPENDENT","GAUSSIAN_JOINT_PUSHFORWARD")
FAMILIES=("markov_iid","markov_high_hazard")
SAVED_PREFIX="package/actual_once/science/"
SAVED_PRED={"bytes":1518389,"sha256":"6a69121868420527a6c1a978403357de0fd6c6d5c421959570bbc70663a8cca4"}
SAVED_EVAL={"bytes":156110,"sha256":"986a8179366f62120daca9d0e15cd834a03f5bb299e36a41fbb7bd0b2f881f0a"}
SAVED_SEAL={"bytes":2821,"sha256":"4cf74101e8ab737dd9787b8dfb54f224293070503b6342471fecbc7df965c90a"}
Q_PIN="e6807c20d377c5b8417056df2a90205b1be6e2219e8d7146f6c83d89b59c3b2d"
NEW=("hcsn_schur_direct","hcsn_schur_bp128")
FIELD_ROLES=("direct","bp")
BASE=("hcsn_parent","hcsn_nonnegative_residual","hcsn_mixed_sign_control")
METHODS=BASE+NEW
PAIRS=((NEW[0],NEW[1]),)+tuple((n,b) for n in NEW for b in BASE)
PINS={
 "stage_a":{"bytes":748086,"sha256":"6c747e1ead028d99149c8f07c973f98a334c51864f9c63efcbbf62f9bc74935e"},
 "exposed64":{"bytes":2618199,"sha256":"2ca2d20286aec256cd675d6f01577b477de5d5dfe03f850033d267adf83236dc"},
 "direct":{"bytes":384,"sha256":"94b763194d300b531f424dc9cbc9ed28ffe2ae17566aecd256463b1e49901ccf"},
 "bp":{"bytes":384,"sha256":"45f7fc9d9c900193e0d15f38dfe9d84dba60e2c7e555ef10a804ffb55292fea6"}}
BASE_FIELDS={
 "hcsn_parent":("POSTERIOR_FIELDS.npz","hcsn_prior.npy","e003236f2fa032efb1db42c48a240243e7f4369ff77161ad1554c90fae6f87f5"),
 "hcsn_nonnegative_residual":("HCSN_FIELDS.npz","hcsn_joint_candidate.npy","3dfc665db84401ec4be1fa951dea92995fb979526baad6a189a269b7d065b4ff"),
 "hcsn_mixed_sign_control":("POSTERIOR_FIELDS.npz","hcsn_posterior_probe.npy","d6da1a416a44e6f2fa7817b587db7cb6643c78e84f2d2291a33ea6c55d0df8cd")}
SCHEMA="hepta.schur-two-field-consumer."
def rows_project(raw,count,keys):
    lines=raw.splitlines(keepends=True)
    need(len(lines)==count and all(s.endswith(b"\n") and len(s)<=65536 for s in lines),"EXACT_CACHED_ROWS")
    return tuple(project(s,frozenset(keys)) for s in lines)

def bound_inputs(raws,np,guard,ledger,cache_requirement):
    need(set(raws)==set(PINS)|{"baseline_cache"},"EXACT_SAVED_SCIENCE_INPUTS")
    need(all(digest(raws[k])==d for k,d in PINS.items()),"FIXED_PREQUALITY_PAYLOAD_AND_DATA")
    guard();stage=archive(raws["stage_a"],count=30,byte_cap=8<<20)
    exposed=archive(raws["exposed64"],count=151,byte_cap=12<<20)
    cache=archive(raws["baseline_cache"],count=len(cache_requirement["members"]),byte_cap=8<<20)
    need(set(cache)==set(cache_requirement["members"]) and all(
        digest(cache[n])==d for n,d in cache_requirement["members"].items()),"FROZEN_BASELINE_MEMBER_BYTES")
    add(ledger,"stage_archive_members_crc",30);add(ledger,"exposed_archive_members_crc",151)
    add(ledger,"baseline_archive_members_crc",len(cache))
    descriptors=loads(stage["inputs/INPUT_DESCRIPTORS.json"])
    data={n:stage["inputs/"+n] for n in descriptors["data"]}
    need(len(data)==9 and all(digest(data[n])==d for n,d in descriptors["data"].items()),"ORIGINAL_NINE_INPUTS")
    train,train_raw,expanded=train_before_labels(data["TRAIN_EPISODES.jsonl.gz"])
    add(ledger,"train_feature_only_projected_rows",384)
    qraw=npy_payload(data["POSTERIOR_JOINT.npy"],(384,24),"<f8")
    need(hashlib.sha256(qraw).hexdigest()==Q_PIN,"STORED_Q_BYTES")
    q=np.frombuffer(qraw,dtype="<f8").reshape(384,24)
    need(bool(np.isfinite(q).all()) and bool((q>0).all()),"FINITE_STORED_Q")
    q.flags.writeable=False;add(ledger,"q_feature_F64_decodes",9216)
    base_raw={}
    archives={n:small_npz(data[n]) for n in ("POSTERIOR_FIELDS.npz","HCSN_FIELDS.npz")}
    for name,(z,n,sha) in BASE_FIELDS.items():
        b=npy_payload(archives[z][n],(2,48),"<f4")
        need(digest(b)==dict(bytes=384,sha256=sha),"FROZEN_BASELINE_FIELD_BYTES")
        base_raw[name]=b;add(ledger,"baseline_field_payloads_hash_checked")
    fields={};field_bytes={}
    for name,role in zip(NEW,FIELD_ROLES):
        guard();b=raws[role];a=np.frombuffer(b,dtype="<f4").reshape(2,48)
        need(bool(np.isfinite(a).all()) and bool(np.array_equal(a[0],-a[1])),"FINITE_ANTISYMMETRIC_FIXED_FIELD")
        need(bool((a[1,24::2]>=0).all()) and bool(np.array_equal(a[1,24::2],-a[1,25::2])),
             "TWELVE_CANONICAL_NONNEGATIVE_POSTERIOR_COEFFICIENTS")
        current=base_raw["hcsn_nonnegative_residual"]
        need(b[:96]==current[:96] and b[192:288]==current[192:288],"OLD48_PHYSICAL_WORDS_UNCHANGED")
        a.flags.writeable=False;fields[name]=a;field_bytes[name]=b
        add(ledger,"new_F32_field_word_decodes",96)
    old=loads(data["ORIGINAL_CONSTRAINTS.json"]);fit=loads(data["POSTERIOR_FIT_RESULT.json"])
    o,f=old["probes"]["hcsn"],fit["probes"]["hcsn"]
    keys=("constraint_row_indices","constraint_row_ids","constraint_signs","constraint_roles","required_margins")
    need(all(type(o[k]) is list and len(o[k])==354 for k in keys),"ORIGINAL_354_GUARDS")
    for a,b in (("constraint_row_indices","old_constraint_row_indices"),("constraint_row_ids","old_constraint_row_ids"),
                ("constraint_signs","constraint_signs"),("constraint_roles","constraint_roles"),("required_margins","required_margins")):
        need(o[a]==f[b],"ORIGINAL_GUARD_SOURCE_EQUALITY")
    ids=o["constraint_row_indices"];rids=o["constraint_row_ids"]
    need(all(type(i) is int and 0<=i<384 for i in ids) and len(set(ids))==len(set(rids))==354
         and [train[i]["row_id"] for i in ids]==rids,"PROTECTED_ROW_IDENTITIES")
    need(o["selected_seeds"]==[12010000,12010004,12010007,12010010]
         and 24220104 in rids and 24220105 in rids,"ORIGINAL_TRAIN_SELECTION_NOT_NEW_HOLDOUT")
    guards={}
    for i,rid,sign,role,margin in zip(*(o[k] for k in keys)):
        need(type(sign) is int and sign in (-1,1) and type(role) is str and 0<len(role)<=128
             and type(margin) in (int,float) and math.isfinite(float(margin)) and margin>=0,"GUARD_METADATA_TYPES")
        guards[i]=dict(row_id=rid,sign=sign,role=role,required_margin_hex=float(margin).hex())
    add(ledger,"protected_row_metadata",354)
    for name,pin in (("PREDICTION_ROWS.jsonl",SAVED_PRED),("EVALUATION_ROWS.jsonl",SAVED_EVAL),("PREDICTION_SEAL.json",SAVED_SEAL)):
        need(digest(exposed[SAVED_PREFIX+name])==pin,"ORIGINAL_EXPOSED_TABLE_PIN")
    pred=rows_project(exposed[SAVED_PREFIX+"PREDICTION_ROWS.jsonl"],64,("schema","flow","label_access","old_features","designs"))
    old_train=rows_project(cache["TRAIN_PREDICTIONS.jsonl"],384,("schema","index","row_id","design_sha256"))
    old_exposed=rows_project(cache["EXPOSED_PREDICTIONS.jsonl"],64,("schema","index","flow","design_sha256"))
    add(ledger,"exposed_feature_only_projected_rows",64);add(ledger,"baseline_prediction_identity_only_projected_rows",448)
    return dict(train=train,train_raw=train_raw,q=q,fields=fields,field_bytes=field_bytes,protection=guards,
        exposed_predictions=pred,exposed_eval_raw=exposed[SAVED_PREFIX+"EVALUATION_ROWS.jsonl"],cache=cache,
        baseline_train_identity=old_train,baseline_exposed_identity=old_exposed,expanded_train_bytes=expanded)

def predict(ctx,np,score,guard,tw,xw,ledger):
    need(not ledger.get("prediction_started"),"NO_PREDICTION_REENTRY");ledger["prediction_started"]=True
    for i,row in enumerate(ctx["train"]):
        guard();old=row["features"]["hcsn"]
        need(type(old) is list and len(old)==24 and all(type(v) in (int,float) and math.isfinite(float(v)) for v in old),"OLD24")
        h=np.r_[np.asarray(old,dtype=np.float64),ctx["q"][i]]
        need(h.shape==(48,) and bool(np.isfinite(h).all()),"FIXED_TRAIN_DESIGN")
        design=hashlib.sha256(h.tobytes()).hexdigest();identity=ctx["baseline_train_identity"][i]
        need(identity["schema"]=="hepta.fixed-field-consumer.train-prediction.v1" and identity["index"]==i
             and identity["row_id"]==row["row_id"] and identity["design_sha256"]["hcsn"]==design,"SAME_OLD_BASELINE_TRAIN_DESIGN")
        add(ledger,"train_old24_F64_decodes",24);add(ledger,"baseline_feature_hash_equalities")
        scores={name:score_once(ctx["fields"][name],h,score,guard,ledger) for name in NEW}
        tw.append(dict(schema=SCHEMA+"train-prediction.v1",index=i,row_id=row["row_id"],split="train",
            scores=scores,design_sha256=design,protection=ctx["protection"].get(i),label_decoded=False))
        add(ledger,"train_prediction_rows_written")
    for flow,row in enumerate(ctx["exposed_predictions"]):
        guard();need(row["schema"]=="hepta.representation48.prediction-row.v1" and type(row["flow"]) is int
            and row["flow"]==flow and row["label_access"] is False and set(row["designs"])==set(ARMS),"EXPOSED_FEATURE_IDENTITY")
        old=tuple(finite_hex(v) for v in row["old_features"]["hcsn"]);need(len(old)==24,"EXPOSED_OLD24")
        add(ledger,"exposed_old24_F64_decodes",24)
        identity=ctx["baseline_exposed_identity"][flow]
        need(identity["schema"]=="hepta.fixed-field-consumer.exposed-prediction.v1" and identity["index"]==identity["flow"]==flow,"OLD_EXPOSED_FLOW")
        scores={name:{} for name in NEW};hashes={}
        for arm in ARMS:
            q=tuple(finite_hex(v) for v in row["designs"][arm]["q_hex"])
            need(len(q)==24 and all(v>0 for v in q),"SAVED_POSITIVE_Q_DESIGN")
            h=np.r_[old,q];d=hashlib.sha256(h.tobytes()).hexdigest()
            need(identity["design_sha256"]["hcsn"][arm]==d,"SAME_OLD_BASELINE_EXPOSED_DESIGN")
            hashes[arm]=d;add(ledger,"exposed_saved_q_F64_decodes",24);add(ledger,"baseline_feature_hash_equalities")
            for name in NEW:scores[name][arm]=score_once(ctx["fields"][name],h,score,guard,ledger)
        xw.append(dict(schema=SCHEMA+"exposed-prediction.v1",index=flow,flow=flow,scores=scores,
            design_sha256=hashes,label_decoded=False,new_blind_holdout=False))
        add(ledger,"exposed_prediction_rows_written")
    need(ledger.get("original_C_score_entered")==ledger.get("original_C_score_returned")==1408
         and ledger.get("original_C_score_raised",0)==0 and ledger["baseline_feature_hash_equalities"]==704
         and ledger["train_prediction_rows_written"]==384 and ledger["exposed_prediction_rows_written"]==64,"EXACT_NEW_SCORE_PLAN")
    for name in NEW:need(ctx["fields"][name].tobytes()==ctx["field_bytes"][name],"NO_FIELD_CHANGE")
    ledger["prediction_completed"]=True

def evaluate(ctx,train_predictions,exposed_predictions,guard,tw,xw,ledger):
    need(ledger.get("prediction_sealed") is True and ledger.get("prediction_completed") is True
         and not ledger.get("evaluation_started"),"EVALUATION_ONLY_AFTER_DURABLE_SEAL")
    ledger["evaluation_started"]=True
    cache=ctx["cache"]
    bt=records(cache["TRAIN_PREDICTIONS.jsonl"],384);bx=records(cache["EXPOSED_PREDICTIONS.jsonl"],64)
    bte=records(cache["TRAIN_EVALUATION.jsonl"],384);bxe=records(cache["EXPOSED_EVALUATION.jsonl"],64)
    orig_eval=records(ctx["exposed_eval_raw"],64);oldseal=loads(cache["PREDICTION_SEAL.json"])
    need(oldseal["schema"]=="hepta.fixed-field-consumer.prediction-seal.v1"
         and oldseal["evaluation_started"] is False and oldseal["original_C_score_calls"]==5632,"ORIGINAL_BASELINE_COMPLETE_SEAL")
    for key,name,n in (("train_predictions","TRAIN_PREDICTIONS.jsonl",384),("exposed_predictions","EXPOSED_PREDICTIONS.jsonl",64)):
        d=oldseal[key];need(d["rows"]==n and {k:d[k] for k in ("bytes","sha256")}==digest(cache[name]),"OLD_SEALED_PREDICTION_BYTES")
    add(ledger,"baseline_prediction_rows_fully_decoded_after_seal",448)
    add(ledger,"baseline_evaluation_rows_decoded_after_seal",448)
    add(ledger,"original_exposed_evaluation_rows_decoded_after_seal",64)
    train_truth=[];train_methods={n:[] for n in METHODS};violations=[]
    for i,(new,original) in enumerate(zip(train_predictions,ctx["train"])):
        guard();row=loads(ctx["train_raw"][i]);add(ledger,"original_train_full_rows_decoded_after_seal")
        need(row["row_id"]==original["row_id"]==new["row_id"]==bt[i]["row_id"]==bte[i]["row_id"]
             and row["split"]==new["split"]=="train" and new["schema"]==SCHEMA+"train-prediction.v1"
             and new["index"]==bt[i]["index"]==bte[i]["index"]==i
             and bt[i]["schema"]=="hepta.fixed-field-consumer.train-prediction.v1"
             and bte[i]["schema"]=="hepta.fixed-field-consumer.train-evaluation.v1"
             and new["design_sha256"]==bt[i]["design_sha256"]["hcsn"] and set(new["scores"])==set(NEW),"EVAL_TRAIN_ROW_BINDING")
        y=row["label"];need(type(y) is int and y in (-1,1) and type(bte[i]["terminal_label"]) is int
            and bte[i]["terminal_label"]==y,"SAME_ORIGINAL_AND_CACHED_TRAIN_LABEL")
        train_truth.append(y);add(ledger,"unique_train_labels_used")
        scores={n:bt[i]["scores"][n] for n in BASE};scores.update(new["scores"]);payoffs={}
        for n,item in scores.items():
            score_value(item);payoff=int(item["action"]==y);payoffs[n]=payoff;train_methods[n].append(item)
            if n in BASE:
                need(type(bte[i]["payoffs"][n]) is int and bte[i]["payoffs"][n]==payoff,"BASELINE_TRAIN_SAVED_PAYOFF")
                add(ledger,"baseline_scores_reused");add(ledger,"baseline_saved_payoffs_checked")
            else:add(ledger,"new_payoff_assignments")
        p=ctx["protection"].get(i);checks={}
        if p is not None:
            for n in NEW:
                a=scores[n];current=scores["hcsn_nonnegative_residual"];ok=a["action"]==current["action"]==p["sign"]
                check=dict(current_action=current["action"],new_action=a["action"],original_sign=p["sign"],
                    original_role=p["role"],original_sign_matches_truth=p["sign"]==y,actions_follow_original_sign=ok,
                    actual_signed_raw_margin_hex=(p["sign"]*score_value(a)).hex(),original_required_margin_hex=p["required_margin_hex"],
                    action_observation_is_not_a_new_full_379_constraint_check=True)
                checks[n]=check;add(ledger,"protected_observed_action_checks")
                if not ok:violations.append(dict(index=i,row_id=row["row_id"],field=n,**check))
        tw.append(dict(schema=SCHEMA+"train-evaluation.v1",index=i,row_id=row["row_id"],split="train",
            terminal_label=y,scores=scores,payoffs=payoffs,protected_contract=checks,
            original_role=p["role"] if p is not None else "UNPROTECTED_TRAIN",new_blind_holdout=False))
        add(ledger,"train_evaluation_rows_written")
    truth=[];exposed_methods={n+"::"+a:[] for n in METHODS for a in ARMS}
    for flow,(new,ev,old) in enumerate(zip(exposed_predictions,orig_eval,bxe)):
        guard();need(new["schema"]==SCHEMA+"exposed-prediction.v1" and new["index"]==new["flow"]==flow
             and bx[flow]["schema"]=="hepta.fixed-field-consumer.exposed-prediction.v1"
             and bx[flow]["index"]==bx[flow]["flow"]==flow
             and old["schema"]=="hepta.fixed-field-consumer.exposed-evaluation.v1"
             and old["index"]==old["flow"]==flow and ev["schema"]=="hepta.representation48.evaluation-row.v1"
             and ev["flow"]==flow and set(new["scores"])==set(NEW),"EVAL_EXPOSED_FLOW_BINDING")
        y=ev["terminal_label"];need(type(y) is int and y in (-1,1) and type(old["terminal_label"]) is int
            and old["terminal_label"]==y,"SAME_ORIGINAL_AND_CACHED_EXPOSED_LABEL")
        group,within=divmod(flow,32);pair,pos=divmod(within,2);meta=ev["evaluation_metadata"]
        need(meta==old["evaluation_metadata"] and meta["flow"]==flow and meta["family_index"]==group
             and meta["family"]==FAMILIES[group] and meta["pair"]==pair and meta["mirror"]==(1,-1)[pos],"FIXED_PAIR_IDENTITIES")
        if pos:need(y==-truth[-1],"DEPENDENT_MIRROR_LABEL")
        truth.append(y);add(ledger,"unique_exposed_labels_used")
        scores={n:bx[flow]["scores"][n] for n in BASE};scores.update(new["scores"]);payoffs={}
        for n in METHODS:
            need(set(scores[n])==set(ARMS),"ALL_FIVE_DESIGNS")
            for arm in ARMS:
                need(new["design_sha256"][arm]==bx[flow]["design_sha256"]["hcsn"][arm],"SAME_EXPOSED_DESIGN")
                item=scores[n][arm];score_value(item);key=n+"::"+arm
                payoff=int(item["action"]==y);payoffs[key]=payoff;exposed_methods[key].append(item)
                if n in BASE:
                    need(type(old["payoffs"][key]) is int and old["payoffs"][key]==payoff,"BASELINE_EXPOSED_SAVED_PAYOFF")
                    add(ledger,"baseline_scores_reused");add(ledger,"baseline_saved_payoffs_checked")
                else:add(ledger,"new_payoff_assignments")
        xw.append(dict(schema=SCHEMA+"exposed-evaluation.v1",index=flow,flow=flow,
            terminal_label=y,evaluation_metadata=meta,scores=scores,payoffs=payoffs,
            new_blind_holdout=False,paired_unit="one original independent seed and its dependent mirror"))
        add(ledger,"exposed_evaluation_rows_written")
    groups={"all_train":tuple(range(384)),"protected":tuple(sorted(ctx["protection"])),
            "unprotected":tuple(i for i in range(384) if i not in ctx["protection"])}
    roles=sorted({v["role"] for v in ctx["protection"].values()})
    need(len(roles)<=32 and len(groups["protected"])==354 and len(groups["unprotected"])==30,"TRAIN_PARTITIONS")
    groups.update({"protected_role/"+role:tuple(i for i,p in sorted(ctx["protection"].items()) if p["role"]==role) for role in roles})
    training={}
    for name,ids in groups.items():
        guard();ys=[train_truth[i] for i in ids]
        ms={m:summaries([train_methods[m][i] for i in ids],ys) for m in METHODS}
        cs={a+"__vs__"+b:contrast([train_methods[a][i] for i in ids],[train_methods[b][i] for i in ids],ys) for a,b in PAIRS}
        add(ledger,"train_method_group_summaries",5);add(ledger,"train_group_comparisons",7)
        training[name]=dict(rows=len(ids),original_indices=list(ids),original_row_ids=[ctx["train"][i]["row_id"] for i in ids],
            methods=ms,comparisons=cs,role="TRAIN_ALREADY_EXPOSED",heldout=False,new_blind_holdout=False,
            protected_original_sign_correct=sum(ctx["protection"][i]["sign"]==train_truth[i] for i in ids) if all(i in ctx["protection"] for i in ids) else None)
    ex={}
    for g,family in enumerate(FAMILIES):
        guard();lo,hi=32*g,32*(g+1);ys=truth[lo:hi]
        ms={n:summaries(v[lo:hi],ys) for n,v in exposed_methods.items()}
        cs={a+"::"+arm+"__vs__"+b+"::"+arm:contrast(exposed_methods[a+"::"+arm][lo:hi],
            exposed_methods[b+"::"+arm][lo:hi],ys,pairs=True) for arm in ARMS for a,b in PAIRS}
        add(ledger,"exposed_method_family_summaries",25);add(ledger,"exposed_paired_family_comparisons",35)
        ex[family]=dict(independent_seed_pairs=16,dependent_flows=32,methods=ms,comparisons=cs,
            primary_design="ORIGINAL_JOINT",secondary_designs=list(ARMS[1:]),new_blind_holdout=False,
            post_exposure_diagnostic=True,confidence_intervals_computed=False,candidate_selection=False)
    need(ledger["unique_train_labels_used"]==384 and ledger["unique_exposed_labels_used"]==64
         and ledger["new_payoff_assignments"]==1408 and ledger["baseline_scores_reused"]==2112
         and ledger["baseline_saved_payoffs_checked"]==2112 and ledger["protected_observed_action_checks"]==708
         and ledger["exposed_method_family_summaries"]==50 and ledger["exposed_paired_family_comparisons"]==70,
         "COMPLETE_ACTUAL_EVALUATION_COUNTS")
    ledger["evaluation_completed"]=True
    return dict(schema=SCHEMA+"evaluation.v1",train=training,exposed64=ex,
        actual_protected_action_violations=violations,observed_protected_actions_pass=not violations,
        mathematical_379_check_reexecuted=False,baseline_C_score_calls=0,new_C_score_calls=1408,
        old_1920_parity_comparisons_not_reexecuted=True,new_old_score_parity_comparisons=0,
        baseline_raw_scores_reused=2112,baseline_saved_payoffs_checked=2112,
        untouched_wrong_signs_are_not_repairs=True,protection_anchor="hcsn_nonnegative_residual",
        budget_anchor="original zero-posterior parent",old48_fixed_condition_is_not_parent_budget=True,
        target="terminal latent Z classification",probability_calibration_defined=False,Brier_NLL_computed=False,
        ACT_or_ESCALATE_evaluated=False,financial_payoff_or_NDU_evaluated=False,
        matched_48_coordinate_BP_candidate_available=False,matched_12_coordinate_BP_candidate_available=True,
        fixed_source_both_optimizer_paths_completed=True,mixed_sign_control_is_BP=False,
        new_optimizer_calls=0,original_optimizer_step_count=128,
        new_blind_holdout_rows=0,quality_adoption=False,production_adoption=False,
        algorithmic_RNG_calls=0,bootstrap_calls=0,solver_calls=0,model_encoder_filter_calls=0)

