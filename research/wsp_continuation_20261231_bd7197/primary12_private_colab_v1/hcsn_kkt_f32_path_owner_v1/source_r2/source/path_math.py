"""One finite fixed-target path; no solver, quality score, or domain construction."""
from fractions import Fraction as Q
import hashlib
import arithmetic as A
import exact_f32 as E
import payload_check as P
import saved_custody as C
import saved_decode as D
import shared as S

_STARTED=False

class Rounder:
    def __init__(self,a):
        self.a=a;self.original_decode=E.nonnegative_f32_value
        self.initial=E.nonnegative_f32_value
        E.nonnegative_f32_value=self.decode
    def decode(self,word):
        S.need(self.a.mark("RNE_internal_F32_decode_attempted")<=52920,"RNE_DECODE_CAP")
        self.a.due()
        value=self.original_decode(word)
        self.a.check(value);self.a.mark("RNE_internal_F32_decode_completed");return value
    def round(self,value):
        S.need(self.a.mark("RNE_attempted")<=1512,"RNE_CALL_CAP")
        self.a.due();self.a.check(value)
        ans=E.nearest_even_half_word(value)
        self.a.check(ans["value"]);self.a.check(ans["half_value_error"])
        n=ans["binary_search_comparisons"]
        S.need(type(n) is int and 0<=n<=31,"PER_RNE_SEARCH_CAP")
        S.need(self.a.mark("RNE_search_comparisons_returned",n)<=46872,"TOTAL_RNE_SEARCH_CAP")
        self.a.mark("RNE_completed");return ans
    def close(self): E.nonnegative_f32_value=self.initial

def slack_digest_update(h,name,wire):
    body=S.json_bytes({"name":name,"slack":wire})
    h.update(len(body).to_bytes(8,"big"));h.update(body)

def preflight(data,a,journal):
    outcomes=[]
    for label,point in (("ANCHOR",data["anchor"]),(D.KINDS[0],data["targets"][0]),
                        (D.KINDS[1],data["targets"][1])):
        journal.emit("PREFLIGHT_INTENT",{"label":label,"rows":379})
        h=hashlib.sha256();zero=[]
        for i,row in enumerate(data["rows"]):
            value=a.row(row,point,"preflight");wire=A.qwire(value)
            a.mark("slack_sign_tests_completed")
            S.need(wire==data["saved_slacks"][label][row[0]],"SAVED_SLACK_EXACT_IDENTITY")
            S.need(value>=0,"PREFLIGHT_ORIGINAL379")
            if value==0:zero.append(i)
            slack_digest_update(h,row[0],wire)
        out={"label":label,"all379_pass":True,"exact_saved_slacks_match":True,
             "zero_slack_indices":zero,"slack_sequence_sha256":h.hexdigest()}
        journal.emit("PREFLIGHT_RETURN",out);outcomes.append(out)
    S.need(a.counts.get("preflight_rows_completed")==1137,"PREFLIGHT_COUNT")
    return outcomes

