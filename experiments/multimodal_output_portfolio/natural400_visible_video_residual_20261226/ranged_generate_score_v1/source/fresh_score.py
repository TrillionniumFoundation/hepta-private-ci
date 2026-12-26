"""Score only after all 48 actual bundles. No fitting, arm reselection or replay."""
from fractions import Fraction as Q
from hashlib import sha256
import math
import neural_media_codecs as codec
import natural400_media as media
import conditional_repair as route
import anchored_prefix as anchor_api
import fresh_generate as generation
from fresh_io import parse,checked,canonical

def external_term(net):
    if type(net) is not Q:raise TypeError("Exact saved quality minus exact fee")
    value=math.exp(-4*float(net))
    if not math.isfinite(value) or value<=0:raise ValueError("Positive finite diagnostic exponential")
    return value

def release_targets(cohort,gate,observed_manifest,private_root,private_manifest_raw,private_manifest_sha,*,meter):
    current=generation.ready(cohort)
    if gate!=current:raise ValueError("Every complete generation must precede target release")
    if type(private_manifest_raw) is not bytes or sha256(private_manifest_raw).hexdigest()!=private_manifest_sha:
        raise ValueError("Root-bound private preparation manifest")
    manifest=parse(private_manifest_raw)
    if (manifest.get("schema")!="natural400.fresh-private-targets.v2"
        or manifest.get("selected_sha256")!=observed_manifest["selected_manifest_sha256"]
        or manifest.get("public_manifest_sha256")!=sha256(canonical(observed_manifest)).hexdigest()
        or len(manifest["rows"])!=16):
        raise ValueError("Exactly the frozen cohort targets")
    meter.snapshot("all48_closed_before_private_target_open",current)
    all_targets=[]
    for index,(desc,visible) in enumerate(zip(manifest["rows"],observed_manifest["rows"])):
        raw=checked(private_root,{k:desc[k] for k in ("name","bytes","sha256")},4*1024**2)
        meter.snapshot("private_target_row_original_%02d"%index,raw)
        if sha256(raw).hexdigest()!=visible["private_target_commitment"]:raise ValueError("Private commitment differs")
        row=parse(raw)
        if row["ordinal"]!=index or row["episode_id"]!=visible["episode_id"] or row["group_id"]!=visible["group_id"]:
            raise ValueError("No row substitution")
        targets=[]
        for mode,item in enumerate(row["targets"]):
            value=checked(private_root,item,2*1024**2)
            meter.snapshot("private_target_bytes_%02d_%d"%(index,mode),value)
            target=meter.call("fresh_actual_target_decode",codec.decode,mode,value)
            if not target[0]:raise ValueError("Actual canonical target decoding")
            targets.append(target)
        if len(targets)!=4:raise ValueError("Four complete target modalities")
        all_targets.append(tuple(targets))
    return tuple(all_targets)

def score(cohort,targets,*,meter):
    gate=generation.ready(cohort)
    if type(targets) is not tuple or len(targets)!=16:raise ValueError("Complete released target cohort")
    by_mode={name:[] for name in generation.MODES}
    for index,(arms,target) in enumerate(zip(cohort,targets)):
        for row in arms:
            if row["identity"]!=generation.identity(row):raise ValueError("Returned generation changed")
            fee=anchor_api._path_fee(row["anchor"].packet,row["decision"])
            if row["fees"]!=fee:raise ValueError("Original full tariff changed")
            hard=meter.call("fresh_actual_joint_quality",media.exact_reward,row["anchor"].packet,row["emitted"],target)
            gross=hard["joint"]
            if type(gross) is not Q or not 0<=gross<=1:raise ValueError("Exact actual joint hard quality")
            net=gross-fee["external_total_fee"]
            term=meter.call("fresh_external_exp",external_term,net)
            answer={"ordinal":index,"mode":row["mode"],"generation_identity":row["identity"],
                "gross_exact":gross,"qualities_exact":hard["per_modality"],"fee":fee,
                "net_exact":net,"external_term_f64":term,
                "ndu_context_exact":net,"stop_only_no_extra_cubic":True}
            meter.snapshot("fresh_scored_actual_row",answer);by_mode[row["mode"]].append(answer)
    summaries={}
    for mode,rows in by_mode.items():
        terms=tuple(r["external_term_f64"] for r in rows)
        mass=math.fsum(terms)/16
        summary={"mode":mode,"complete_rows":16,"terms_f64":terms,"moment_f64":mass,
                 "external_ce_f64":-math.log(mass)/4,"ndu_f64":-math.log(mass)/4,
                 "basis":"empirical equal weights on sixteen newly prepared participants",
                 "strict_interval_certificate":False,"population_guarantee":False,
                 "automatic_deployment_or_training":False}
        meter.snapshot("fresh_actual_arm_summary",summary);summaries[mode]=summary
    return {"generation_gate":gate,"rows":{k:tuple(v) for k,v in by_mode.items()},"summaries":summaries}

def analytic_matched_policy(cohort,scored,*,meter):
    """Derive saved-payoff counterfactual fees, never label the H arm executed."""
    records=[]
    for index,arms in enumerate(cohort):
        # fixed_repair already produced actual geometry and the repaired payload.
        geo=arms[1]["geometry"]
        decision=meter.call("fresh_analytic_H_decision",route.choose,geo,route.EXPECTED_OWNER,"hepta_continuation")
        mode="fixed_repair" if decision["repair"] else "fixed_no_repair"
        gross=scored["rows"][mode][index]["gross_exact"]
        common=arms[0]["fees"]["setup_fee"]+arms[0]["fees"]["copy_fee"]
        direct_units=16+int(decision["repair"]);h_units=16+19*int(decision["repair"])
        direct=gross-direct_units*route.PRICE-common
        counter=gross-h_units*route.PRICE-common
        gap=direct-counter
        expected=18*route.PRICE if decision["repair"] else Q()
        if gap!=expected:raise ValueError("Exact same-decision fee identity")
        # For repair, x = G-9P. For x >= 0, rho,kappa >= 0 imply H(x,x)<=x.
        nonnegative_terminal=(gross-9*route.PRICE)>=0
        row={"ordinal":index,"same_decision":decision,"saved_gross_exact":gross,
             "matched_direct_external_net_exact":direct,"H_fee_counterfactual_external_net_exact":counter,
             "direct_minus_H_exact":gap,"H_actual_physical_ticks":0,
             "H_actual_innovation_calls":0,"H_actual_c0_calls":0,
             "H_actually_executed":False,"matched_direct_actually_executed_as_separate_arm":False,
             "payload_source_generation_identity":arms[1 if decision["repair"] else 0]["identity"],
             "x_nonnegative":nonnegative_terminal,
             "conditional_ndu_upper_bound_exact":counter if (not decision["repair"] or nonnegative_terminal) else None,
             "ndu_scope":"Equal child payoff; fixed nonnegative rho,kappa; stop does not pass through H",
             "z_definition":"sqrt(p)*sqrt(1-p)*(V_plus-V_minus), no factor 2",
             "paid_router_1P_is_not_this_19P_policy":True}
        meter.snapshot("fresh_analytic_policy_matched_row",row);records.append(row)
    return tuple(records)
