"""After-seal labels and cached observations; no score recomputation."""
import math, struct
from consumer_io import need, loads, records, digest, ratio
from fixed_inputs import NEW, BASE, METHODS, PAIRS, ARMS, FAMILIES
from interval_math import add

def cached_action(item):
    need(type(item) is dict and set(item)=={"score_hex","score_F64_le_hex","action"},
         "CACHED_SCORE_SCHEMA")
    x=float.fromhex(item["score_hex"])
    need(math.isfinite(x) and x.hex()==item["score_hex"]
         and struct.pack("<d",x).hex()==item["score_F64_le_hex"]
         and type(item["action"]) is int and item["action"]==(1 if x>0 else -1),
         "CACHED_SCORE_BYTES_ACTION")
    return item["action"]

def options(a):
    need(a is None or type(a) is int and a in (-1,1),"CERTIFIED_ACTION_OR_UNKNOWN")
    return (-1,1) if a is None else (a,)

def method_summary(rows,name):
    known=sum(r["actions"][name] is not None for r in rows)
    correct=sum(r["actions"][name]==r["label"] for r in rows)
    unknown=len(rows)-known
    return dict(rows=len(rows),certified_or_observed=known,unknown=unknown,
        correct_lower=correct,correct_upper=correct+unknown,
        accuracy_lower=ratio(correct,len(rows)),accuracy_upper=ratio(correct+unknown,len(rows)),
        actual_new_numpy_score=False,interval_contract_conditional=True)

def contrast(rows,a,b,paired=False):
    lows=[];highs=[];repairs=[];regressions=[];changes=[]
    for r in rows:
        y=r["label"];v=[(int(x==y)-int(z==y),int(x==y and z!=y),
                        int(x!=y and z==y),int(x!=z))
                       for x in options(r["actions"][a]) for z in options(r["actions"][b])]
        lows.append(min(q[0] for q in v));highs.append(max(q[0] for q in v))
        repairs.append((min(q[1] for q in v),max(q[1] for q in v)))
        regressions.append((min(q[2] for q in v),max(q[2] for q in v)))
        changes.append((min(q[3] for q in v),max(q[3] for q in v)))
    out=dict(rows=len(rows),correct_delta_lower=sum(lows),correct_delta_upper=sum(highs),
        mean_delta_lower=ratio(sum(lows),len(rows)),mean_delta_upper=ratio(sum(highs),len(rows)),
        repairs_lower=sum(x[0] for x in repairs),repairs_upper=sum(x[1] for x in repairs),
        regressions_lower=sum(x[0] for x in regressions),regressions_upper=sum(x[1] for x in regressions),
        changes_lower=sum(x[0] for x in changes),changes_upper=sum(x[1] for x in changes),
        unknowns_not_imputed=True,confidence_intervals_computed=False)
    if paired:
        need(len(rows)==32,"EXACT_16_MIRROR_PAIRS")
        out.update(independent_pairs=16,dependent_flows=32,pair_denominator=2,
            pair_lower_numerators=[lows[2*k]+lows[2*k+1] for k in range(16)],
            pair_upper_numerators=[highs[2*k]+highs[2*k+1] for k in range(16)])
    return out