def trial_rows(data,point,a):
    bits=bytearray(48);failed=[];h=hashlib.sha256();budget=None
    for i,row in enumerate(data["rows"]):
        value=a.row(row,point,"trial");wire=A.qwire(value)
        a.mark("slack_sign_tests_completed")
        if value>=0:bits[i//8]|=1<<(i%8)
        else:failed.append(i)
        if i==12:budget=wire
        slack_digest_update(h,row[0],wire)
    return {"rows_completed":379,"all379_pass":not failed,"pass_bits_lsb_first_hex":bytes(bits).hex(),
            "failed_row_indices":failed,"row_names_from":"DOMAIN_LAYOUT.private.json",
            "slack_sequence_sha256":h.hexdigest(),"original_parent_budget_slack":budget}

def run(inputs,a,journal,save):
    global _STARTED
    S.need(_STARTED is False,"NO_PATH_REENTRY");_STARTED=True
    a.mark("fixed_path_attempted")
    journal.emit("SAVED_INPUT_DECODE_INTENT",{"original_failed_archive_retained":True})
    a.mark("saved_custody_attempted")
    records,custody=C.read_saved_archive(inputs["original_archive"],a.due)
    a.mark("saved_custody_completed")
    data=D.decode_inputs(inputs,records,a)
    state=P.check_original(data,a)
    S.need(a.counts.get("selected_member_CRC_reads_completed")==5 and
           a.counts.get("NPY_header_literal_parses_completed")==2,"SELECTED_FIELD_READ_COUNTS")
    save("BYTE_CUSTODY.json",S.json_bytes(custody))
    layout={"schema":"hepta.primary12-hcsn.f32-path.domain-layout.v1",
            "rows":[{"index":i,"name":r[0]} for i,r in enumerate(data["rows"])],
            "protected_TRAIN_metadata":data["source_rows"],
            "partition":{"nonnegative":12,"parent_budget":1,"protected_TRAIN":354,"finite_hull":12},
            "original_old48_words":list(data["old48_words"]),
            "current_payload":S.descriptor(data["current"]),"parent_payload":S.descriptor(data["parent"]),
            "full_coefficients_source":"pinned original journal HCSN_DOMAIN ordinal53, unchanged",
            "TRAIN_features_labels_decoded":False}
    save("DOMAIN_LAYOUT.private.json",S.json_bytes(layout))
    journal.emit("SAVED_INPUT_DECODE_RETURN",{"input_rationals":4988,"rows":379,
                 "targets":2,"physical_fields":2,"TRAIN_features_labels_decoded":False})
    pf=preflight(data,a,journal);save("PREFLIGHT.private.json",S.json_bytes(pf))
    rounder=Rounder(a);outcomes=[]
    try:
        for which,kind in enumerate(D.KINDS):
            a.due();a.mark("target_paths_attempted")
            target_halves=tuple(a.div(x,Q(2)) for x in data["targets"][which])
            for x in target_halves:
                S.need(max(abs(x.numerator).bit_length(),x.denominator.bit_length())<=4097,
                       "DERIVED_HALF_INPUT_4097_BITS")
            journal.emit("TARGET_PATH_INTENT",{"target_index":which,"objective_label":kind,
                         "max_trials":64,"quality_selection":False})
            accepted=None
            for k in range(64):
                a.due();S.need(a.mark("trials_attempted")<=128,"TRIAL_CAP")
                fallback=(k==63)
                journal.emit("TRIAL_INTENT",{"target_index":which,"trial_index":k,
                             "tau":{"numerator":0 if fallback else 1,
                                    "denominator":1 if fallback else 1<<k},
                             "raw_original_fallback":fallback})
                if fallback:
                    words=state["half_words"];values=state["half_values"];ties=[]
                    a.mark("explicit_raw_fallbacks_attempted")
                else:
                    tau=Q(1,1<<k);rounded=[]
                    for original,target in zip(state["half_values"],target_halves):
                        ideal=a.add(original,a.mul(tau,a.sub(target,original)))
                        rounded.append(rounder.round(ideal))
                    words=tuple(x["word"] for x in rounded)
                    values=tuple(x["value"] for x in rounded)
                    ties=[i for i,x in enumerate(rounded) if x["nearest_even_tie"]]
                point=tuple(a.mul(Q(2),x) for x in values)
                checks=trial_rows(data,point,a)
                raw=data["current"] if fallback else P.materialize(data["current"],state["half_words"],words)
                a.mark("trial_payload_materializations_completed")
                changed_words=sum(raw[j:j+4]!=data["current"][j:j+4] for j in range(0,384,4))
                report={"target_index":which,"trial_index":k,"objective_label":kind,
                        "tau":{"numerator":0 if fallback else 1,"denominator":1 if fallback else 1<<k},
                        "raw_original_fallback":fallback,"half_words":list(words),
                        "effective_coefficients":[A.qwire(x) for x in point],
                        "nearest_even_tie_coordinates":ties,
                        "changed_effective_coefficients":sum(x!=y for x,y in zip(point,data["anchor"])),
                        "physical_changed_words":changed_words,"payload_sha256":S.sha(raw),**checks}
                journal.emit("TRIAL_RETURN",report);a.mark("trials_completed")
                if fallback:a.mark("explicit_raw_fallbacks_completed")
                if checks["all379_pass"]:
                    accepted=(words,raw,report);break
            S.need(accepted is not None,"ORIGINAL_FALLBACK_MUST_PASS_OR_FAIL_BINDING")
            words,raw,report=accepted
            journal.emit("INDEPENDENT_PAYLOAD_INTENT",{"target_index":which,"rows":379})
            physical=P.independent_payload(data,state,words,raw,a)
            tag="HCSN_L1" if which==0 else "HCSN_L2"
            files=[save(tag+".f32le",raw)]
            npy=P.npy_bytes(raw);files.append(save(tag+".npy",npy))
            files.append(save(tag+".npz",P.npz_bytes(npy,tag+".npy")))
            files.append(save(tag+".PHYSICAL_CHECK.private.json",S.json_bytes(physical)))
            status="ORIGINAL_WORDS_NO_EDIT" if raw==data["current"] else "F32_FIXED_PATH_FEASIBLE_CHANGED"
            result={"target_index":which,"objective_label":kind,"status":status,
                    "selected_trial":report,"files":files,
                    "independent_all379_pass":True,"old48_words_bit_equal":True,
                    "L2_quantity":"HALF_PHYSICAL_POSTERIOR_WEIGHTED_L2_SQUARED; 2*objective_value is physical posterior squared norm",
                    "new_objective_computed":False,"actual_F64_consumer_checked":False,
                    "quality_or_NDU_improvement_claimed":False,"discrete_global_optimality_claimed":False}
            save(tag+".RESULT.private.json",S.json_bytes(result))
            a.mark("target_paths_completed")
            journal.emit("INDEPENDENT_PAYLOAD_RETURN",{"target_index":which,"payload_sha256":S.sha(raw),
                         "all379_pass":True,"status":status})
            outcomes.append(result)
    finally:rounder.close()
    S.need(len(outcomes)==2 and a.counts.get("final_rows_completed")==758,"TWO_TARGETS_COMPLETE")
    S.need(a.counts.get("row_mul_completed",0)<=604884 and
           a.counts.get("row_add_completed",0)<=655291,"DENSE_ROW_OPERATION_CAPS")
    a.mark("fixed_path_completed")
    return {"schema":"hepta.primary12-hcsn.f32-path.result.v1","execution_id":S.RUN,
            "status":"COMPLETED_FIXED_TWO_TARGET_PATHS","outcomes":outcomes,
            "arithmetic":a.snapshot(),"original_failed_run_preserved":True,
            "domain_rows":379,"protected_TRAIN_rows":354,"parent_budget":4,
            "target_selection_was_predeclared":True,"actual_F64_consumer_checked":False,
            "model_forward_gradient":0,"solver_proposer_domain_builder":0,"fixtures":0,
            "task_RNG_calls":0,"quality_or_NDU_improvement_claimed":False,
            "production_adoption_admitted":False,"outside_exit_required":True}
