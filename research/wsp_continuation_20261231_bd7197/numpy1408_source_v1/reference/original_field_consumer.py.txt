"""Frozen-field consumption only: no representation updates or candidate choice."""
import hashlib
import math
import struct
from consumer_io import need,digest,loads,wire,archive,small_npz,npy_payload,records,train_records,finite_hex,ratio,f64_bits

REPS=("hcsn","ewma")
ROLES=("parent","mixed_sign_control","nonnegative_residual","fixed_recovered")
FIELDS=tuple(r+"_"+k for r in REPS for k in ROLES)
OLD_FIELDS=tuple(n for n in FIELDS if not n.endswith("_fixed_recovered"))
ARMS=("ORIGINAL_JOINT","ORIGINAL_INDEPENDENT","GAUSSIAN_MARGINAL_ONLY","GAUSSIAN_INDEPENDENT","GAUSSIAN_JOINT_PUSHFORWARD")
FAMILIES=("markov_iid","markov_high_hazard")
COMPARISONS=(("fixed_recovered","nonnegative_residual"),("fixed_recovered","parent"),
             ("fixed_recovered","mixed_sign_control"),("nonnegative_residual","parent"),
             ("mixed_sign_control","parent"))
FIELD_MAP=loads("{\"hcsn_parent\":{\"representation\":\"hcsn\",\"role\":\"parent\",\"sha256\":\"e003236f2fa032efb1db42c48a240243e7f4369ff77161ad1554c90fae6f87f5\",\"archive\":\"POSTERIOR_FIELDS.npz\",\"member\":\"hcsn_prior.npy\"},\"hcsn_mixed_sign_control\":{\"representation\":\"hcsn\",\"role\":\"fixed_old_mixed_sign_control\",\"sha256\":\"d6da1a416a44e6f2fa7817b587db7cb6643c78e84f2d2291a33ea6c55d0df8cd\",\"archive\":\"POSTERIOR_FIELDS.npz\",\"member\":\"hcsn_posterior_probe.npy\"},\"hcsn_nonnegative_residual\":{\"representation\":\"hcsn\",\"role\":\"sole_qualified_new_candidate\",\"sha256\":\"3dfc665db84401ec4be1fa951dea92995fb979526baad6a189a269b7d065b4ff\",\"archive\":\"HCSN_FIELDS.npz\",\"member\":\"hcsn_joint_candidate.npy\"},\"ewma_parent\":{\"representation\":\"ewma\",\"role\":\"parent\",\"sha256\":\"34ab9a89305be149b0f6ef73bc2b65a68261d66ffa68f72c11f96aa89fb22e6c\",\"archive\":\"POSTERIOR_FIELDS.npz\",\"member\":\"ewma_prior.npy\"},\"ewma_mixed_sign_control\":{\"representation\":\"ewma\",\"role\":\"fixed_old_mixed_sign_control\",\"sha256\":\"0d9a565cc8f317fccbfc24187752a1ce0c9e68dcd6b4d54fabab70a245c617c7\",\"archive\":\"POSTERIOR_FIELDS.npz\",\"member\":\"ewma_posterior_probe.npy\"},\"ewma_nonnegative_residual\":{\"representation\":\"ewma\",\"role\":\"sole_qualified_new_candidate\",\"sha256\":\"8bbe7ec9ea32734e398ac07b72245404aad479d8d9bb73e0c20f7aa3d4da8a2e\",\"archive\":\"EWMA_FIELDS.npz\",\"member\":\"ewma_joint_candidate.npy\"},\"hcsn_fixed_recovered\":{\"representation\":\"hcsn\",\"role\":\"fixed_tau_half_recovered_original_hash\",\"sha256\":\"aa6ef9e4ed5975f8f222aa82d575832a8351c21052f8eece2768fdcefce87408\",\"archive\":null,\"member\":null},\"ewma_fixed_recovered\":{\"representation\":\"ewma\",\"role\":\"fixed_tau_half_recovered_original_hash\",\"sha256\":\"65f53cbe9292e7a56702a1597acb13f2c26c9acd62dea0f861e22f5f64f2ed22\",\"archive\":null,\"member\":null}}")
INPUT_PINS=loads("{\"stage_a\":{\"bytes\":748086,\"sha256\":\"6c747e1ead028d99149c8f07c973f98a334c51864f9c63efcbbf62f9bc74935e\"},\"exposed64\":{\"bytes\":2618199,\"sha256\":\"2ca2d20286aec256cd675d6f01577b477de5d5dfe03f850033d267adf83236dc\"},\"hcsn_recovered\":{\"bytes\":384,\"sha256\":\"aa6ef9e4ed5975f8f222aa82d575832a8351c21052f8eece2768fdcefce87408\"},\"ewma_recovered\":{\"bytes\":384,\"sha256\":\"65f53cbe9292e7a56702a1597acb13f2c26c9acd62dea0f861e22f5f64f2ed22\"}}")
SAVED_PREFIX="package/actual_once/science/"
SAVED_PRED={"bytes":1518389,"sha256":"6a69121868420527a6c1a978403357de0fd6c6d5c421959570bbc70663a8cca4"}
SAVED_EVAL={"bytes":156110,"sha256":"986a8179366f62120daca9d0e15cd834a03f5bb299e36a41fbb7bd0b2f881f0a"}
SAVED_SEAL={"bytes":2821,"sha256":"4cf74101e8ab737dd9787b8dfb54f224293070503b6342471fecbc7df965c90a"}
Q_PIN="e6807c20d377c5b8417056df2a90205b1be6e2219e8d7146f6c83d89b59c3b2d"

