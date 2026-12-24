"""New exact saved-value arithmetic; no forward, gradient, F64 law compiler or exp/log."""
from fractions import Fraction as F
import math
from exact_cost import need, record

METRICS=("quality","reward","correct","pixel_error","macs")
FLOAT_METRICS=METRICS[:-1]
CHEAP_FLAGS={"quality_decreases":("quality",-1),"reward_decreases":("reward",-1),
    "MAC_increases":("macs",1),"correctness_decreases":("correct",-1),
    "pixel_error_increases":("pixel_error",1)}
CE_GATES=("root_net_CE_strict_increase","actual_reference_Armijo_quarter")
DENOMINATOR=1<<208
MAX_FRACTIONS=20000000
MAX_BITS=16384


class Arithmetic:
    def __init__(self,checkpoint):
        self.checkpoint=checkpoint
        self.attempted=self.returned=self.max_bits=self.refused=0
        self.first_error=None

    def call(self,label,action):
        if self.attempted>=MAX_FRACTIONS:
            self.refused+=1
            if self.first_error is None:self.first_error=dict(operation=label,type="ValueError",
                message="new_saved_value_Fraction_attempt_cap")
            raise ValueError("new_saved_value_Fraction_attempt_cap")
        self.attempted+=1
        try:
            if self.attempted%4096==0:self.checkpoint()
            value=action()
            self.returned+=1
            need(type(value) is F,"new_exact_Fraction_result")
            bits=max(abs(value.numerator).bit_length(),value.denominator.bit_length())
            self.max_bits=max(self.max_bits,bits)
            need(bits<=MAX_BITS,"new_saved_value_Fraction_bit_cap")
            return value
        except BaseException as error:
            if self.first_error is None:
                self.first_error=dict(operation=label,type=type(error).__name__,message=str(error))
            raise

    def ratio(self,n,d=1):return self.call("ratio",lambda:F(n,d))
    def f64(self,value):
        need(type(value) is float and math.isfinite(value),"finite_saved_scalar")
        return self.call("F64_word_to_exact_fraction",lambda:F.from_float(value))
    def add(self,a,b):return self.call("add",lambda:a+b)
    def sub(self,a,b):return self.call("sub",lambda:a-b)
    def mul(self,a,b):return self.call("mul",lambda:a*b)
    def div(self,a,b):return self.call("div",lambda:a/b)

    def saved(self,value):
        need(type(value) is dict and set(value)=={"numerator_hex","denominator_hex"},
             "saved_reduced_fraction_record")
        parts=[]
        for key in ("numerator_hex","denominator_hex"):
            word=value[key]
            need(type(word) is str and 1<=len(word)<=4096,"bounded_saved_fraction_word")
            integer=int(word,16)
            need(hex(integer)==word and abs(integer).bit_length()<=MAX_BITS,"canonical_saved_fraction_word")
            parts.append(integer)
        need(parts[1]>0,"saved_positive_denominator")
        result=self.ratio(*parts)
        need((result.numerator,result.denominator)==tuple(parts),"saved_fraction_already_reduced")
        return result

    def expectation(self,n,values):
        need(len(n)==len(values)==320,"complete_saved_leaf_scores")
        total=self.ratio(0)
        for count,value in zip(n,values):
            total=self.add(total,self.mul(self.f64(value),count))
        return self.div(total,DENOMINATOR)

    def report(self):
        return dict(attempted=self.attempted,returned=self.returned,refused=self.refused,maximum_bits=self.max_bits,
            attempt_cap=MAX_FRACTIONS,bit_cap=MAX_BITS,first_error=self.first_error,
            scope="Every Fraction returned by this module; the two fixed legacy cost-proof constructors per call are separately bounded and counted.")


def record_map(values):
    return {key:record(value) for key,value in values.items()}


