"""Hard reports only, two mode-specific gates and one final immutable choice."""
from fractions import Fraction as Q
import hashlib
import math
import hard_acceptance as hard
import natural400_core as core
import natural400_bank as bank

MARGIN=Q(1,1<<24)
FEASIBILITY=Q(0)
CONTRACT="natural400.original8train.actual-hard.empirical-row-law.eta4.cap52.price1/2000."+bank.BANK_SHA

def payload_identity(generations):
    digest=hashlib.sha256(b"natural400.training.complete-emission-manifest.v1")
    count=0
    for group in generations:
        digest.update(group.tree.identity.encode("ascii"))
        for path in sorted(group.emissions,key=lambda p:(len(p),p)):
            digest.update(repr(path).encode("ascii")+b"\0")
            for item in group.emissions[path]:
                digest.update(item["observation_identity"].encode("ascii"))
                for raw in item["payloads"]:
                    digest.update(len(raw).to_bytes(8,"big"));digest.update(raw)
                count+=1
    return digest.hexdigest(),count

def make_report(pooled,generations):
    if pooled["scope"]!="actual_hard" or len(generations)!=4:
        raise ValueError("Actual complete four-batch hard report only")
    mode="static" if pooled["static"] else "dynamic"
    for group in generations:
        if group.tree.owner.identity!=pooled["owner_identity"] or group.tree.static!=pooled["static"]:
            raise ValueError("Payload and actual objective owners differ")
    ce,ndu=float(pooled["external_ce"]),float(pooled["recursive_ndu"])
    if not math.isfinite(ce) or not math.isfinite(ndu):raise ValueError("Finite returned hard scalars")
    payload,count=payload_identity(generations)
    return hard.report({"scope":"actual_hard","arithmetic":"reported_binary64_values",
        "comparison_contract":CONTRACT,"deployment_contract":core.PROFILE+":"+mode,
        "generator_identity":pooled["owner_identity"],"payload_manifest":payload,
        "kernel_source_id":pooled["kernel_source_id"],"role":mode,
        "ce":(Q.from_float(ce),)*2,"ndu":(Q.from_float(ndu),)*2,
        "actual_emission_rows":count,"CE_f64_hex":ce.hex(),"NDU_f64_hex":ndu.hex(),
        "batch_size":2,"scope_notes":"Actual complete offline graph; no full-tree cost confused with path tariff"})

def baseline_report(initial):
    h=hashlib.sha256(b"natural400.training.historical-static.v1")
    for row in initial.emissions[()]:
        for raw in row["payloads"]:h.update(len(raw).to_bytes(8,"big"));h.update(raw)
    return hard.report({"scope":"actual_hard","arithmetic":"reported_binary64_values",
        "comparison_contract":CONTRACT,"deployment_contract":core.PROFILE+":historical-static-N8",
        "generator_identity":initial.owner.identity,"payload_manifest":h.hexdigest(),
        "kernel_source_id":initial.kernel.source_id,"role":"static",
        "ce":(Q.from_float(initial.historical_ce),)*2,
        "ndu":(Q.from_float(initial.historical_ndu),)*2,
        "actual_emission_rows":8,"CE_f64_hex":initial.historical_ce.hex(),
        "NDU_f64_hex":initial.historical_ndu.hex(),"batch_size":8,
        "scope_notes":"Independent pretraining-frozen successful qualification C baseline"})

def phase(report,baseline):
    hard.compatible(report,baseline)
    return "feasible" if report["ce"][0]>=baseline["ce"][1]+FEASIBILITY else "restore"

def decide(incumbent,candidate,baseline):
    return hard.decide(incumbent,candidate,baseline,phase=phase(incumbent,baseline),
        feasibility_margin=FEASIBILITY,ce_margin=MARGIN,ndu_margin=MARGIN,ce_monotone_stage2=True)

def menu(baseline,incumbent,trial_reports):
    if set(incumbent)!={"dynamic","static"} or len(trial_reports)!=3:
        raise ValueError("Two incumbent modes and exactly three trial mode pairs")
    rows=[{"name":"historical_static_B","trial":None,"role":"static","report":baseline,
           "accepted":True,"historical_feasible":True,"gate":None}]
    for role in ("static","dynamic"):
        report=incumbent[role];hard.compatible(report,baseline)
        feasible=report["ce"][0]>=baseline["ce"][1]
        rows.append({"name":"incumbent_"+role,"trial":None,"role":role,"report":report,
            "accepted":feasible,"historical_feasible":feasible,"gate":None})
    for index,reports in enumerate(trial_reports):
        if set(reports)!={"static","dynamic"}:raise ValueError("Every candidate needs matching static")
        if reports["static"]["generator_identity"]!=reports["dynamic"]["generator_identity"]:
            raise ValueError("Static must share this entire candidate generator including heads")
        for role in ("static","dynamic"):
            report=reports[role];gate=decide(incumbent[role],report,baseline)
            rows.append({"name":"trial"+str(index)+"_"+role,"trial":index,"role":role,"report":report,
                "accepted":gate["accepted"],"historical_feasible":report["ce"][0]>=baseline["ce"][1],
                "gate":gate})
    dynamic=[(i,r) for i,r in enumerate(rows) if r["trial"] is not None and r["role"]=="dynamic" and r["accepted"]]
    static=[(i,r) for i,r in enumerate(rows) if r["trial"] is not None and r["role"]=="static" and r["accepted"]]
    if dynamic:
        objective="ce" if phase(incumbent["dynamic"],baseline)=="restore" else "ndu"
        training_position,training=max(dynamic,key=lambda item:(item[1]["report"][objective][0],-item[0]))
    elif static:
        training_position,training=max(static,key=lambda item:(item[1]["report"]["ndu"][0],-item[0]))
    else:
        training_position,training=2,rows[2]
    final_trial=training["trial"]
    # A below-B Phase-I step can advance training but is not risk-feasible
    # deployment. The incumbent and final generator each keep both modes.
    feasible=[]
    for i,row in enumerate(rows):
        allowed=row["trial"] is None or (final_trial is not None and row["trial"]==final_trial)
        row["in_final_generator_menu"]=allowed
        if allowed and row["historical_feasible"] and row["accepted"]:
            feasible.append((i,row))
    position,selected=max(feasible,key=lambda item:(item[1]["report"]["ndu"][0],-item[0]))
    comparisons=[hard.compare_same_generator(reports["dynamic"],reports["static"],
                       ce_margin=Q(0),ndu_margin=Q(0)) for reports in (incumbent,*trial_reports)]
    return {"rows":tuple(rows),"training_menu_index":training_position,
        "training_trial":final_trial,"training_role":training["role"],
        "training_owner_identity":training["report"]["generator_identity"],
        "training_phase":phase(incumbent["dynamic"],baseline),
        "training_checkpoint_and_deployment_choice_are_separate":True,
        "selected_menu_index":position,"selected_name":selected["name"],
        "selected_trial":selected["trial"],"selected_role":selected["role"],
        "selected_owner_identity":selected["report"]["generator_identity"],
        "modewise_same_generator_comparisons":tuple(comparisons),"historical_B_replaced":False,
        "all_original_targets_used":8,"eval_used_for_choice":False,
        "matched_static_training_control_run":False,"global_or_constraint_optimality_claimed":False}
