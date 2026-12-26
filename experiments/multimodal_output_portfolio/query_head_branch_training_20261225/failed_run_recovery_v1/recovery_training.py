"""Reconcile saved iterations; never update a parameter or evaluate a model."""
from retained_arrays import same
from recovery_records import head_seal, gradient_coverage
import recovery_pins as p


def choose(current_ce, current_ndu, trials):
    key = "ndu" if current_ce>=p.HARD_REFERENCE else "external_ce"
    valid=[r for r in trials if current_ce<p.HARD_REFERENCE or r["external_ce"]>=p.HARD_REFERENCE]
    best=min(valid,key=lambda r:(-r[key],r["index"])) if valid else None
    previous=current_ndu if key=="ndu" else current_ce
    return best["index"] if best is not None and best[key]-previous>1e-12 else None


def family(originals, fixed, evaluations, kind, log):
    scope=kind+"_training"
    initial={"weight":fixed["head_w"],"bias":fixed["head_b"]}
    current_head=initial;current=evaluations[0];current_seal=head_seal(initial,kind)
    direction=[r for r in originals.rows if r["phase"]=="training_direction" and r.get("scope")==scope]
    trials=[r for r in originals.rows if r["phase"]=="trial_returned_before_selection" and r.get("scope")==scope]
    history=[r["record"] for r in originals.rows if r["phase"]=="iteration_complete" and r.get("scope")==scope]
    if len(direction)!=16 or len(trials)!=48 or len(history)!=16:
        raise ValueError("Fixed saved training count")
    gradient_records=gradient_coverage(originals,scope,log)
    for i,row in enumerate(history):
        values=current["values"]["values"].values
        phase="ndu_feasible" if values[1]>=p.HARD_REFERENCE else "restore_external_ce"
        d=direction[i]
        if (d["iteration"]!=i or d["phase_name"]!=phase or d["head_seal"]!=current_seal
                or (d["current_ndu"],d["current_ce"])!=values or d["hard_reference_ce"]!=p.HARD_REFERENCE):
            raise ValueError("Saved direction/current snapshot binding")
        if (row["iteration"]!=i or row["phase_name"]!=phase or row["old_head_seal"]!=current_seal):
            raise ValueError("Saved accepted-state predecessor")
        saved_heads=[]
        for j,step in enumerate((.5,.25,.125)):
            r=trials[3*i+j]
            head=originals.extra(scope,"trial_head_"+str(i)+"_"+str(j))
            seal=head_seal(head,kind);evaluation=evaluations[1+3*i+j]
            ndu,ce=evaluation["values"]["values"].values
            expected={"index":j,"step":step,"head_seal":seal,"external_ce":ce,"ndu":ndu}
            if r["iteration"]!=i or r["phase_name"]!=phase or r["trial"]!=expected or row["trials"][j]!=expected:
                raise ValueError("Trial record/actual-return/parameter-word binding")
            saved_heads.append(head)
        selected=choose(values[1],values[0],row["trials"])
        if row["selected_trial"]!=selected or row["accepted"]!=(selected is not None):
            raise ValueError("Original fixed choice on saved values")
        if selected is not None:
            current=evaluations[1+3*i+selected];current_head=saved_heads[selected]
        current_seal=head_seal(current_head,kind)
        accepted=originals.extra(scope,"accepted_state_"+str(i))
        if (not all(same(accepted[k],current_head[k]) for k in accepted)
                or row["head_seal"]!=current_seal
                or (row["ndu"],row["external_ce"])!=current["values"]["values"].values):
            raise ValueError("Accepted-state byte chain")
        log.event("reconciled_saved_iteration",scope=scope,record=row,
                  new_parameter_updates=0,new_model_calls=0)
    return {"initial":evaluations[0],"final":current,"history":history,"final_head":current_head,
        "initial_head":initial,"final_seal":current_seal,"gradient_records":gradient_records}


def menu(originals, fixed, groups, query, static, log):
    values=(groups["static_preparation"][0],query["initial"],query["final"],static["initial"],static["final"])
    heads=({"weight":fixed["head_w"],"bias":fixed["head_b"]},query["initial_head"],query["final_head"],
           static["initial_head"],static["final_head"])
    kinds=("baseline","query","query","static","static")
    records=[]
    for index,(value,head,kind) in enumerate(zip(values,heads,kinds)):
        ndu,ce=value["values"]["values"].values
        records.append({"index":index,"name":p.MENU[index],"ndu":ndu,"external_ce":ce,
            "feasible":ce>=p.HARD_REFERENCE,"head_seal":head_seal(head,kind),
            "path_units":37 if kind=="query" else 19})
    bare=[r for r in originals.rows if r["phase"]=="actual_bare_before_training"]
    if (len(bare)!=1 or bare[0]["value"]!=records[0]["external_ce"]
            or bare[0]["qualified_value"]!=originals.qualification["derived_bare_ce"]
            or records[0]["external_ce"]!=originals.qualification["derived_bare_ce"]
            or bare[0]["original_hard_ce"]!=p.HARD_REFERENCE):
        raise ValueError("The actual bare branch must match its unchanged qualified value")
    old=[r for r in originals.rows if r["phase"]=="complete_menu_before_selection"]
    log.event("reconstructed_menu_before_assert",candidates=records,original_menu=old)
    if len(old)!=1 or old[0]["candidates"]!=records or old[0]["hard_reference_ce"]!=p.HARD_REFERENCE:
        raise ValueError("The complete five-item saved menu differs")
    feasible=[r for r in records if r["feasible"]]
    selected=min(feasible,key=lambda r:(-r["ndu"],r["index"])) if feasible else None
    result={"selected":selected,"candidates":records,"hard_reference_ce":p.HARD_REFERENCE,
        "original_selection_sealed":False,"selection_performed_by_this_readonly_recovery":True,
        "status":"empirically_feasible_selected" if selected is not None else "no_feasible_candidate",
        "original_baseline_replaced":False}
    log.event("recovered_selection",result=result)
    return result,values,heads