def add(ledger,key,n=1):
    need(type(n) is int and n>=0,"NONNEGATIVE_COUNTER")
    ledger[key]=ledger.get(key,0)+n

def bound_inputs(raws,np,guard,ledger):
    need(type(raws) is dict and set(raws)==set(INPUT_PINS),"EXACT_FOUR_DATA_INPUTS")
    need(all(digest(raws[k])==v for k,v in INPUT_PINS.items()),"FROZEN_DATA_BYTES")
    guard();stage=archive(raws["stage_a"],count=30,byte_cap=8<<20)
    exposed=archive(raws["exposed64"],count=151,byte_cap=12<<20)
    add(ledger,"stage_archive_members_crc",30);add(ledger,"exposed_archive_members_crc",151)
    descriptors=loads(stage["inputs/INPUT_DESCRIPTORS.json"])
    data={n:stage["inputs/"+n] for n in descriptors["data"]}
    need(len(data)==9 and all(digest(data[n])==d for n,d in descriptors["data"].items()),
         "NINE_ORIGINAL_STAGE_DATA_MEMBERS")
    train,expanded=train_records(data["TRAIN_EPISODES.jsonl.gz"])
    add(ledger,"mixed_train_rows_lexically_parsed",384)
    add(ledger,"mixed_train_label_fields_lexically_parsed",384)
    # No label key or latent path is semantically used by prediction.
    qraw=npy_payload(data["POSTERIOR_JOINT.npy"],(384,24),"<f8")
    need(hashlib.sha256(qraw).hexdigest()==Q_PIN,"STORED_TRAIN_Q_PAYLOAD")
    q=np.frombuffer(qraw,dtype="<f8").reshape(384,24)
    need(bool(np.isfinite(q).all()) and bool((q>0).all()),"FINITE_POSITIVE_STORED_Q")
    q.flags.writeable=False;add(ledger,"q_feature_F64_decodes",9216)
    archives={n:small_npz(data[n]) for n in ("POSTERIOR_FIELDS.npz","HCSN_FIELDS.npz","EWMA_FIELDS.npz")}
    fields={};field_bytes={}
    for name in FIELDS:
        spec=FIELD_MAP[name];guard()
        raw=(raws[spec["representation"]+"_recovered"] if spec["archive"] is None else
             npy_payload(archives[spec["archive"]][spec["member"]],(2,48),"<f4"))
        need(len(raw)==384 and hashlib.sha256(raw).hexdigest()==spec["sha256"],"ALL_EIGHT_FIELD_PINS")
        a=np.frombuffer(raw,dtype="<f4").reshape(2,48)
        need(bool(np.isfinite(a).all()) and bool(np.array_equal(a[0],-a[1])),"FINITE_CENTERED_F32_FIELD")
        a.flags.writeable=False;fields[name]=a;field_bytes[name]=raw
        add(ledger,"F32_field_word_decodes",96)
    for rep in REPS:
        current=field_bytes[rep+"_nonnegative_residual"];new=field_bytes[rep+"_fixed_recovered"]
        need(current[:96]==new[:96] and current[192:288]==new[192:288],"RECOVERED_OLD24_RAW_WORDS")
        need(bool((fields[rep+"_parent"][:,24:]==0).all()),"ORIGINAL_ZERO_Q_PARENT")
    old=loads(data["ORIGINAL_CONSTRAINTS.json"]);fit=loads(data["POSTERIOR_FIT_RESULT.json"])
    protection={}
    for rep in REPS:
        o,f=old["probes"][rep],fit["probes"][rep]
        keys=("constraint_row_indices","constraint_row_ids","constraint_signs","constraint_roles","required_margins")
        need(all(type(o[k]) is list and len(o[k])==354 for k in keys),"ALL_ORIGINAL_354_GUARDS")
        for a,b in (("constraint_row_indices","old_constraint_row_indices"),("constraint_row_ids","old_constraint_row_ids"),
                    ("constraint_signs","constraint_signs"),("constraint_roles","constraint_roles"),("required_margins","required_margins")):
            need(o[a]==f[b],"ORIGINAL_GUARD_PROVENANCE")
        ids=o["constraint_row_indices"];rids=o["constraint_row_ids"]
        need(all(type(i) is int and 0<=i<384 for i in ids) and len(set(ids))==354
             and len(set(rids))==354 and [train[i]["row_id"] for i in ids]==rids,"EXACT_PROTECTED_ROWS")
        need(o["selected_seeds"]==[12010000,12010004,12010007,12010010]
             and 24220104 in rids and 24220105 in rids,"ORIGINAL_TRAIN_SELECTION_AND_WRONG_SIGN_ROWS")
        p={}
        for i,rid,sgn,role,margin in zip(*(o[k] for k in keys)):
            need(type(sgn) is int and sgn in (-1,1) and type(role) is str and 0<len(role)<=128
                 and type(margin) in (int,float) and math.isfinite(float(margin)) and margin>=0,"ORIGINAL_GUARD_TYPES")
            p[i]=dict(row_id=rid,sign=sgn,role=role,required_margin_hex=float(margin).hex())
        protection[rep]=p;add(ledger,"protected_row_metadata",354)
    pred_raw=exposed[SAVED_PREFIX+"PREDICTION_ROWS.jsonl"]
    eval_raw=exposed[SAVED_PREFIX+"EVALUATION_ROWS.jsonl"]
    seal_raw=exposed[SAVED_PREFIX+"PREDICTION_SEAL.json"]
    need(digest(pred_raw)==SAVED_PRED and digest(eval_raw)==SAVED_EVAL and digest(seal_raw)==SAVED_SEAL,
         "ORIGINAL_SAVED_TABLE_IDENTITIES")
    seal=loads(seal_raw)
    need(seal["schema"]=="hepta.representation48.prediction-seal.v1" and seal["evaluation_started"] is False
         and seal["prediction_rows"]["rows"]==64
         and {k:seal["prediction_rows"][k] for k in ("bytes","sha256")}==SAVED_PRED,
         "ORIGINAL_COMPLETE_PREDICTION_SEAL")
    pred=records(pred_raw,64);add(ledger,"saved_prediction_rows_parsed",64)
    # eval_raw remains bytes until the new complete prediction seal exists.
    return dict(train=train,q=q,fields=fields,field_bytes=field_bytes,protection=protection,
                exposed_predictions=pred,exposed_evaluation_raw=eval_raw,expanded_train_bytes=expanded)

