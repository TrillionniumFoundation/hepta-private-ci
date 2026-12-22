"""Finite terminal-family selection after complete cold and current zero-reference gates."""
from fractions import Fraction as F
from common_seed_admission import need, fraction, pair, SEED
from common_actual_family import ARMS, LABELS

def bounds(value):
    need(type(value) is list and len(value)==2,"finite exact interval")
    low,high = map(fraction,value)
    need(low<=high,"ordered exact interval")
    return low,high

def seed_member(seed):
    assessment = seed["assessment"]
    law = assessment["laws"]["legacy_hamilton16"]
    probabilities = law["leaf_probabilities"]
    need(len(probabilities)==8 and all(len(p)==73 for p in probabilities),"whole seed primary leaf law")
    fee = F(0)
    for row in probabilities:
        for index,p in enumerate(row):
            depth = 0 if index==0 else 1 if (index-1)%9==0 else 2
            fee += fraction(p)*F((10,15,19)[depth],64)/8
    return dict(label="seed",checkpoint_sha256=SEED,scientific_eligible=True,
                mean=law["profiles"]["mean"]["interval"],
                ndu=law["profiles"]["implicit_cubic_q8over9"]["interval"],
                expected_fee=pair(fee),rank=0)

def select(seed, candidates, cold_receipt):
    need(cold_receipt["schema"]=="terminal-common-theta-complete-cold-family.v1"
         and cold_receipt["status"]=="complete" and cold_receipt["all_nine_byte_equal"] is True
         and tuple(row["label"] for row in cold_receipt["comparisons"])==LABELS
         and len(candidates)==9 and tuple(row["summary"]["label"] for row in candidates)==LABELS,
         "actual complete cold receipt before every selection")
    need(all(row["whole_checkpoint_equal"] and row["whole_layout_equal"]
             and row["whole_edit_equal"] and row["whole_endpoint_equal"]
             and row["whole_assessment_equal"] and row["whole_structure_equal"]
             and len(row["archives"])==8 and all(a["whole_bytes_equal"] for a in row["archives"])
             for row in cold_receipt["comparisons"]),
         "no warm Boolean or partial cold menu can enter selection")
    references = [row["summary"] for row in candidates if row["summary"]["arm"] == "resource"]
    need(len(references) == 3 and all(
         row["candidate"]["checkpoint"]["sha256"] == SEED
         and row["policy_frozen_to_thetaF"] is True for row in references),
         "three actual zero roles with identical thetaF checkpoint bytes")
    reference_rows = [dict(label=row["label"],scientific_eligible=row["scientific_eligible"],
                           all96=row["all_original_96_pass"],
                           counts_membership=row["counts_membership_eligible"],
                           checkpoint=row["candidate"]["checkpoint"],
                           assessment=row["assessment"]) for row in references]
    reference_values_equal = all(
        row["objectives"] == references[0]["objectives"]
        and row["expected_fees"] == references[0]["expected_fees"] for row in references)
    if not all(row["scientific_eligible"] for row in references) or not reference_values_equal:
        return dict(schema="terminal-common-theta-training-selection.v1",
                    status="reference_not_reproduced",selection=None,selected=None,
                    common_seed_sha256=SEED,zero_reference_roles=reference_rows,
                    three_zero_reference_values_equal=reference_values_equal,
                    strict_ndu_advantage_over_entire_mean_family=False,
                    complete_cold_receipt_required=True,
                    original_nine_endpoints=[row["endpoint"] for row in candidates],
                    automatic_adoption=False,heldout_used=False,
                    global_neural_optimality_proved=False)
    for item in candidates:
        row = item["summary"]
        need(not row["scientific_eligible"] or (
             row["all_original_96_pass"] and row["counts_membership_eligible"]
             and row["policy_frozen_to_thetaF"] and row["fine64_actual_gate_required"]),
             "eligible rows retain all actual gates; no historical proxy admission")
    historical = seed_member(seed)
    initial = dict(historical)
    initial.update(mean=references[0]["objectives"]["mean"],
                   ndu=references[0]["objectives"]["implicit_cubic_q8over9"],
                   expected_fee=references[0]["expected_fees"]["legacy_hamilton16"],
                   actual_current_zero_reference=True)
    families,selected,status = {},{},{}
    for arm in ARMS:
        family = [dict(initial)]
        for index,item in enumerate(candidates):
            row = item["summary"]
            if row["arm"]!=arm:
                continue
            family.append(dict(label=row["label"],checkpoint_sha256=row["candidate"]["checkpoint"]["sha256"],
                               scientific_eligible=row["scientific_eligible"],
                               mean=row["objectives"]["mean"],
                               ndu=row["objectives"]["implicit_cubic_q8over9"],
                               expected_fee=row["expected_fees"]["legacy_hamilton16"],rank=1+index%3,
                               original_endpoint=item["endpoint"]))
        need(len(family)==4,"seed plus complete three-point family")
        eligible = [r for r in family if r["scientific_eligible"]]
        need(eligible and eligible[0]["label"]=="seed","common seed in every family")
        for member in eligible:
            low,high = bounds(member["mean"])
            need(low==high and member["expected_fee"] is not None,"exact mean and fee")
            bounds(member["ndu"])
        if arm=="mean":
            choice = min(eligible,key=lambda r:(-bounds(r["mean"])[0],r["rank"]))
            decision = "EXACT_MEAN_MAXIMUM_WITH_FIXED_TIE_ORDER"
        elif arm=="resource":
            choice = min(eligible,key=lambda r:(fraction(r["expected_fee"]),r["rank"]))
            decision = "EXACT_EXPECTED_FEE_MINIMUM_WITH_FIXED_TIE_ORDER"
        else:
            choice = min(eligible,key=lambda r:(-bounds(r["ndu"])[0],r["rank"]))
            lo,hi = bounds(choice["ndu"])
            tied = [r for r in eligible if bounds(r["ndu"])[1]>=lo]
            unique = all(r["label"]==choice["label"] or lo>bounds(r["ndu"])[1] for r in eligible)
            decision = ("STRICT_INTERVAL_MAXIMUM" if unique
                        else "FIXED_LOWER_BOUND_RECOMMENDATION_NOT_SEPARATED")
            status["ndu_unresolved_candidates"] = [r["label"] for r in tied]
        families[arm]=family
        selected[arm]=choice
        status[arm]=decision
    competitors = [r for r in families["mean"] if r["scientific_eligible"]]
    upper = max(bounds(r["ndu"])[1] for r in competitors)
    lower = bounds(selected["ndu"]["ndu"])[0]
    margin = lower-upper
    return dict(schema="terminal-common-theta-training-selection.v1",status="complete",
                common_seed_sha256=SEED,zero_reference_roles=reference_rows,
                three_zero_reference_values_equal=True,historical_seed_values=historical,
                actual_current_seed_reference=initial,
                primary_law="legacy_hamilton16",primary_profile="implicit_cubic_q8over9",
                complete_cold_receipt_required=True,families=families,selected=selected,
                decision_status=status,strong_mean_competitors=competitors,
                max_complete_eligible_mean_family_upper=pair(upper),
                selected_ndu_lower=pair(lower),strong_mean_margin=pair(margin),
                strict_ndu_advantage_over_entire_mean_family=margin>0,
                no_HS_or_pass_count_objective_ranking=True,duplicate_roles_retained=True,
                holdout_used=False,global_neural_optimality_proved=False,
                encoder_training_or_deployment_adoption=False)
