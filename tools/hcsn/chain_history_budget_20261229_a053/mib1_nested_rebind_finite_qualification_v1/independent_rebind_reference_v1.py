"""Independent finite Fraction/byte reference; never imports candidate modules."""
from fractions import Fraction

Q, M, INTEGER_BITS = 65536, 1073741824, 4096
FLAGS = ("external_premises_authenticated","parameter_coverage_verified",
         "consumer_commit_performed","numerical_qualification_inherited",
         "observation_or_label_consumed")
STATUS = "SOURCE_ONLY_CONDITIONAL_REBIND_PROPOSAL_NOT_CONSUMER_ADMISSION"

def rational_record(value):
    return {"numerator":str(value.numerator),"denominator":str(value.denominator)}

def prefix(spec,fixtures):
    if "ascii" in spec:
        return spec["ascii"].encode("ascii")
    return fixtures[spec["file"]]

def encode_words(words):
    # Independent of struct.Struct and the candidate codec.
    return (b"MIB1"+b"".join(int(value).to_bytes(4,"little") for value in words)).hex()

def decode_words(raw_hex):
    raw=bytes.fromhex(raw_hex)
    if len(raw)!=32 or raw[:4]!=b"MIB1":
        raise ValueError("reference codec length/magic")
    words=[int.from_bytes(raw[i:i+4],"little") for i in range(4,32,4)]
    pl,pu,hl,hu,cursor,lo,hi=words
    if not (1<=pl<=pu<Q and 0<=hl<=hu<=Q and 0<=cursor<(1<<32)
            and 0<=lo<=hi<=M and (cursor!=0 or lo==hi==M//2)):
        raise ValueError("reference codec domain")
    return words

def raw_words(spec):
    return spec["box"]+[spec["cursor"]]+spec["interval"]

def direction(lo,hi):
    return 1 if 2*lo>M else (-1 if 2*hi<=M else 0)

class Reference:
    def __init__(self,document,fixtures):
        self.document=document
        self.fixtures=fixtures
        self.cases={row["id"]:row for row in document["cases"]}
        self.tracks={row["id"]:row for row in document["continuations"]}
        self.accepted={}
        self.track_states={}
        self.seen=[]
        self.profile={key:0 for key in document["expected"]["candidate_profile"]}
        self.metrics={"records":0,"assertions":0,"failed_assertions":0,
            "weight_updates":0,"maximum_fraction_integer_bits":0,
            "all_model_basis_positive_records":0,"accepted_chain_records":0,
            "semantic_noncoverage_records":0,"expected_rejections":0,
            "continuation_records":0,"risk_differences":0,
            "candidate_calls_by_reference":0,"long_history_filter_updates":0}

    def bounded(self,value):
        bits=max(abs(value.numerator).bit_length(),value.denominator.bit_length())
        self.metrics["maximum_fraction_integer_bits"]=max(
            self.metrics["maximum_fraction_integer_bits"],bits)
        if bits>INTEGER_BITS:
            raise ArithmeticError("reference rational integer cap")
        return value

    def evolve(self,weights,p,h,symbol):
        """Unnormalized two-state law: transition matrix, then emission."""
        self.metrics["weight_updates"]+=1
        minus,plus=weights
        predicted_minus=self.bounded(minus*(1-h)+plus*h)
        predicted_plus=self.bounded(minus*h+plus*(1-h))
        emission_minus=1-p if symbol=="+" else p
        emission_plus=p if symbol=="+" else 1-p
        return (self.bounded(predicted_minus*emission_minus),
                self.bounded(predicted_plus*emission_plus))

    def posterior(self,weights):
        denominator=self.bounded(weights[0]+weights[1])
        if denominator<=0:
            raise ArithmeticError("reference observation must have positive mass")
        return self.bounded(weights[1]/denominator)

    def expected_history(self,spec):
        fields=dict(self.document["defaults"]["history"],**spec["history_fields"])
        return dict(fields,observations_ascii=prefix(spec["prefix"],self.fixtures).decode("ascii"))

    def prove_authored_old_inclusion(self,row,words,history):
        pl,pu,hl,hu,cursor,lo,hi=words
        if cursor==0:
            return history=="" and lo==hi==M//2, "uniform-X0-exact-half"
        if history=="+":
            return (Fraction(lo,M)<=Fraction(pl,Q)
                    and Fraction(pu,Q)<=Fraction(hi,M)), "first-plus-q-equals-p-for-all-h"
        if lo==0 and hi==M:
            return True,"full-probability-support"
        if pl==pu==Q//2 and lo==hi==M//2:
            return all(c in "+-" for c in history),"half-likelihood-analytic-induction-no-replay"
        return False,"no-authored-all-model-basis"

    def rejection_trigger(self,row):
        ident=int(row["id"][1:])
        spec=row.get("current")
        box=row["new_box"]["items"]
        if ident==0:
            return row["new_box"]["kind"]=="list"
        if ident==1:
            return any(type(v) is not int for v in box)
        if ident==2:
            return len(box)!=4
        if 3<=ident<=8:
            pl,pu,hl,hu=box
            return not (1<=pl<=pu<Q and 0<=hl<=hu<=Q)
        if 9<=ident<=12:
            pl,pu,hl,hu=box
            a,b,c,d=spec["box"]
            return (1<=pl<=pu<Q and 0<=hl<=hu<=Q
                    and not (a<=pl<=pu<=b and c<=hl<=hu<=d))
        if 13<=ident<=18:
            return row["expected_current"]!="same_object" and bool(row["expected_current"])
        if ident==19:
            return spec["cursor"]!=len(prefix(spec["prefix"],self.fixtures))
        if ident==20:
            return any(c not in (43,45) for c in prefix(spec["prefix"],self.fixtures))
        if ident==21:
            return len(prefix(spec["prefix"],self.fixtures))==65537
        if 22<=ident<=24:
            return bool(spec["history_fields"])
        if 25<=ident<=27:
            return spec["raw_kind"] in ("bytearray","short31","bad_magic")
        if ident==28:
            return type(spec["generation"]) is bool
        if ident==29:
            return int(spec["generation"])==(1<<64)-1
        if ident==30:
            return row["premises"]["kind"]=="dict"
        if 31<=ident<=38:
            return bool(row["premises"]["overrides"])
        if ident==39:
            return spec["cursor"]==0 and spec["interval"]!=[M//2,M//2]
        if ident==40:
            current=self.accepted[row["current_from"]]["replacement"]
            expected=self.accepted[row["expected_from"]]["replacement"]
            return current["generation"]!=expected["generation"]
        return False

    def check_value(self,row,original,check,out):
        expect=row["expect"]
        check("expected_success",original["ok"] is expect["ok"])
        check("exact_failure_or_success_phase",original["phase"]==expect["phase"])
        check("static_exact_call_vector",
              original["calls"]==self.document["call_vectors"][row["call_vector"]])
        if not expect["ok"]:
            check("no_success_result",original["result"] is None)
            check("typed_rejection",original["error"]["type"]=="RebindRejected")
            check("exact_rejection_code",original["error"]["code"]==expect["code"])
            check("frozen_input_exhibits_rejection",self.rejection_trigger(row))
            self.metrics["expected_rejections"]+=1
            return
        result=original["result"]
        check("success_has_no_error",original["error"] is None)
        check("source_only_status",result["status"]==STATUS)
        for name in FLAGS:
            check(name+"_remains_false",result[name] is False)
        check("checked_and_unchecked_obligations_are_separate",
              len(result["checked_invariants"])==6 and len(result["unchecked_obligations"])==7)
        actual_current=result["expected_current"]
        actual_new=result["replacement"]
        old=decode_words(actual_current["state_hex"])
        new=decode_words(actual_new["state_hex"])
        if row["kind"]=="chain":
            previous=self.accepted[row["current_from"]]
            expected_raw=previous["replacement"]["state_hex"]
            expected_generation=previous["replacement"]["generation"]
            expected_history=previous["expected_current"]["history"]
            expected_premises=previous["declared_premises"]
            self.metrics["accepted_chain_records"]+=1
        else:
            spec=row["current"]
            expected_raw=encode_words(raw_words(spec))
            expected_generation=spec["generation"]
            expected_history=self.expected_history(spec)
            expected_premises=dict(self.document["defaults"]["premises"],
                                   **row["premises"]["overrides"])
        check("original_current_raw_bytes",actual_current["state_hex"]==expected_raw)
        check("original_generation",actual_current["generation"]==expected_generation)
        check("complete_exact_prefix_and_contract",actual_current["history"]==expected_history)
        check("declared_premises_not_rewritten",result["declared_premises"]==expected_premises)
        check("same_replacement_history_object",actual_new["same_history_object_as_expected"] is True
              and actual_new["different_history"] is None)
        check("generation_exact_increment",int(actual_new["generation"])==int(expected_generation)+1)
        check("unchanged_cursor_and_interval",new[4:]==old[4:])
        check("only_parameter_words_rebound",new[:4]==row["new_box"]["items"]
              and encode_words(new)==actual_new["state_hex"])
        check("closed_nested_box",old[0]<=new[0]<=new[1]<=old[1]
              and old[2]<=new[2]<=new[3]<=old[3])
        check("unchanged_immediate_decision",direction(*old[-2:])==direction(*new[-2:]))
        check("cursor_full_history_binding",new[4]==len(expected_history["observations_ascii"]))
        out["old_box"]=old[:4]
        out["new_box"]=new[:4]
        out["unchanged_interval_q30"]=new[-2:]
        out["generation"]=actual_new["generation"]
        out["history_bytes"]=new[4]
        if row.get("semantic_witness") is True:
            weights=self.evolve((Fraction(1,2),Fraction(1,2)),
                                Fraction(3,4),Fraction(0),"+")
            truth=self.posterior(weights)
            check("semantic_false_old_inclusion_is_visible",
                  truth==Fraction(3,4) and not Fraction(old[5],M)<=truth<=Fraction(old[6],M))
            out["semantic_witness_posterior"]=rational_record(truth)
            out["all_model_inclusion_established"]=False
            out["meaning"]="conditional declaration accepted; historical truth not authenticated"
            self.metrics["semantic_noncoverage_records"]+=1
        elif row["kind"]=="chain":
            check("chain_reuses_previously_checked_inclusion",
                  row["current_from"]=="P01" and row["current_from"] in self.accepted)
            out["all_model_inclusion_established"]="conditional-transfer-of-authored-input-lemma"
        else:
            valid,basis=self.prove_authored_old_inclusion(
                row,old,expected_history["observations_ascii"])
            check("authored_all_old_models_inclusion_lemma",valid)
            out["analytic_basis"]=basis
            out["all_model_inclusion_established"]="authored-functional-premise-only"
            self.metrics["all_model_basis_positive_records"]+=1
        if row["id"]=="P02":
            check("same_box_raw_state_identical",actual_new["state_hex"]==actual_current["state_hex"])
        if row["id"]=="P06":
            check("last_generation_accepted",int(actual_new["generation"])==(1<<64)-1)
        if row["id"]=="P08":
            check("legal_full_65536_byte_boundary",new[4]==65536
                  and expected_history["observations_ascii"]=="+-"*32768)
            check("long_prefix_has_no_candidate_step",
                  original["calls"]["mib1_step"]==original["calls"]["ratio_bounds"]==0)
        self.accepted[row["id"]]=result

    def check_continuation(self,original,check,out):
        track_id,index_text=original["id"].rsplit("_",1)
        index=int(index_text)
        track=self.tracks[track_id]
        row=self.cases[track["from"]]
        p=self.bounded(Fraction(*track["true_p"]))
        h=self.bounded(Fraction(*track["true_h"]))
        source=self.accepted[track["from"]]
        if index==1:
            weights=(Fraction(1,2),Fraction(1,2))
            initial_prefix=prefix(row["current"]["prefix"],self.fixtures).decode("ascii")
            for symbol in initial_prefix:
                weights=self.evolve(weights,p,h,symbol)
            current_old=source["expected_current"]["state_hex"]
            current_new=source["replacement"]["state_hex"]
            self.track_states[track_id]={"weights":weights,"old_raw":current_old,
                                       "new_raw":current_new,"index":0}
        state=self.track_states[track_id]
        check("consecutive_track_order",state["index"]+1==index)
        check("fixed_non_grid_true_p",(p*Q).denominator!=1)
        check("fixed_non_grid_true_h",(h*Q).denominator!=1)
        symbol=track["suffix"][index-1]
        check("observation_order",original["observation"]==(1 if symbol=="+" else -1))
        weights=self.evolve(state["weights"],p,h,symbol)
        truth=self.posterior(weights)
        old=decode_words(original["old_state_hex"])
        new=decode_words(original["new_state_hex"])
        old_before=decode_words(state["old_raw"])
        new_before=decode_words(state["new_raw"])
        check("fixed_old_box",old[:4]==old_before[:4])
        check("fixed_new_box",new[:4]==new_before[:4])
        check("each_cursor_increments_once",old[4]==old_before[4]+1
              and new[4]==new_before[4]+1 and old[4]==new[4])
        check("true_fixed_parameter_inside_new_box",
              Fraction(new[0],Q)<=p<=Fraction(new[1],Q)
              and Fraction(new[2],Q)<=h<=Fraction(new[3],Q))
        check("independent_true_posterior_inside_new_interval",
              Fraction(new[5],M)<=truth<=Fraction(new[6],M))
        check("independent_true_posterior_inside_old_interval",
              Fraction(old[5],M)<=truth<=Fraction(old[6],M))
        check("new_box_branch_enclosure_subset_old_branch",
              old[5]<=new[5]<=new[6]<=old[6])
        check("independent_codec_roundtrip",encode_words(new)==original["new_state_hex"]
              and encode_words(old)==original["old_state_hex"])
        expected_direction=direction(*new[-2:])
        check("decision_from_exact_integer_interval",original["decision"]==expected_direction)
        differences=[]
        check("exactly_two_same_information_baselines",
              [a["baseline"] for a in original["actions"]]==[-1,1])
        for pair in original["actions"]:
            baseline,action=pair["baseline"],pair["action"]
            check("decision_or_baseline_"+str(baseline),
                  action==(expected_direction or baseline) and action in (-1,1))
            chosen_risk=1-truth if action==1 else truth
            baseline_risk=1-truth if baseline==1 else truth
            difference=self.bounded(chosen_risk-baseline_risk)
            check("same_information_risk_nonincrease_"+str(baseline),difference<=0)
            differences.append({"baseline":baseline,"action":action,
                                "conditional_risk_difference":rational_record(difference)})
            self.metrics["risk_differences"]+=1
        vector="continuation_first" if index==1 else "continuation"
        check("exact_step_codec_decision_counts",
              original["calls"]==self.document["call_vectors"][vector])
        out.update(true_posterior=rational_record(truth),true_p=rational_record(p),
            true_h=rational_record(h),new_interval_q30=new[-2:],old_interval_q30=old[-2:],
            risk_differences=differences,scope="fixed-authored-truth-functional-check")
        self.track_states[track_id]={"weights":weights,"old_raw":original["old_state_hex"],
                                   "new_raw":original["new_state_hex"],"index":index}
        self.metrics["continuation_records"]+=1

    def check_record(self,original):
        checks=[]
        out={"id":original["id"],"checks":checks}
        def check(name,condition):
            passed=condition is True
            checks.append({"name":name,"pass":passed})
            self.metrics["assertions"]+=1
            self.metrics["failed_assertions"]+=int(not passed)
        try:
            check("frozen_record_order",
                  original["id"]==self.document["record_ids"][self.metrics["records"]])
            check("profile_key_closure",set(original["calls"])==set(self.profile))
            for key,value in original["calls"].items():
                check("nonnegative_count_"+key,type(value) is int and value>=0)
                self.profile[key]+=value
            self.seen.append(original["id"])
            if original["kind"]=="value":
                check("fixed_value_kind",original["id"] in self.cases)
                self.check_value(self.cases[original["id"]],original,check,out)
            else:
                check("fixed_continuation_kind",original["kind"]=="continuation"
                      and original["ok"] is True and original["phase"]=="continuation")
                self.check_continuation(original,check,out)
        except Exception as exc:
            out["exception"]={"type":type(exc).__name__,"message":str(exc)}
            check("reference_completed_without_exception",False)
        self.metrics["records"]+=1
        out["passed"]=all(c["pass"] for c in checks)
        return out

    def finish(self):
        expected=self.document["expected"]
        counts_match=(
            self.seen==self.document["record_ids"]
            and self.metrics["records"]==68
            and self.metrics["weight_updates"]==21
            and self.metrics["all_model_basis_positive_records"]==9
            and self.metrics["accepted_chain_records"]==1
            and self.metrics["semantic_noncoverage_records"]==1
            and self.metrics["expected_rejections"]==41
            and self.metrics["continuation_records"]==16
            and self.metrics["risk_differences"]==32
            and self.metrics["candidate_calls_by_reference"]==0
            and self.metrics["long_history_filter_updates"]==0
            and self.profile==expected["candidate_profile"])
        return {"schema":"a053.mib1-rebind.independent-reference.v1",
            "metrics":dict(self.metrics),"observed_candidate_profile":dict(self.profile),
            "counts_match":counts_match,
            "passed":counts_match and self.metrics["failed_assertions"]==0,
            "method":"two-state unnormalized Fraction law; independent byte layout; analytic authored inclusion",
            "integer_bit_cap":INTEGER_BITS,"external_premises_authenticated":False,
            "parameter_coverage_verified":False,"ordinary_consumer_calls":0,
            "all_parameter_claim_basis":"separate proof and explicit authored input lemmas, not sampled validation"}

