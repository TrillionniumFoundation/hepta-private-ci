"""Independent finite reference: enumerate hidden-state 0-1 loss.
No candidate import, interval update, calibration, or model simulation.
"""
from fractions import Fraction
import re

M=1<<30
FRACTION_KEYS={"numerator","denominator"}
RESULT_KEYS={
 "schema","status","declared_bindings","posterior_denominator","lower_units",
 "upper_units","baseline","opposite_zero_one_gain_lower","accuracy_only",
 "cost_accounted","external_premises_authenticated","parameter_coverage_authenticated",
 "full_box_state_provenance_authenticated","same_information_set_authenticated",
 "ordinary_action_executed","MIB1_or_rebind_calls","new_label_count","model_calls"}
FALSE_FIELDS=("external_premises_authenticated","parameter_coverage_authenticated",
 "full_box_state_provenance_authenticated","same_information_set_authenticated",
 "ordinary_action_executed")
ID_FIELDS=("history_id","state_snapshot_id","calibration_id","baseline_id","epoch_contract_id")

def record(f):
    return {"numerator":str(f.numerator),"denominator":str(f.denominator)}

class LossEnumerationReference:
    def __init__(self):
        self.metrics={"records":0,"positive_records":0,"negative_records":0,
          "probability_points":0,"state_loss_terms":0,"candidate_calls":0,
          "max_integer_bits":0,"cost_records":0,"missing_cost_records":0}

    def bounded(self,f):
        bits=max(abs(f.numerator).bit_length(),f.denominator.bit_length())
        self.metrics["max_integer_bits"]=max(self.metrics["max_integer_bits"],bits)
        if bits>4096:raise ValueError("independent reference integer cap")
        return f

    def parse_result_fraction(self,value):
        if type(value) is not dict or set(value)!=FRACTION_KEYS:
            raise ValueError("fraction record shape")
        n,d=value["numerator"],value["denominator"]
        if (type(n) is not str or type(d) is not str
                or re.fullmatch(r"0|-?[1-9][0-9]*",n) is None
                or re.fullmatch(r"[1-9][0-9]*",d) is None
                or len(n)>1300 or len(d)>1300):
            raise ValueError("fraction canonical decimal")
        ni,di=int(n),int(d)
        f=self.bounded(Fraction(ni,di))
        if (f.numerator,f.denominator)!=(ni,di):
            raise ValueError("fraction not reduced")
        return f

    def input_cost(self,wire):
        if wire["wire_type"]=="native" and wire["value"] is None:return None
        if wire["wire_type"]!="tuple" or len(wire["items"])!=2:
            raise ValueError("positive reference input cost")
        n,d=wire["items"]
        if type(n) is not int or type(d) is not int or n<0 or d<=0:
            raise ValueError("positive reference cost domain")
        return self.bounded(Fraction(n,d))

    def verify(self,row,out):
        self.metrics["records"]+=1
        checks=[]
        result={"id":row["id"],"checks":checks,"reference_points":[],
          "candidate_called_by_reference":False}
        def check(name,condition):
            checks.append({"name":name,"pass":condition is True})
        def exact_fraction(name,value,want):
            try:check(name,self.parse_result_fraction(value)==want)
            except Exception as error:
                checks.append({"name":name,"pass":False,
                  "parse_error":{"type":type(error).__name__,"message":str(error)}})
        try:
            check("identity",out["id"]==row["id"])
            check("expected_success_state",out["ok"] is row["expect"]["ok"])
            check("argument_shape_unchanged",out["arguments_unchanged"] is True)
            if not row["expect"]["ok"]:
                self.metrics["negative_records"]+=1
                check("rejection_type",out["error"]["type"]==row["expect"]["error_type"])
                check("rejection_exact_message",out["error"]["message"]==row["expect"]["error_message"])
                check("no_result_on_rejection",out["result"] is None)
                result["expected_rejection"]=row["expect"]
            else:
                self.metrics["positive_records"]+=1
                v=row["arguments"];r=out["result"]
                check("no_error_on_success",out["error"] is None)
                check("exact_result_fields",type(r) is dict and set(r)==RESULT_KEYS)
                check("schema",r["schema"]=="a053.conditional-baseline-guard.source-only.v1")
                check("frozen_source_only_status",r["status"]=="SOURCE_ONLY_CONDITIONAL_PROPOSAL")
                check("declared_bindings_only",r["declared_bindings"]=={k:v[k] for k in ID_FIELDS})
                check("Q30_denominator",r["posterior_denominator"]==str(M))
                check("endpoints",r["lower_units"]==str(v["lower_units"])
                      and r["upper_units"]==str(v["upper_units"]))
                check("baseline_exact_integer",type(r["baseline"]) is int and r["baseline"]==v["baseline"])
                for field in FALSE_FIELDS:check(field,r[field] is False)
                for field in ("MIB1_or_rebind_calls","new_label_count","model_calls"):
                    check(field,type(r[field]) is int and r[field]==0)
                lo=self.bounded(Fraction(v["lower_units"],M))
                hi=self.bounded(Fraction(v["upper_units"],M))
                points=(lo,hi,self.bounded((2*lo+hi)/3),
                        self.bounded((lo+2*hi)/3),self.bounded((lo+hi)/2))
                b=v["baseline"];other=next(a for a in (0,1) if a!=b)
                risks=[]
                for i,q in enumerate(points):
                    self.metrics["probability_points"]+=1
                    probabilities={0:self.bounded(1-q),1:q}
                    point_risks={};terms={}
                    for action in (0,1):
                        terms[action]={}
                        value=Fraction(0)
                        for hidden in (0,1):
                            self.metrics["state_loss_terms"]+=1
                            term=self.bounded(probabilities[hidden]*int(action!=hidden))
                            terms[action][hidden]=term
                            value=self.bounded(value+term)
                        point_risks[action]=value
                    gain=self.bounded(point_risks[b]-point_risks[other])
                    risks.append(point_risks)
                    result["reference_points"].append({
                      "position":i,"q":record(q),
                      "state_loss_terms":{str(a):{str(x):record(f) for x,f in terms[a].items()} for a in terms},
                      "action_risks":{str(a):record(f) for a,f in point_risks.items()},
                      "baseline_minus_opposite":record(gain)})
                opposite_gains=[self.bounded(x[b]-x[other]) for x in risks]
                minimum_gain=min(opposite_gains)
                exact_fraction("opposite_gain_from_loss_enumeration",
                  r["opposite_zero_one_gain_lower"],minimum_gain)
                accuracy_choice=other if all(x>0 for x in opposite_gains) else b
                accuracy_gains=[self.bounded(x[b]-x[accuracy_choice]) for x in risks]
                a=r["accuracy_only"]
                check("accuracy_fields",set(a)=={"proposed_label","override",
                  "conditional_zero_one_gain_lower","tie_keeps_baseline","net_benefit_claim"})
                check("accuracy_label",type(a["proposed_label"]) is int and a["proposed_label"]==accuracy_choice)
                check("accuracy_override",a["override"] is (accuracy_choice!=b))
                exact_fraction("accuracy_selected_loss_bound",
                  a["conditional_zero_one_gain_lower"],min(accuracy_gains))
                check("tie_keeps_baseline",a["tie_keeps_baseline"] is (minimum_gain==0))
                check("no_accuracy_net_claim",a["net_benefit_claim"] is False)
                screen=self.input_cost(v["screen_cost_upper"])
                switch=self.input_cost(v["switch_cost_upper"])
                expected_cost=None
                if screen is None or switch is None:
                    self.metrics["missing_cost_records"]+=1
                    check("missing_cost_no_net_proposal",r["cost_accounted"] is None)
                else:
                    self.metrics["cost_records"]+=1
                    candidate_net=[self.bounded(g-screen-switch) for g in opposite_gains]
                    cost_choice=other if all(g>0 for g in opposite_gains) and all(n>0 for n in candidate_net) else b
                    charged=self.bounded(screen+(switch if cost_choice!=b else Fraction(0)))
                    selected_net=[self.bounded(x[b]-x[cost_choice]-charged) for x in risks]
                    c=r["cost_accounted"]
                    check("cost_fields",set(c)=={"proposed_label","override","screen_cost_upper",
                      "switch_cost_upper","conditional_chosen_net_gain_lower",
                      "conditional_chosen_net_lower_is_nonnegative",
                      "screen_cost_kept_on_fallback","actual_costs_authenticated"})
                    check("cost_label",type(c["proposed_label"]) is int and c["proposed_label"]==cost_choice)
                    check("cost_override",c["override"] is (cost_choice!=b))
                    exact_fraction("screen_cost",c["screen_cost_upper"],screen)
                    exact_fraction("switch_cost",c["switch_cost_upper"],switch)
                    exact_fraction("net_bound_after_chosen_action_cost",
                      c["conditional_chosen_net_gain_lower"],min(selected_net))
                    check("net_nonnegative_flag",
                      c["conditional_chosen_net_lower_is_nonnegative"] is (min(selected_net)>=0))
                    check("fallback_screen_cost_retained",c["screen_cost_kept_on_fallback"] is True)
                    check("costs_not_authenticated",c["actual_costs_authenticated"] is False)
                    expected_cost={"label":cost_choice,"charged_upper":record(charged),
                      "net_values":[record(x) for x in selected_net],"net_lower":record(min(selected_net))}
                result["expected"]={"accuracy_label":accuracy_choice,
                  "opposite_gain_lower":record(minimum_gain),
                  "accuracy_gain_lower":record(min(accuracy_gains)),"cost_accounted":expected_cost}
        except Exception as error:
            checks.append({"name":"reference_completed","pass":False,
              "error":{"type":type(error).__name__,"message":str(error)}})
        result["passed"]=all(c["pass"] for c in checks)
        return result