def score_once(field,design,score,guard,ledger):
    guard();add(ledger,"original_C_score_entered")
    try:v=score(field,design)
    except BaseException:
        add(ledger,"original_C_score_raised");raise
    add(ledger,"original_C_score_returned")
    need(type(v) is float and math.isfinite(v),"FINITE_ORIGINAL_C_SCORE")
    return dict(score_hex=v.hex(),score_F64_le_hex=f64_bits(v),action=1 if v>0 else -1)

def predict(context,np,score,guard,train_writer,exposed_writer,ledger):
    need(not ledger.get("prediction_started"),"NO_PREDICTION_REENTRY")
    ledger["prediction_started"]=True
    fields=context["fields"]
    for i,row in enumerate(context["train"]):
        guard();entry=dict(schema="hepta.fixed-field-consumer.train-prediction.v1",index=i,
                           row_id=row["row_id"],split="train",scores={},protection={},design_sha256={})
        for rep in REPS:
            old=row["features"][rep]
            need(type(old) is list and len(old)==24 and all(type(x) in (int,float) and math.isfinite(float(x)) for x in old),
                 "ORIGINAL_TRAIN_OLD24")
            h=np.r_[np.asarray(old,dtype=np.float64),context["q"][i]]
            need(h.shape==(48,) and bool(np.isfinite(h).all()),"ORIGINAL_48_FEATURE_ORDER")
            add(ledger,"train_old24_F64_decodes",24);entry["design_sha256"][rep]=hashlib.sha256(h.tobytes()).hexdigest()
            entry["protection"][rep]=context["protection"][rep].get(i)
            for role in ROLES:
                name=rep+"_"+role;entry["scores"][name]=score_once(fields[name],h,score,guard,ledger)
        train_writer.append(entry);add(ledger,"train_prediction_rows_durable")
    for flow,row in enumerate(context["exposed_predictions"]):
        guard()
        need(row["schema"]=="hepta.representation48.prediction-row.v1" and type(row["flow"]) is int
             and row["flow"]==flow and row["label_access"] is False and set(row["designs"])==set(ARMS),
             "ORIGINAL_EXPOSED_PREDICTION_RECORD")
        old={r:tuple(finite_hex(x) for x in row["old_features"][r]) for r in REPS}
        need(all(len(v)==24 for v in old.values()),"ORIGINAL_EXPOSED_OLD24")
        add(ledger,"exposed_old24_F64_decodes",48)
        designs={a:tuple(finite_hex(x) for x in row["designs"][a]["q_hex"]) for a in ARMS}
        need(all(len(v)==24 and all(x>0 for x in v) for v in designs.values()),"ORIGINAL_SAVED_FIVE_Q_DESIGNS")
        add(ledger,"exposed_saved_q_F64_decodes",120)
        out=dict(schema="hepta.fixed-field-consumer.exposed-prediction.v1",index=flow,flow=flow,
                 new_blind_holdout=False,scores={},design_sha256={})
        for rep in REPS:
            out["design_sha256"][rep]={}
            for role in ROLES:out["scores"][rep+"_"+role]={}
            for arm in ARMS:
                h=np.r_[old[rep],designs[arm]]
                out["design_sha256"][rep][arm]=hashlib.sha256(h.tobytes()).hexdigest()
                for role in ROLES:
                    name=rep+"_"+role;out["scores"][name][arm]=score_once(fields[name],h,score,guard,ledger)
        exposed_writer.append(out);add(ledger,"exposed_prediction_rows_durable")
    need(ledger["original_C_score_entered"]==ledger["original_C_score_returned"]==5632
         and ledger.get("original_C_score_raised",0)==0
         and ledger["train_prediction_rows_durable"]==384 and ledger["exposed_prediction_rows_durable"]==64,
         "COMPLETE_PREDECLARED_PREDICTION_COUNTS")
    for name in FIELDS:need(fields[name].tobytes()==context["field_bytes"][name],"FIELDS_NEVER_CHANGED")
    ledger["prediction_completed"]=True

