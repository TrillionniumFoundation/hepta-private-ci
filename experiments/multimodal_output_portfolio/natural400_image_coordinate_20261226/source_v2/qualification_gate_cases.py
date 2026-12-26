"""Four complete real-CE gates; all fixtures are independent exact rationals."""
from fractions import Fraction as Q
import image_coordinate_exact_gate as gate
from qualification_support import dyadic_prefixes, aggregates, verify_divisions, vector

GATE_CASES = (
  {"name":"G01_three_bounds_certified","old":Q(0),"new":Q(1,4),
   "historical":Q(1,8),"baseline":Q(1,16),"delta":Q(1,32),
   "expected":(True,True,True,True),"expected_divisions":1802},
  {"name":"G02_intervals_overlap_keep_incumbent","old":Q(1,4),
   "new":Q(1,4)+Q(1,1<<200),"historical":Q(0),"baseline":Q(0),
   "delta":Q(1,1<<202),"expected":(False,False,True,True),"expected_divisions":1800},
  {"name":"G03_original_real_law_is_stronger","old":Q(0),"new":Q(1,8),
   "historical":Q(1,4),"baseline":Q(0),"delta":Q(1,64),
   "expected":(False,True,False,True),"expected_divisions":1800},
  {"name":"G04_original_word_threshold_is_stronger","old":Q(0),"new":Q(1,8),
   "historical":Q(1,16),"baseline":Q(1,4),"delta":Q(1,64),
   "expected":(False,True,True,False),"expected_divisions":1802},
)

def run_gate_cases(rec):
    rows=[]
    for fixture in GATE_CASES:
        name=fixture["name"]
        request={k:vector(fixture[k]) for k in ("old","new","historical")}
        request.update({k:fixture[k] for k in ("baseline","delta")})
        record,error,_=rec.invoke(name,"gate",request,
            lambda request=request:gate.certify_actual_net_rewards(request["old"],
                request["new"],request["historical"],request["baseline"],request["delta"],
                check=rec.check,retain=rec.prefix))
        answer=record["answer"]; p=rec.case_prefixes(record)
        dy=dyadic_prefixes(p); ag=aggregates(p)
        checks={"complete_26_enclosures":len(dy)==26,
                "complete_gate_record":len(ag)==1 and ag[0]["result"]==answer,
                "all_integer_identities":all(verify_divisions(v) for v in dy)}
        if answer is None:
            checks["complete_return"]=False
        else:
            flags=tuple(answer[k] for k in (
              "certified","true_CE_improves_by_at_least_delta",
              "true_CE_at_least_original_historical_real_CE",
              "true_CE_at_least_fixed_word_baseline"))
            checks.update({
              "separate_bound_results":flags==fixture["expected"],
              "original_exact_word_threshold":answer["baseline_exact_word_value"]==fixture["baseline"],
              "fixed_enclosure_counts":answer["enclosures_requested"]==answer["enclosures_returned"]==26,
              "fixed_series_count":answer["series_steps_returned"]==832,
              "fixed_division_count":answer["directed_divisions_returned"]==fixture["expected_divisions"],
              "hard_gate_still_required":answer["reported_F64_and_owner_gate_still_required"] is True,
              "noncertification_is_not_worse":answer["inconclusive_means_keep_incumbent_not_candidate_worse"] is True})
            if name=="G02_intervals_overlap_keep_incumbent":
                by_label={v["label"]:v["answer"] for v in ag[0]["completed"]}
                old,new=by_label["old_0"],by_label["candidate_0"]
                checks.update({
                  "true_identical_row_gain_exceeds_delta":fixture["new"]-fixture["old"]>fixture["delta"],
                  "outward_intervals_overlap":max(old["lower"],new["lower"])<=min(old["upper"],new["upper"]),
                  "finite_precision_refuses_change":answer["certified"] is False})
        rows.append(rec.verify(record,error,checks=checks))
    return rows