class Fold:
    def __init__(self,seed,k,ids,arithmetic):
        self.seed,self.k,self.ids,self.a=seed,k,ids,arithmetic
        self.rows=0
        self.totals={role:{key:self.a.ratio(0) for key in METRICS} for role in ("baseline","candidate")}
        self.integer_MAC_sum=self.a.ratio(0)
        self.negatives={key:[] for key in CHEAP_FLAGS}

    def add(self,index,identifier,means,cost):
        need(index==self.rows<512 and identifier==self.ids[index],"new_diagnostic_complete_row_order")
        delta={key:self.a.sub(means["candidate"][key],means["baseline"][key]) for key in METRICS}
        exact=self.a.saved(cost["expected_MAC_delta"])
        need(exact==delta["macs"],"new_full_law_matches_original_integer_MAC_identity")
        self.integer_MAC_sum=self.a.add(self.integer_MAC_sum,exact)
        for role in self.totals:
            for key in METRICS:self.totals[role][key]=self.a.add(self.totals[role][key],means[role][key])
        flags={}
        for key,(metric,sign) in CHEAP_FLAGS.items():
            flags[key]=delta[metric]<0 if sign<0 else delta[metric]>0
            if flags[key]:self.negatives[key].append(dict(input_index=index,identifier=identifier))
        self.rows+=1
        return dict(schema="hepta.new-saved-NPZ.cheap-row.v1",seed=self.seed,k=self.k,
            input_index=index,identifier=identifier,mean_before=record_map(means["baseline"]),
            mean_after=record_map(means["candidate"]),delta=record_map(delta),negative_flags=flags,
            integer_MAC_identity=cost,new_CE_evaluation_status="not_evaluated",
            new_root_CE=None,new_Armijo=None,original_trace_restored=False)

    def finish(self,original):
        need(self.rows==512 and original["rows"]==512 and original["seed"]==self.seed
             and original["input_ids"]==self.ids,"same_complete_saved_context_set")
        means={role:{key:self.a.div(v,512) for key,v in values.items()} for role,values in self.totals.items()}
        delta={key:self.a.sub(means["candidate"][key],means["baseline"][key]) for key in METRICS}
        mac=self.a.div(self.integer_MAC_sum,512)
        need(mac==delta["macs"],"complete_new_mean_integer_MAC_identity")
        gates=dict(mean_quality_nondecrease=delta["quality"]>=0,mean_pixel_error_nonincrease=delta["pixel_error"]<=0,
                   mean_path_MAC_nonincrease=delta["macs"]<=0)
        comparisons={}
        for field,values in (("mean_before",means["baseline"]),("mean_after",means["candidate"]),("mean_delta",delta)):
            need(type(original[field]) is dict and set(original[field])==set(METRICS),"complete_original_mean_fields")
            comparisons[field]=all([value==self.a.saved(original[field][key]) for key,value in values.items()])
        comparisons["mean_integer_MAC_delta"]=mac==self.a.saved(original["mean_integer_MAC_delta"])
        comparisons["cheap_actual_checks"]=gates==original["cheap_actual_checks"]
        comparisons["negative_rows"]=all(original["negative_rows"][key]==value for key,value in self.negatives.items())
        comparisons["negative_counts"]=all(original["negative_counts"][key]==len(value) for key,value in self.negatives.items())
        return dict(schema="hepta.new-saved-NPZ.cheap-trial.v1",seed=self.seed,k=self.k,rows=self.rows,
            input_ids=self.ids,mean_before=record_map(means["baseline"]),mean_after=record_map(means["candidate"]),
            mean_delta=record_map(delta),mean_integer_MAC_delta=record(mac),new_cheap_checks=gates,
            new_root_CE_strict_increase=None,new_Armijo_quarter=None,new_CE_evaluation_status="not_evaluated",
            negative_rows=self.negatives,negative_counts={key:len(v) for key,v in self.negatives.items()},
            comparisons_to_retained_SUMMARY=comparisons,all_requested_saved_value_comparisons_equal=all(comparisons.values()),
            original_CE_status=original["CE_evaluation_status"],original_root_gain=original["root_net_CE_gain"],
            historical_CE_values_are_not_newly_verified=True,original_trace_restored=False,
            original_history_gate_released=False,proposal_adopted=False,real_holdout_qualified=False)