def score_value(item):
    need(type(item) is dict and set(item)=={"score_hex","score_F64_le_hex","action"},"SAVED_SCORE_SCHEMA")
    v=finite_hex(item["score_hex"])
    need(item["score_F64_le_hex"]==f64_bits(v) and type(item["action"]) is int
         and item["action"]==(1 if v>0 else -1),"SAVED_SCORE_ACTION_BYTES")
    return v

def summaries(items,truths):
    need(len(items)==len(truths)>0,"NONEMPTY_ALIGNED_METRIC_SET")
    v=[score_value(x) for x in items];n=len(v)
    correct=sum(x["action"]==y for x,y in zip(items,truths))
    margins=[x*y for x,y in zip(v,truths)]
    return dict(rows=n,correct=correct,wrong=n-correct,accuracy=ratio(correct,n),
                zero_scores=sum(x==0 for x in v),positive_actions=sum(x["action"]==1 for x in items),
                raw_score_min_hex=min(v).hex(),raw_score_max_hex=max(v).hex(),
                raw_score_mean_hex=(math.fsum(v)/n).hex(),
                truth_signed_margin_min_hex=min(margins).hex(),
                truth_signed_margin_max_hex=max(margins).hex(),
                truth_signed_margin_mean_hex=(math.fsum(margins)/n).hex(),
                probabilities_defined=False,proper_scores_computed=False)

