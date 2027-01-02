"""Exact TRAIN readout and conditional original-RNE envelopes, never C.score."""
from .rational import Q, N, need, digest
from .original import two_parameter_contract as T

def full_original_slacks(problem, point, a):
    values = tuple(a.row(r,point,"diagnostic_original379") for r in problem["rows"])
    return {"all379_slacks":values,"all379_pass":all(v>=0 for v in values),
        "violated_original_indices":tuple(i for i,v in enumerate(values) if v<0)}

def fixed_fields(problem, arms, selected, a, save, emit):
    """Called only after all three selected raw payloads and their seal are durable.
    TRAIN labels were already used for fitting and removal masks; this is not blind.
    """
    need(set(selected)=={arm["label"] for arm in arms},"THREE_FIXED_FIELDS")
    observations={}
    plans=[("ANCHOR",problem["a0"],set(range(379)))]
    plans += [(arm["label"],selected[arm["label"]]["point"],set(arm["original_indices"]))
              for arm in arms]
    protection={p["original_index"]:p for p in problem["data"]["protected_rows"]}
    guard_index={r["origin"]["original_index"]:i for i,r in enumerate(problem["rows"])
                 if r["origin"]["kind"]=="ORIGINAL_PROTECTED_TRAIN_ROW"}
    for label,point,kept in plans:
        a.state(point)
        need(all(v>=0 for v in point),"NONNEGATIVE_PRIMARY_REQUIRED")
        records=[]
        for i in range(384):
            a.due()
            value=a.add(problem["b"][i],a.dot(problem["X"][i],point))
            scale=a.add(problem["old_scales"][i],a.dot(problem["pair_masses"][i],point))
            need(scale>=0,"NONNEGATIVE_ABSOLUTE_SCALE")
            radius=a.add(a.mul(T.GAMMA_99,scale),T.UNDERFLOW)
            low,high=a.sub(value,radius),a.add(value,radius)
            action=1 if low>0 else (-1 if high<0 else None)
            ideal_action=1 if value>0 else -1
            p=protection.get(i)
            retained=p is not None and guard_index[i] in kept
            if retained:
                need(action==p["sign"],"RETAINED_STRICT_MARGIN_IMPLIES_ACTION")
            truth=problem["y"][i]
            good=action is not None and Q(action)==truth
            record={"label":label,"index":i,**problem["train_identity"][i],
                "ideal_real_score":value,"absolute_scale":scale,
                "RNE_error_radius":radius,"low":low,"high":high,
                "ideal_real_action":ideal_action,"conditional_RNE_action":action,
                "zero_in_envelope_is_unknown":action is None,
                "truth":truth,"originally_protected":p is not None,
                "retained_protection":retained,
                "correct_lower":int(good),"correct_upper":int(good or action is None),
                "C_score_called":False}
            records.append(record)
            emit("TRAIN_READOUT",record)
            a.mark("conditional_exact_TRAIN_readouts_completed",cap=1536)
            a.mark("readout_primary_dot_products",24)
        observations[label]=tuple(records)
        save(label+"_TRAIN_READOUT.private.json",records)
    results={}
    for label,records in observations.items():
        groups={"all384":range(384),"original354":tuple(protection),
                "original30":tuple(i for i in range(384) if i not in protection)}
        for family in sorted({r["scenario"] for r in problem["train_identity"]}):
            groups["family_"+family]=tuple(i for i,r in enumerate(problem["train_identity"])
                                          if r["scenario"]==family)
        summaries={}
        for group,indices in groups.items():
            summaries[group]={"n":len(indices),
                "correct_lower":sum(records[i]["correct_lower"] for i in indices),
                "correct_upper":sum(records[i]["correct_upper"] for i in indices),
                "unknown":sum(records[i]["conditional_RNE_action"] is None for i in indices)}
        if label!="ANCHOR":
            baseline=observations["ANCHOR"]
            summaries["versus_anchor"]={
                "certified_action_changes":sum(records[i]["conditional_RNE_action"] is not None
                    and baseline[i]["conditional_RNE_action"] is not None
                    and records[i]["conditional_RNE_action"]!=baseline[i]["conditional_RNE_action"]
                    for i in range(384)),
                "either_unknown":sum(records[i]["conditional_RNE_action"] is None
                    or baseline[i]["conditional_RNE_action"] is None for i in range(384))}
        results[label]=summaries
    save("TRAIN_COMPARISON.private.json",results)
    return {"summaries":results,"exact_readouts":1536,"C_score_calls":0,
        "readout_scope":"conditional original-RNE dot graph; actual consumer not executed",
        "new_holdout_rows":0,"training_only":True,"financial_or_NDU_claim":False,
        "posthoc_field_selection":False}
