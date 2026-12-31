"""Descriptive paired counts; no IID interval, probability mapping, or selection."""
from collections import defaultdict
from fractions import Fraction
import math

def require(condition, message):
    if not condition:
        raise ValueError(message)

def predict(score):
    require(type(score) in (int,float) and math.isfinite(score), "Finite binary score required")
    return 1 if score > 0 else -1

def fraction_record(value):
    return dict(exact=str(value), approximate=float(value))

def summarize(rows):
    require(bool(rows), "A nonempty complete paired stratum is required")
    groups=defaultdict(list)
    for row in rows:
        groups[(row["split"],row["scenario"],row["seed"])].append(row)
    pairs=[]
    totals=dict(rows=len(rows), mirror_pairs=len(groups), prior_correct=0, candidate_correct=0,
        old_correct_lost=0, old_errors_repaired=0, both_correct=0, both_wrong=0,
        changed_predictions=0, prior_zero_scores=0, candidate_zero_scores=0)
    for key,pair in sorted(groups.items()):
        require(len(pair)==2 and {r["mirror"] for r in pair}=={-1,1},
                "Complete mirror source pair required")
        ordered=sorted(pair,key=lambda r:-r["mirror"])
        first,second=ordered
        require(first["row_id"]+1==second["row_id"] and first["label"]==-second["label"],
                "Paired truth/row identities differ")
        require(first["kind"]==second["kind"], "Paired family differs")
        before=after=repairs=losses=0
        for row in ordered:
            old,new=row["fields"]["prior"],row["fields"]["candidate"]
            require(old["prediction"]==predict(old["score"]) and new["prediction"]==predict(new["score"]),
                    "Predictions must use the fixed original zero tie rule")
            a=old["prediction"]==row["label"]
            b=new["prediction"]==row["label"]
            before+=a;after+=b;repairs+=not a and b;losses+=a and not b
            totals["both_correct"]+=a and b
            totals["both_wrong"]+=not a and not b
            totals["changed_predictions"]+=old["prediction"]!=new["prediction"]
            totals["prior_zero_scores"]+=old["score"]==0.
            totals["candidate_zero_scores"]+=new["score"]==0.
        totals["prior_correct"]+=before;totals["candidate_correct"]+=after
        totals["old_correct_lost"]+=losses;totals["old_errors_repaired"]+=repairs
        pairs.append(dict(split=key[0],scenario=key[1],kind=first["kind"],seed=key[2],
            row_ids=[r["row_id"] for r in ordered],
            original_input_sha256=[r["observation_input_f64le_sha256"] for r in ordered],
            prior_correct=before,candidate_correct=after,old_correct_lost=losses,
            old_errors_repaired=repairs,net_correct=after-before,
            pair_accuracy_change=fraction_record(Fraction(after-before,2))))
    net=totals["candidate_correct"]-totals["prior_correct"]
    require(net==totals["old_errors_repaired"]-totals["old_correct_lost"],"Paired decomposition mismatch")
    require(sum(p["net_correct"] for p in pairs)==net, "Source-pair aggregation mismatch")
    margins={}
    for field in ("prior","candidate"):
        lowers=[Fraction(r["fields"][field]["exact_signed_margin_lower"]) for r in rows]
        actual=[r["label"]*r["fields"][field]["score"] for r in rows]
        margins[field]=dict(minimum_actual_signed_margin=min(actual),
            minimum_exact_certified_signed_margin=str(min(lowers)),
            certified_strictly_positive_rows=sum(v>0 for v in lowers),
            certified_margin_at_least_original_mu_rows=sum(v>=Fraction(1,10000) for v in lowers),
            negative_actual_signed_margin_rows=sum(v<0 for v in actual))
    return dict(**totals,net_correct=net,
        prior_accuracy=fraction_record(Fraction(totals["prior_correct"],len(rows))),
        candidate_accuracy=fraction_record(Fraction(totals["candidate_correct"],len(rows))),
        paired_accuracy_change=fraction_record(Fraction(net,len(rows))),
        margins=margins,source_pairs=pairs,
        inference_scope="Descriptive fixed historical rows; correlated mirrors are grouped, no sampling CI or population claim.")

def task_budget(scenario_summaries):
    def gain(name):
        return Fraction(scenario_summaries[name]["paired_accuracy_change"]["exact"])
    static=[n for n in scenario_summaries if n in ("static_iid","static_long_shift")]
    dynamic=[n for n in scenario_summaries if n not in static]
    require(bool(static) and bool(dynamic),"Original static/dynamic scenario strata required")
    checks={name: gain(name)>=(Fraction(1,20) if name in static else -Fraction(1,50))
            for name in scenario_summaries}
    return dict(criterion="Original R2 descriptive finite-panel +5 percentage points static / at most -2 protected",
        per_scenario=checks,all_scenarios_pass=all(checks.values()),
        new_field_selected_from_evaluation=False,production_adoption=False,
        scope="Historical fixed-candidate comparison only; failure never changes which field is evaluated.")