def contrast(a,b,truths,*,pairs=False):
    need(len(a)==len(b)==len(truths)>0,"ALIGNED_PAIRED_METHODS")
    aa=[x["action"]==y for x,y in zip(a,truths)]
    bb=[x["action"]==y for x,y in zip(b,truths)]
    repairs=sum(x and not y for x,y in zip(aa,bb))
    regressions=sum(y and not x for x,y in zip(aa,bb))
    out=dict(rows=len(aa),repairs=repairs,regressions=regressions,
       both_correct=sum(x and y for x,y in zip(aa,bb)),both_wrong=sum(not x and not y for x,y in zip(aa,bb)),
       action_changes=sum(x["action"]!=y["action"] for x,y in zip(a,b)),
       exact_correct_delta=repairs-regressions,mean_accuracy_delta=ratio(repairs-regressions,len(aa)),
       current_raw_margin_comparison_is_not_probability_calibration=True)
    if pairs:
        need(len(aa)==32,"SIXTEEN_DEPENDENT_MIRROR_PAIRS")
        nums=[int(aa[2*k])+int(aa[2*k+1])-int(bb[2*k])-int(bb[2*k+1]) for k in range(16)]
        need(sum(nums)==repairs-regressions,"PAIR_RECOUNT_IDENTITY")
        out.update(independent_seed_pairs=16,dependent_flows=32,pair_delta_numerators=nums,
                   pair_delta_denominator=2,confidence_intervals_computed=False,significance_claim=False)
    return out