def evaluate(ctx,predictions,seal_descriptor,guard,writer,counts):
    need(counts.get("prediction_sealed") is True and len(predictions)==704,
         "LABEL_GATE_DURABLE_COMPLETE_PREDICTIONS")
    cache=ctx["cache"]
    bt=records(cache["TRAIN_PREDICTIONS.jsonl"],384)
    bx=records(cache["EXPOSED_PREDICTIONS.jsonl"],64)
    bte=records(cache["TRAIN_EVALUATION.jsonl"],384)
    bxe=records(cache["EXPOSED_EVALUATION.jsonl"],64)
    evs=records(ctx["exposed_eval_raw"],64)
    oldseal=loads(cache["PREDICTION_SEAL.json"])
    need(oldseal["schema"]=="hepta.fixed-field-consumer.prediction-seal.v1"
         and oldseal["evaluation_started"] is False and oldseal["original_C_score_calls"]==5632,
         "ORIGINAL_BASELINE_SEAL")
    for key,name,n in (("train_predictions","TRAIN_PREDICTIONS.jsonl",384),
                       ("exposed_predictions","EXPOSED_PREDICTIONS.jsonl",64)):
        d=oldseal[key]
        need(d["rows"]==n and {k:d[k] for k in ("bytes","sha256")}==digest(cache[name]),
             "BASELINE_TABLE_SEALED_BYTES")
    old=loads(ctx["data"]["ORIGINAL_CONSTRAINTS.json"])["probes"]["hcsn"]
    fit=loads(ctx["data"]["POSTERIOR_FIT_RESULT.json"])["probes"]["hcsn"]
    for a,b in (("constraint_row_indices","old_constraint_row_indices"),
                ("constraint_row_ids","old_constraint_row_ids"),("constraint_signs","constraint_signs"),
                ("constraint_roles","constraint_roles"),("required_margins","required_margins")):
        need(old[a]==fit[b] and type(old[a]) is list and len(old[a])==354,
             "ORIGINAL_PROTECTION_METADATA")
    ids=old["constraint_row_indices"];rids=old["constraint_row_ids"]
    need(len(set(ids))==len(set(rids))==354 and all(type(i) is int and 0<=i<384 for i in ids)
         and [ctx["train"][i]["row_id"] for i in ids]==rids,"PROTECTED_ROW_IDENTITIES")
    protection={}
    for i,rid,s,role in zip(ids,rids,old["constraint_signs"],old["constraint_roles"]):
        need(type(s) is int and s in (-1,1) and type(role) is str,"PROTECTION_TYPES")
        protection[i]=dict(row_id=rid,sign=s,role=role)
    add(counts,"cached_tables_semantically_decoded_after_seal",4)
    add(counts,"protection_metadata_decoded_after_seal",354)
    train=[];exposed={arm:[] for arm in ARMS};truth_by_flow={}

    for sequence,pred in enumerate(predictions):
        guard();meta=pred["design"]
        need(pred["sequence"]==sequence and set(pred["certificates"])==set(NEW),
             "SEALED_PREDICTION_ORDER")
        actions={n:pred["certificates"][n]["certified_action"] for n in NEW}
        for a in actions.values():options(a)
        if sequence<384:
            i=sequence;row=loads(ctx["train_raw"][i])
            need(meta["kind"]=="train" and meta["index"]==i and row["split"]=="train"
                 and row["row_id"]==meta["row_id"]==bt[i]["row_id"]==bte[i]["row_id"]
                 and bt[i]["index"]==bte[i]["index"]==i
                 and bt[i]["schema"]=="hepta.fixed-field-consumer.train-prediction.v1"
                 and bte[i]["schema"]=="hepta.fixed-field-consumer.train-evaluation.v1"
                 and meta["design_sha256"]==bt[i]["design_sha256"]["hcsn"],"TRAIN_EVALUATION_IDENTITY")
            y=row["label"]
            need(type(y) is int and y in (-1,1) and type(bte[i]["terminal_label"]) is int
                 and bte[i]["terminal_label"]==y,"ORIGINAL_TRAIN_LABEL")
            for n in BASE:
                actions[n]=cached_action(bt[i]["scores"][n])
                need(type(bte[i]["payoffs"][n]) is int
                     and bte[i]["payoffs"][n]==int(actions[n]==y),"CACHED_TRAIN_PAYOFF")
            p=protection.get(i);checks={}
            if p:
                for n in NEW:
                    a=actions[n]
                    checks[n]=dict(original_sign=p["sign"],original_role=p["role"],
                        current_observed_action=actions["hcsn_nonnegative_residual"],
                        certified_new_action=a,
                        current_matches_original_sign=actions["hcsn_nonnegative_residual"]==p["sign"],
                        certified_matches_original_sign=None if a is None else a==p["sign"],
                        original_sign_correct=p["sign"]==y,
                        not_a_new_379_constraint_recheck=True)
                    add(counts,"protected_interval_action_checks")
            result=dict(sequence=sequence,design=meta,label=y,actions=actions,protection=checks,
                        role=p["role"] if p else "UNPROTECTED_TRAIN",prediction_seal=seal_descriptor)
            train.append(result);add(counts,"train_labels_used",1)
        else:
            flow,ai=divmod(sequence-384,5);arm=ARMS[ai];ev=evs[flow]
            need(meta["kind"]=="exposed" and meta["flow"]==flow and meta["arm"]==arm
                 and bx[flow]["schema"]=="hepta.fixed-field-consumer.exposed-prediction.v1"
                 and bxe[flow]["schema"]=="hepta.fixed-field-consumer.exposed-evaluation.v1"
                 and ev["schema"]=="hepta.representation48.evaluation-row.v1"
                 and bx[flow]["index"]==bx[flow]["flow"]==bxe[flow]["index"]==bxe[flow]["flow"]==ev["flow"]==flow
                 and meta["design_sha256"]==bx[flow]["design_sha256"]["hcsn"][arm],
                 "EXPOSED_EVALUATION_IDENTITY")
            y=ev["terminal_label"];g,within=divmod(flow,32);pair,pos=divmod(within,2)
            em=ev["evaluation_metadata"]
            need(type(y) is int and y in (-1,1) and type(bxe[flow]["terminal_label"]) is int and bxe[flow]["terminal_label"]==y
                 and em==bxe[flow]["evaluation_metadata"] and em["flow"]==flow
                 and em["family_index"]==g and em["family"]==FAMILIES[g]
                 and em["pair"]==pair and em["mirror"]==(1,-1)[pos],"EXPOSED_PAIR_LABEL_IDENTITY")
            if flow not in truth_by_flow:
                if pos:need(y==-truth_by_flow[flow-1],"DEPENDENT_MIRROR_LABELS")
                truth_by_flow[flow]=y;add(counts,"unique_exposed_labels_used")
            else:need(truth_by_flow[flow]==y,"LABEL_REUSED_ACROSS_FIVE_DESIGNS")
            for n in BASE:
                actions[n]=cached_action(bx[flow]["scores"][n][arm])
                payoff=bxe[flow]["payoffs"][n+"::"+arm]
                need(type(payoff) is int and payoff==int(actions[n]==y),"CACHED_EXPOSED_PAYOFF")
            result=dict(sequence=sequence,design=meta,label=y,actions=actions,evaluation_metadata=em,
                        prediction_seal=seal_descriptor)
            exposed[arm].append(result)
        result.update(schema="hepta.exact-interval-consumer.evaluation-row.v1",
            new_numpy_score_observations=0,fresh_holdout=False,
            interval_unknowns_are_not_imputed=True)
        writer.append(result)
        add(counts,"old_score_observations_selected",3)
        add(counts,"cached_payoffs_checked",3)
        add(counts,"new_interval_label_assignments",2)

    groups={"all_train":tuple(range(384)),"protected":tuple(sorted(protection)),
            "unprotected":tuple(i for i in range(384) if i not in protection)}
    roles=sorted({p["role"] for p in protection.values()})
    need(len(roles)<=32 and len(groups["unprotected"])==30,"FIXED_TRAIN_PARTITIONS")
    groups.update({"protected_role/"+role:tuple(i for i,p in sorted(protection.items()) if p["role"]==role)
                   for role in roles})
    train_summary={}
    for label,ids in groups.items():
        guard();rows=[train[i] for i in ids]
        train_summary[label]=dict(rows=len(rows),indices=list(ids),
            methods={n:method_summary(rows,n) for n in METHODS},
            comparisons={a+"__vs__"+b:contrast(rows,a,b) for a,b in PAIRS})
        add(counts,"train_method_group_summaries",5);add(counts,"train_group_contrasts",7)
    exposed_summary={}
    for g,family in enumerate(FAMILIES):
        table={}
        for arm in ARMS:
            guard();rows=exposed[arm][32*g:32*(g+1)]
            table[arm]=dict(methods={n:method_summary(rows,n) for n in METHODS},
                comparisons={a+"__vs__"+b:contrast(rows,a,b,True) for a,b in PAIRS},
                independent_pairs=16,dependent_flows=32,post_exposure_diagnostic=True)
            add(counts,"exposed_method_summaries",5);add(counts,"exposed_pair_comparisons",7)
        exposed_summary[family]=table
    need(counts["old_score_observations_selected"]==counts["cached_payoffs_checked"]==2112
         and counts["new_interval_label_assignments"]==1408 and counts["train_labels_used"]==384
         and counts["unique_exposed_labels_used"]==64 and counts["protected_interval_action_checks"]==708
         and counts["exposed_pair_comparisons"]==70,"COMPLETE_EVALUATION_PLAN")
    return dict(train=train_summary,exposed=exposed_summary,
        unique_designs=704,new_exact_score_points=1408,old_observations_reused=2112,
        independent_exposed_pairs_total=32,paired_summary_count=70,
        old_1920_records_recomputed=False,baseline_dot_products_recomputed=0,
        baseline_interval_containment_computed=False,
        actual_original_C_score_calls=0,actual_new_numpy_scores_observed=False,
        finite_graph_rounding_assumptions_required=True,correctness_bounds_are_conditional=True,
        stored_joint_q_not_renormalized=True,new_blind_holdout_rows=0,
        probability_calibration_defined=False,financial_payoff_or_NDU_evaluated=False,
        field_selection=False,quality_adoption=False,production_adoption=False)
