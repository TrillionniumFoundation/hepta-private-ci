"""Twelve finite word cases. No actual matrix, checkpoint archive, model or solver."""
from copy import deepcopy
from fractions import Fraction as F
import time
from vertex_lp_work import ZERO, ONE, need, record
from vertex_lp_fields import ORDER, METRICS
from vertex_saved_calls import failure
from robust_word_slot import WordWork, prepare_matrix, form, verify, build_words, digest
from strict_slots import word
from word_saved_calls import WordCalls

IDS = list(range(512))


def rows(uncertain=False):
    for index in range(2049):
        values = [record(ZERO) for unused in range(96)]
        if index==0 or index>1536:
            values[0] = record(ONE)
        elif uncertain:
            values[0],values[1] = record(F(1,3)),record(F(-1,3))
        else:
            values[0] = record(-ONE)
        item = dict(kind="uniform_root_objective" if index==0 else
            "hard_constraint" if index<=1536 else "root_improvement_constraint",
            coefficients=values,seed=7103,row_number=index,epsilon=[1,512],eta=5,reference_only=True)
        if index:
            local = (index-1)%512
            item.update(input_index=local,identifier=IDS[local],relation="<=0" if index<=1536 else ">0")
            if index<=1536: item["metric"] = METRICS[(index-1)//512]
        yield item


def original(first="0x0.0p+0"):
    values = [first]+["0x0.0p+0"]*95
    result = dict(seed=7103,parameter_changes=0,new_model_calls=0,qualification_fixture_only=True)
    for prefix,start,stop in (("old",0,64),("new",64,96)):
        words = values[start:stop]
        result[prefix+"_bias_hex"] = words
        result[prefix+"_role"] = dict(shape=[stop-start],dtype="torch.float64",
            sha256=digest([float.fromhex(v) for v in words]))
    return result


def witness(uncertain=False):
    point = [record(ZERO) for unused in range(96)]
    point[0] = record(ONE)
    if uncertain: point[1] = record(ONE)
    return dict(schema="hepta.robust-vertex.dyadic-bounds.v1",complete=True,seed=7103,
        positive_direction_verified=True,verified_witness_all_2048_original_rows=True,
        epsilon=[1,512],eta=5,box_norm="infinity",direction_radius=[1,1],
        future_physical_radius=[1,16],future_t_k=list(range(8)),original_rational_rows_preserved=True,
        proof_interval_precision_bits=160,proof_uses_exact_integer_floor_and_ceil=True,
        float_tolerance_used_for_acceptance=False,actual_endpoints_evaluated=False,
        actual_qplus_derivatives_claimed=False,new_model_calls=0,new_AD_calls=0,new_LP_solves=0,
        status="positive_strict_reference_witness_with_gap_bound",point=point,
        qualification_fixture_only=True,actual_H_provenance_claimed=False)


def execute(book,output,checkpoint,state):
    wall,cpu = time.perf_counter_ns(),time.process_time_ns()
    calls = WordCalls(book,output,checkpoint,state)
    outcomes = []
    state.update(outcomes=outcomes,fixture_only=True)
    output.append("EVENTS.jsonl.gz",dict(event="word_qualification_started",
        expected_outcomes=12,expected_APIs=19,actual_inputs_consumed=False))
    def outcome(name,action):
        checkpoint()
        value = action()
        checkpoint()
        outcomes.append(dict(name=name,passed=True,evidence=value))
    def prepare(label,uncertain=False):
        holder = {}
        def callback(observation):
            holder["matrix"] = prepare_matrix(rows(uncertain),IDS,list(ORDER),checkpoint,observation)
            return dict(schema="hepta.robust-vertex.finite-word-preparation.v1",observation=observation,
                        qualifier_only=True,seed=7103,complete=True)
        calls.invoke(label,"matrix_prepare",callback)
        return holder["matrix"]
    def made(label,matrix,words,proof):
        def callback(observation):
            slot = form(matrix,words,proof,0,checkpoint,observation)
            return dict(schema="hepta.robust-vertex.saved-word-form.v1",slot=slot,observation=observation)
        return calls.invoke(label,"word_form",callback)
    def checked(label,matrix,words,proof,saved,expected):
        def callback(observation):
            value = verify(matrix,words,proof,0,saved["slot"],checkpoint,observation)
            need(value is expected,"finite_expected_word_qualification")
            return dict(schema="hepta.robust-vertex.finite-word-check.v1",
                        qualified=value,observation=observation)
        return calls.invoke(label,"word_check",callback)
    base,reference,ordinary = original(),witness(),{}
    def positive():
        ordinary["p"] = prepare("positive_matrix_form")
        ordinary["saved"] = made("positive_form",ordinary["p"],base,reference)
        slot = ordinary["saved"]["slot"]
        need(slot["qualified"] is True and slot["status"]=="word_reference_qualified"
             and slot["reference_rows_checked"]==2048 and slot["changed_words"]==1,
             "finite_full_positive_word_path")
        ordinary["v"] = prepare("positive_matrix_check")
        checked("positive_check",ordinary["v"],base,reference,ordinary["saved"],True)
        return dict(formed=True,checked=True,qualified=True,rows=2048)
    outcome("full_positive_two_role_path",positive)
    def vanishes():
        words = original("0x1.0000000000000p+53")
        saved = made("vanishes_form",ordinary["p"],words,reference)
        need(saved["slot"]["qualified"] is False and saved["slot"]["changed_words"]==0
             and saved["slot"]["root_reference_prediction"]==record(ZERO)
             and saved["slot"]["status"]=="word_reference_rejected","small_step_disappears")
        checked("vanishes_check",ordinary["v"],words,reference,saved,False)
        return dict(qualified=False,strict_root_zero=True)
    outcome("large_original_word_erases_small_step",vanishes)
    def uncertain():
        proof = witness(True)
        p = prepare("uncertain_matrix_form",True)
        saved = made("uncertain_form",p,base,proof)
        need(saved["slot"]["qualified"] is False
             and saved["slot"]["status"]=="word_reference_bounds_unresolved"
             and len(saved["slot"]["hard_upper_positive_indices"])==1536
             and saved["slot"]["root_lower_nonpositive_indices"]==[],
             "true_zero_hard_outer_bounds_remain_unresolved")
        v = prepare("uncertain_matrix_check",True)
        checked("uncertain_check",v,base,proof,saved,False)
        return dict(qualified=False,exact_hard_dot_zero=True,outer_bounds_not_relaxed=True)
    outcome("true_zero_hard_boundary_unresolved",uncertain)

    def rejection(name,role,callback,label):
        def action():
            try:
                calls.invoke(name,role,callback)
            except BaseException as error:
                checkpoint()
                need(type(error) is ValueError and str(error)==label,
                     "only_exact_expected_word_rejection")
                item = state["api_calls"][-1]
                need(item["label"]==name and item.get("failure_saved") is True
                     and item["attempted"] is True and item["returned"] is False
                     and not state["cleanup_failures"],"persisted_local_rejection_only")
                state["active_observation"] = None
                return dict(expected_rejection=label,failure_file=item["failure_file"],
                            failure_identity=item["failure_identity"])
            raise ValueError("expected_word_rejection_did_not_happen")
        outcome(name,action)
    for name,field in (("last_root_bound_tamper","last_root"),("quarter_prediction_tamper","quarter")):
        saved = deepcopy(ordinary["saved"]["slot"])
        if field=="last_root": saved["root_bounds"][-1]["lo"] = record(ZERO)
        else: saved["armijo_reference_threshold"] = record(ZERO)
        rejection(name,"word_check",lambda obs,saved=saved:verify(
            ordinary["v"],base,reference,0,saved,checkpoint,obs),
            "all_saved_word_fields_and_bounds_exact_types")
    saved = deepcopy(ordinary["saved"]["slot"])
    saved["rounded_bias_hex"][0] = "0x1.0000000000000p-3"
    rejection("saved_RN_word_tamper","word_check",lambda obs:verify(
        ordinary["v"],base,reference,0,saved,checkpoint,obs),"saved_RN_even_neighbor")
    rejection("ninth_step_rejected","word_form",lambda obs:form(
        ordinary["p"],base,reference,8,checkpoint,obs),"prepared_fixed_matrix_and_step")

    boundaries = [
        ("even_tie","0x1.0000000000000p+49",record(ONE),
         "0x1.0000000000000p+49","0x1.0000000000000p+49",[]),
        ("odd_tie_one_inward","0x1.0000000000001p+49",record(ONE),
         "0x1.0000000000002p+49","0x1.0000000000001p+49",[0]),
        ("negative_odd_tie_one_inward","-0x1.0000000000001p+49",record(-ONE),
         "-0x1.0000000000002p+49","-0x1.0000000000001p+49",[0]),
        ("zero_direction_keeps_negative_zero","-0x0.0p+0",record(ZERO),
         "-0x0.0p+0","-0x0.0p+0",[]),
        ("subnormal_half_ties_to_zero","0x0.0p+0",dict(numerator_hex="0x1",denominator_hex=hex(1<<1071)),
         "0x0.0p+0","0x0.0p+0",[])]
    def primitive(case,observation):
        name,old_text,direction,rounded,proposed,inward = case
        work = WordWork(checkpoint)
        start,used_cpu = time.perf_counter_ns(),time.process_time_ns()
        try:
            words = [old_text]+["0x0.0p+0"]*95
            old = tuple(word(value,work) for value in words)
            point = tuple(work.read(value) for value in [direction]+[record(ZERO)]*95)
            radius = work.checked(F(1,16))
            a,b,c = build_words(old,point,radius,work,None)
            wanted = ([rounded]+words[1:],[proposed]+words[1:],inward)
            need((a,b,c)==wanted,"declared_word_boundary_output")
            observation["producer_words"] = dict(rounded=list(a),proposed=list(b),inward=list(c))
            saved = dict(rounded_bias_hex=list(a))
            work.partial_words = dict(rounded=[],proposed=[],inward=[])
            a,b,c = build_words(old,point,radius,work,saved)
            need((a,b,c)==wanted,"independent_nearest_word_boundary_output")
            checkpoint()
            observation.update(complete=True,status="word_primitive_verified",fixture_only=True)
            return dict(schema="hepta.robust-vertex.word-boundary.v1",name=name,
                rounded=rounded,proposed=proposed,inward=inward,observation=observation,
                full_matrix_scanned=False,actual_parameter_candidate=False)
        except BaseException as error:
            observation.update(complete=False,status="unresolved_incomplete",failure=failure(error))
            raise
        finally:
            observation.update(arithmetic=work.bound_report(),word_calls=dict(work.word_calls),
                partial_words={k:list(v) for k,v in work.partial_words.items()},
                wall_ns=time.perf_counter_ns()-start,cpu_ns=time.process_time_ns()-used_cpu)
    for case in boundaries:
        name = case[0]
        outcome(name,lambda case=case,name=name:calls.invoke(
            name,"word_boundary",lambda obs:primitive(case,obs)))
    need(len(outcomes)==12 and len(state["api_calls"])==19
         and sum(c.get("failure_saved",False) for c in state["api_calls"])==4
         and sum(c["returned"] and c["role"]=="word_form" for c in state["api_calls"])==3
         and sum(c["returned"] and c["role"]=="word_check" for c in state["api_calls"])==3
         and not state["cleanup_failures"],"complete_fixed_word_qualification_counts")
    checkpoint()
    state["call_accounting"] = calls.report()
    result = dict(schema="hepta.robust-vertex.word-qualification.v1",passed=True,expected_outcomes=12,
        outcomes=outcomes,expected_APIs=19,complete_full_row_forms=3,complete_full_row_checks=3,
        expected_API_rejections=4,word_primitives=5,matrix_preparations=4,
        full_row_scans_including_final_field_rejections=8,actual_inputs_consumed=False,
        new_model_calls=0,new_AD_calls=0,new_LP_calls=0,actual_parameter_candidates=0,
        wall_ns=time.perf_counter_ns()-wall,cpu_ns=time.process_time_ns()-cpu,
        scope="Synthetic fixed geometry and word boundaries; no actual witness or H is fabricated.")
    calls.save("QUALIFICATION.json",result)
    return result