def evaluate(context,train_predictions,exposed_predictions,guard,train_writer,exposed_writer,parity_writer,ledger):
    need(ledger.get("prediction_completed") is True and not ledger.get("evaluation_started"),
         "ONE_EVALUATION_AFTER_COMPLETE_SEAL")
    ledger["evaluation_started"]=True
    need(len(train_predictions)==384 and len(exposed_predictions)==64,"ALL_SEALED_PREDICTIONS")
    train_truth=[];train_by_method={n:[] for n in FIELDS}
    guard_failures={r:[] for r in REPS}
    for index,(saved,source) in enumerate(zip(train_predictions,context["train"])):
        guard()
        need(saved["schema"]=="hepta.fixed-field-consumer.train-prediction.v1"
             and saved["index"]==index and saved["row_id"]==source["row_id"]
             and set(saved["scores"])==set(FIELDS),"TRAIN_SEALED_ROW_IDENTITY")
        y=source["label"];need(type(y) is int and y in (-1,1),"FROZEN_TRAIN_Z_LABEL")
        add(ledger,"train_labels_semantically_consumed");train_truth.append(y)
        payoffs={};observed={}
        for name in FIELDS:
            v=saved["scores"][name];score_value(v)
            payoffs[name]=int(v["action"]==y);train_by_method[name].append(v)
            add(ledger,"train_payoff_assignments")
        for rep in REPS:
            p=context["protection"][rep].get(index)
            if p is not None:
                a=saved["scores"][rep+"_nonnegative_residual"]
                b=saved["scores"][rep+"_fixed_recovered"]
                correct_contract=(a["action"]==p["sign"]==b["action"])
                observed[rep]=dict(original_role=p["role"],original_constraint_sign=p["sign"],
                    constraint_sign_matches_truth=p["sign"]==y,current_action=a["action"],
                    recovered_action=b["action"],current_and_recovered_follow_constraint=correct_contract,
                    actual_signed_recovered_margin_hex=(p["sign"]*score_value(b)).hex(),
                    original_required_margin_hex=p["required_margin_hex"])
                if not correct_contract:guard_failures[rep].append(dict(index=index,row_id=source["row_id"],**observed[rep]))
                add(ledger,"protected_observed_action_checks")
        train_writer.append(dict(schema="hepta.fixed-field-consumer.train-evaluation.v1",index=index,
            row_id=source["row_id"],split="train",terminal_label=y,payoffs=payoffs,protected_contract=observed))
        add(ledger,"train_evaluation_rows_durable")
    # This is the first semantic parse/access of the old exposed evaluation table.
    old_eval=records(context["exposed_evaluation_raw"],64)
    add(ledger,"saved_exposed_evaluation_rows_parsed",64)
    parent_design_bit_invariance=True
    exposed_truth=[];exposed_by_method={n+"::"+a:[] for n in FIELDS for a in ARMS}
    parity_count=parity_bad=action_bad=0;parity_max=0.
    for flow,(saved,old,ev) in enumerate(zip(exposed_predictions,context["exposed_predictions"],old_eval)):
        guard()
        need(saved["schema"]=="hepta.fixed-field-consumer.exposed-prediction.v1"
             and saved["flow"]==flow and saved["index"]==flow and set(saved["scores"])==set(FIELDS),
             "EXPOSED_SEALED_ROW_IDENTITY")
        need(ev["schema"]=="hepta.representation48.evaluation-row.v1" and ev["flow"]==flow,
             "ORIGINAL_EVALUATION_ROW")
        y=ev["terminal_label"];need(type(y) is int and y in (-1,1),"EXPOSED_TERMINAL_Z")
        g,within=divmod(flow,32);pair,pos=divmod(within,2);meta=ev["evaluation_metadata"]
        need(meta["flow"]==flow and meta["family_index"]==g and meta["family"]==FAMILIES[g]
             and meta["pair"]==pair and meta["mirror"]==(1,-1)[pos],"FROZEN_EXPOSED_PAIR_METADATA")
        if pos:need(y==-exposed_truth[-1],"DEPENDENT_MIRROR_LABEL")
        exposed_truth.append(y);add(ledger,"exposed_labels_semantically_consumed")
        for rep in REPS:
            parent_design_bit_invariance &= len({saved["scores"][rep+"_parent"][a]["score_F64_le_hex"] for a in ARMS})==1
        payoff={};parity=[]
        for name in FIELDS:
            need(set(saved["scores"][name])==set(ARMS),"ALL_FIVE_FIXED_DESIGNS")
            for arm in ARMS:
                item=saved["scores"][name][arm];v=score_value(item)
                key=name+"::"+arm;payoff[key]=int(item["action"]==y);exposed_by_method[key].append(item)
                add(ledger,"exposed_payoff_assignments")
                if name in OLD_FIELDS:
                    old_score=finite_hex(old["scores"][name][arm]["actual_score_hex"])
                    old_action=old["scores"][name][arm]["action"]
                    need(type(old_action) is int and old_action==(1 if old_score>0 else -1),
                         "ORIGINAL_STORED_ACTION_SEMANTICS")
                    equal=f64_bits(v)==f64_bits(old_score);same_action=item["action"]==old_action
                    diff=v-old_score;need(math.isfinite(diff),"FINITE_PARITY_DIFFERENCE")
                    parity.append(dict(field=name,design=arm,old_score_hex=old_score.hex(),
                        new_score_hex=v.hex(),F64_bits_equal=equal,action_equal=same_action,
                        new_minus_old_hex=diff.hex()))
                    parity_count+=1;parity_bad+=int(not equal);action_bad+=int(not same_action)
                    parity_max=max(parity_max,abs(diff));add(ledger,"old_saved_score_parity_comparisons")
        parity_writer.append(dict(schema="hepta.fixed-field-consumer.parity-row.v1",index=flow,flow=flow,
                                   comparisons=parity,tolerance_used=False))
        exposed_writer.append(dict(schema="hepta.fixed-field-consumer.exposed-evaluation.v1",index=flow,
           flow=flow,evaluation_metadata=meta,terminal_label=y,payoffs=payoff,new_blind_holdout=False))
        add(ledger,"exposed_evaluation_rows_durable")
    need(parity_count==1920,"ALL_OLD_SIX_FIELD_SCORE_PARITY_OBSERVATIONS")
    train_summary={}
    for rep in REPS:
        guards=context["protection"][rep]
        groups={"all_train":tuple(range(384)),"protected":tuple(sorted(guards)),
                "unprotected":tuple(i for i in range(384) if i not in guards)}
        roles=sorted({p["role"] for p in guards.values()})
        need(len(roles)<=32,"BOUNDED_FROZEN_ROLE_SET")
        groups.update({"protected_role/"+role:tuple(i for i,p in sorted(guards.items()) if p["role"]==role) for role in roles})
        need(len(groups["protected"])==354 and len(groups["unprotected"])==30,"ORIGINAL_354_30_PARTITION")
        result={}
        for group,indices in groups.items():
            guard();truth=[train_truth[i] for i in indices]
            methods={}
            for role in ROLES:
                name=rep+"_"+role
                methods[role]=summaries([train_by_method[name][i] for i in indices],truth)
                add(ledger,"train_method_group_summaries")
            comparisons={}
            for first,second in COMPARISONS:
                comparisons[first+"__vs__"+second]=contrast(
                    [train_by_method[rep+"_"+first][i] for i in indices],
                    [train_by_method[rep+"_"+second][i] for i in indices],truth)
                add(ledger,"train_group_comparisons")
            result[group]=dict(rows=len(indices),original_indices=list(indices),
                 original_row_ids=[context["train"][i]["row_id"] for i in indices],
                 original_role="TRAIN_ONLY_ALREADY_EXPOSED",methods=methods,comparisons=comparisons,
                 protected_constraint_sign_correct=(sum(guards[i]["sign"]==train_truth[i] for i in indices)
                    if all(i in guards for i in indices) else None),
                 protected_constraint_sign_wrong=(sum(guards[i]["sign"]!=train_truth[i] for i in indices)
                    if all(i in guards for i in indices) else None),
                 heldout=False,new_blind_holdout=False)
        train_summary[rep]=dict(groups=result,protected_actual_action_violations=guard_failures[rep],
             protected_current_and_recovered_actions_unchanged=len(guard_failures[rep])==0,
             unchanged_wrong_signs_are_not_repairs=True)
    exposed_summary={}
    for g,family in enumerate(FAMILIES):
        guard();start,end=32*g,32*(g+1);truth=exposed_truth[start:end]
        methods={name:summaries(values[start:end],truth) for name,values in exposed_by_method.items()}
        add(ledger,"exposed_method_family_summaries",len(methods))
        comparisons={}
        for rep in REPS:
            for arm in ARMS:
                for first,second in COMPARISONS:
                    a,b=rep+"_"+first+"::"+arm,rep+"_"+second+"::"+arm
                    comparisons[a+"__vs__"+b]=contrast(exposed_by_method[a][start:end],exposed_by_method[b][start:end],truth,pairs=True)
                    add(ledger,"exposed_paired_family_comparisons")
        exposed_summary[family]=dict(independent_seed_pairs=16,dependent_flows=32,
            old64_original_flow_range=[start,end],methods=methods,comparisons=comparisons,
            new_blind_holdout=False,post_exposure_diagnostic=True,
            primary_design="ORIGINAL_JOINT",secondary_designs=list(ARMS[1:]),
            candidate_or_tau_selection=False)
    need(ledger["train_labels_semantically_consumed"]==384 and ledger["exposed_labels_semantically_consumed"]==64
         and ledger["train_payoff_assignments"]==3072 and ledger["exposed_payoff_assignments"]==2560
         and ledger["protected_observed_action_checks"]==708
         and ledger["old_saved_score_parity_comparisons"]==1920
         and ledger["exposed_method_family_summaries"]==80
         and ledger["exposed_paired_family_comparisons"]==100,"COMPLETE_EVALUATION_INTERFACE_COUNTS")
    ledger["evaluation_completed"]=True
    return dict(schema="hepta.fixed-field-consumer.evaluation.v1",train=train_summary,exposed64=exposed_summary,
        historical_score_parity=dict(comparisons=1920,bit_equal=1920-parity_bad,bit_different=parity_bad,
             action_different=action_bad,max_absolute_F64_difference_hex=parity_max.hex(),
             all_bits_equal=parity_bad==0,tolerance_used=False,
             historical_byte_identity_claimed=parity_bad==0,
             mismatch_does_not_trigger_candidate_reselection=True),
        observed_protected_actions_pass=all(not x for x in guard_failures.values()),
        observed_zero_q_parent_design_bit_invariance=parent_design_bit_invariance,
        original_354_guards_replaced_or_relaxed=False,field_updates=0,
        target="terminal latent Z classification",ACT_or_ESCALATE_evaluated=False,
        financial_payoff_or_NDU_evaluated=False,probability_calibration_defined=False,
        Brier_NLL_computed=False,matched_48_coordinate_BP_candidate_available=False,
        mixed_sign_control_is_BP=False,scorer3_BP_is_same_domain=False,
        fresh_holdout_rows=0,quality_adoption=False,production_adoption=False,
        algorithmic_RNG_calls=0,bootstrap_calls=0,model_encoder_filter_calls=0)
