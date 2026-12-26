"""One exact training-span representative, one storage point, fixed paired arms.

Test arrays and labels are not decoded until the new model is frozen and the
strong all32 D/E prediction gate passes. There is no optimizer or retry path.
"""
import hashlib
import json
import math
import struct
import sys
import time
from fractions import Fraction

def need(ok, why):
    if not ok:
        raise ValueError(why)

def pin(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def fixed_forward(np, author, model, X, arm, split, e, counts, budget, observe, capture_h=False):
    budget(); observe()
    n = 32 if split == "TRAIN" else 2172
    need(X.shape == (n,10),"fixed whole split shape")
    key=arm+"_"+split.lower()
    counts[key+"_forward_intents"]=counts.get(key+"_forward_intents",0)+1
    counts["forward_intents"]=counts.get("forward_intents",0)+1
    need(counts[key+"_forward_intents"]==1 and counts["forward_intents"]<=8,"no duplicate or extra forward")
    captured=[]
    code=author.MLP.hidden.__code__
    def observer(frame,event,arg):
        if frame.f_code is code and event=="return":
            need(isinstance(arg,list) and len(arg)==2 and arg[0].shape==(32,18),"same-call hidden return")
            captured.append(arg[0].astype("<f8",copy=False).tobytes())
    e.event(key+"_FORWARD_ENTER",rows=n)
    if capture_h:
        need(sys.getprofile() is None,"profile observer initially absent")
        sys.setprofile(observer)
    try:
        logits=model.forward(X)
    finally:
        if capture_h:sys.setprofile(None)
    counts[key+"_forward_returns"]=1
    counts["forward_returns"]=counts.get("forward_returns",0)+1
    counts["logical_forward_rows"]=counts.get("logical_forward_rows",0)+n
    need(counts["logical_forward_rows"]<=10956,"complete forward-row budget")
    need(logits.shape==(n,2) and logits.dtype.str=="<f8" and np.isfinite(logits).all(),
         "actual finite F64 logits")
    raw=logits.astype("<f8",copy=False).tobytes()
    e.put(arm+"_"+split+"_LOGITS.f64le",raw)
    pred=logits.argmax(axis=1)
    counts["actual_argmax_rows"]=counts.get("actual_argmax_rows",0)+n
    e.put(arm+"_"+split+"_PREDICTIONS.i64le",pred.astype("<i8").tobytes())
    if capture_h:
        need(len(captured)==1,"one same-call captured H1")
        e.put("A_CURRENT_TRAIN_H1.f64le",captured[0])
    e.event(key+"_FORWARD_RETURN",rows=n)
    budget(); observe()
    return logits,pred,captured[0] if captured else None

def metrics(y,pred):
    confusion=[[0,0],[0,0]]
    for truth,guess in zip(y,pred):confusion[int(truth)][int(guess)]+=1
    need(all(sum(row)>0 for row in confusion),"both fixed label classes present")
    correct=confusion[0][0]+confusion[1][1]
    return {"n":len(y),"correct":correct,"confusion":confusion,"accuracy":correct/len(y),
            "balanced_accuracy":sum(confusion[k][k]/sum(confusion[k]) for k in (0,1))/2}

def experiment(np, author, binding, exact, quantizer, protocol, raw, e, counts, budget, observe):
    saved=binding.bind_originals(raw,protocol,counts)
    e.json("INPUT_BINDING.json",{"roles":{k:pin(v) for k,v in raw.items()},
        "old_three_arm_qualification":"FAILED_EXIT2_UNCHANGED", "old_D_train_gate_passed":True,
        "old_D_negative_LP_reserve_rows":[5],"source_commit":protocol["author_commit"],
        "projection_inputs_only":["old_H","D_incoming19"],"test_selection":False})
    snapshot_id=0
    def sink(phase,value):
        nonlocal snapshot_id
        need(snapshot_id<48 and phase.replace('_','').isalnum(),"finite exact-stage evidence")
        name="EXACT_%02d_%s.json"%(snapshot_id,phase)
        e.json(name,value);snapshot_id+=1
        e.event(phase,snapshot=name)
    e.event("EXACT_PROJECTION_ENTER")
    projected=exact.project_once(raw["old_H"],saved["incoming_raw"],saved["incoming_words"],counts,budget,sink)
    point=projected.pop("projection")
    e.json("EXACT_ROWSPACE_RESULT.json",projected)
    e.event("EXACT_PROJECTION_RETURN",status=projected["status"],rank=projected["rank"])
    summary={"rank":projected["rank"],"exact_status":projected["status"],
             "original_negative_LP_reserve_rows":[5],"old_reserve_not_recomputed":True,
             "candidate_created":False,"train_gate_passed":False,"test_performed":False,
             "test_used_for_selection":False,"production_adoption":False}
    if point is None:
        summary["status"]=projected["status"]
        return summary
    numerators,denominator=point
    budget();observe()
    words,records=[],[]
    need(sys.getprofile() is None,"no previous normalization observer")
    fraction_new_code=Fraction.__new__.__code__
    def integer_call_observer(frame,event,arg):
        if event=="call" and frame.f_code is fraction_new_code:
            counts["scalar_Fraction_total_constructor_calls"]=counts.get("scalar_Fraction_total_constructor_calls",0)+1
            need(counts["scalar_Fraction_total_constructor_calls"]<=2432,"bounded scalar normalization calls")
        if event=="c_call" and arg is math.gcd:
            counts["scalar_Fraction_actual_gcd_calls"]=counts.get("scalar_Fraction_actual_gcd_calls",0)+1
            need(counts["scalar_Fraction_actual_gcd_calls"]<=2432,"bounded scalar gcd calls")
        if event=="c_call" and arg is divmod:
            counts["scalar_RN32_actual_divmod_calls"]=counts.get("scalar_RN32_actual_divmod_calls",0)+1
    sys.setprofile(integer_call_observer)
    try:
        for coordinate,numerator in enumerate(numerators):
            need(abs(numerator).bit_length()<=32768 and denominator.bit_length()<=32768,
                 "bounded direct rational scalar input")
            counts["scalar_Fraction_construction_intents"]=counts.get("scalar_Fraction_construction_intents",0)+1
            value=Fraction(numerator,denominator)
            counts["scalar_Fraction_constructions_returned"]=counts.get("scalar_Fraction_constructions_returned",0)+1
            counts["direct_RN32_value_intents"]=counts.get("direct_RN32_value_intents",0)+1
            word=quantizer.round_rational_to_f32(value,zero_sign=0)
            counts["direct_RN32_values_returned"]=counts.get("direct_RN32_values_returned",0)+1
            counts["independent_RN32_verifier_intents"]=counts.get("independent_RN32_verifier_intents",0)+1
            need(quantizer.verify_rational_nearest_even(value,word,zero_sign=0) is True,
                 "independent finite-neighbor/even-tie RN32 verification")
            counts["independent_RN32_verifier_returns"]=counts.get("independent_RN32_verifier_returns",0)+1
            need(word&0x7fffffff < 0x40800000,"finite stored coordinate within +/-4")
            words.append(word)
            records.append({"coordinate":coordinate,"normalized_numerator":exact.integer_record(value.numerator),
                            "normalized_denominator":exact.integer_record(value.denominator),
                            "stored_F32_word":"%08x"%word,"independent_nearest_even_verified":True})
    finally:
        sys.setprofile(None)
    need(len(words)==19 and counts["direct_RN32_values_returned"]==19
         and counts["independent_RN32_verifier_returns"]==19,"one nineteen-word conversion and nineteen independent checks")
    lifted=[exact.f32_lift_word(word) for word in words]
    counts["new_F32_to_F64_integer_lifts"]=19
    rounding={"values":records,"stored_words_equal_D":words==saved["incoming_words"],
              "direct_rational_not_via_F64":True,"exact_zero_sign":"+0",
              "nonzero_underflow_sign_preserved":True,
              "actual_gcd_calls_observed":counts.get("scalar_Fraction_actual_gcd_calls",0),
              "all_scalar_Fraction_constructor_calls_observed":counts.get("scalar_Fraction_total_constructor_calls",0),
              "independent_nearest_even_checks":counts["independent_RN32_verifier_returns"],
              "actual_divmod_calls_observed":counts.get("scalar_RN32_actual_divmod_calls",0)}
    e.json("UNIQUE_DIRECT_RN32.json",rounding)
    if words==saved["incoming_words"]:
        summary["status"]="STORAGE_COLLAPSED_TO_D"
        return summary
    models={arm:binding.model_from_bytes(np,author,raw[arm+"_npz"],raw[arm+"_parameters"],counts,arm)
            for arm in ("A","D")}
    candidate,expected_flat=binding.patch_model(np,author,models["D"],lifted,counts)
    path=e.path("E_CANDIDATE.npz")
    need(not path.exists(),"one create-only E")
    candidate.save(path);counts["candidate_serializations"]=1
    candidate_raw=e.adopt("E_CANDIDATE.npz")
    models["E"]=binding.model_from_bytes(np,author,candidate_raw,expected_flat,counts,"E")
    counts["candidate_whole_readbacks"]=1
    e.put("E_PARAMETERS.f64le",binding.model_words(models["E"]))
    support=binding.full_support_gate(models["A"],models["D"],models["E"],expected_flat,lifted)
    e.json("COMPLETE_PARAMETER_GATE.json",support)
    summary.update(candidate_created=True,candidate_npz=pin(candidate_raw),candidate_parameters=pin(expected_flat),
                   stored_words=["%08x"%w for w in words],parameter_gate=support)
    e.event("E_CANDIDATE_FROZEN",candidate=pin(candidate_raw))
    if not support["passed"]:
        summary["status"]="E_REJECTED_BY_COMPLETE_PARAMETER_GATE"
        return summary
    X=np.frombuffer(raw["train_X"],dtype="<f8").reshape(32,10)
    y=np.frombuffer(raw["train_y"],dtype="<i8")
    need(np.isfinite(X).all() and np.isin(y,[0,1]).all(),"finite fixed training data")
    counts["train_X_F64_values_decoded"],counts["train_labels_decoded"]=320,32
    train={}
    for arm in ("A","D","E"):
        train[arm]=fixed_forward(np,author,models[arm],X,arm,"TRAIN",e,counts,budget,observe,arm=="A")
    a,d,new=[train[arm][1] for arm in ("A","D","E")]
    protected=saved["protected_original_train_indices"]
    need(type(protected) is list and len(protected)==30 and len(set(protected))==30
         and all(type(i) is int and 0<=i<32 for i in protected),"original30 protected indices")
    gate={"target":21,"target_correct_D":bool(d[21]==y[21]),"target_correct_E":bool(new[21]==y[21]),
          "D_original_protected_regressions":[i for i in protected if d[i]!=y[i]],
          "E_original_protected_regressions":[i for i in protected if new[i]!=y[i]],
          "D_current_A_correct_regressions":[i for i in range(32) if a[i]==y[i] and d[i]!=y[i]],
          "E_current_A_correct_regressions":[i for i in range(32) if a[i]==y[i] and new[i]!=y[i]],
          "E_vs_D_changed_prediction_indices":[i for i in range(32) if new[i]!=d[i]],
          "metrics":{arm:metrics(y,train[arm][1]) for arm in ("A","D","E")},
          "predictions":{arm:train[arm][1].tolist() for arm in ("A","D","E")}}
    gate["passed"]=gate["target_correct_D"] and gate["target_correct_E"] and not any(gate[k] for k in (
        "D_original_protected_regressions","E_original_protected_regressions",
        "D_current_A_correct_regressions","E_current_A_correct_regressions","E_vs_D_changed_prediction_indices"))
    e.json("ACTUAL_STRONG_TRAIN32_GATE.json",gate)
    old_h,new_h=raw["old_H"],train["A"][2]
    e.json("SAVED_VS_CURRENT_H1_BYTES.json",{"saved":pin(old_h),"current":pin(new_h),
        "all_bytes_equal":old_h==new_h,"different_word_indices":[i for i in range(576) if old_h[8*i:8*i+8]!=new_h[8*i:8*i+8]],
        "projection_matrix_remained_saved_H":True,"reprojection_performed":False})
    summary.update(train_gate=gate,train_gate_passed=gate["passed"])
    e.event("STRONG_TRAIN_GATE_RETURN",passed=gate["passed"])
    if not gate["passed"]:
        summary["status"]="E_REJECTED_BY_STRONG_TRAIN32_GATE"
        return summary
    return test_fixed_five(np,author,binding,protocol,raw,e,counts,budget,observe,models,saved,summary)

def test_fixed_five(np,author,binding,protocol,raw,e,counts,budget,observe,models,saved,summary):
    # Entered only after all parameters are frozen and the strong all32 gate.
    need(summary["candidate_created"] and summary["train_gate_passed"],"test follows fixed E and accepted train gate")
    for arm in ("B","C"):
        models[arm]=binding.model_from_bytes(np,author,raw[arm+"_npz"],raw[arm+"_parameters"],counts,arm)
    Xt=np.frombuffer(raw["test_X"],dtype="<f8").reshape(2172,10)
    yt=np.frombuffer(raw["test_y"],dtype="<i8")
    need(np.isfinite(Xt).all() and np.isin(yt,[0,1]).all(),"one complete fixed test split")
    counts["test_X_F64_values_decoded"],counts["test_labels_decoded"]=21720,2172
    values,report={},{}
    for arm in ("A","B","C","D","E"):
        expected=raw[arm+"_parameters"] if arm!="E" else e.path("E_PARAMETERS.f64le").read_bytes()
        need(binding.model_words(models[arm])==expected,"unchanged fixed endpoint immediately before test")
        counts["pre_test_model_parameter_word_checks"]=counts.get("pre_test_model_parameter_word_checks",0)+368
        values[arm]=fixed_forward(np,author,models[arm],Xt,arm,"TEST",e,counts,budget,observe)
        report[arm]=metrics(yt,values[arm][1])
    paired,relations=[],{}
    for left,right in (("A","B"),("A","C"),("A","D"),("A","E"),("D","E")):
        lp,rp=values[left][1],values[right][1]
        relations[left+"_to_"+right]={
            "gain_indices":[i for i in range(2172) if lp[i]!=yt[i] and rp[i]==yt[i]],
            "regression_indices":[i for i in range(2172) if lp[i]==yt[i] and rp[i]!=yt[i]],
            "prediction_change_indices":[i for i in range(2172) if lp[i]!=rp[i]]}
        counts["test_pair_relation_rows"]=counts.get("test_pair_relation_rows",0)+2172
    for i in range(2172):
        paired.append({"test_index":i,"original_row_id":saved["row_ids"]["test_row_ids"][i],
                       "label":int(yt[i]),"predictions":{arm:int(values[arm][1][i]) for arm in ("A","B","C","D","E")}})
    counts["full_five_arm_test_rows_saved"]=2172
    e.put("ALL_FIVE_TEST_ROWS.jsonl",b"".join((json.dumps(row,sort_keys=True,separators=(',',':'))+'\n').encode()
                                           for row in paired))
    e.json("FIVE_ARM_TEST_METRICS.json",{"arms":report,"relations":relations,"test_used_for_selection":False,
           "no_training_or_regeneration_of_B_C":True,"development_not_fresh_holdout":True,
           "original_three_arm_qualification":"FAILED_EXIT2_UNCHANGED"})
    historical={}
    for arm in ("A","D"):
        old=raw["old_"+arm+"_test_logits"]
        current=values[arm][0].astype("<f8",copy=False).tobytes()
        historical[arm]={"old":pin(old),"current":pin(current),"all_bytes_equal":old==current,
                         "different_word_indices":[i for i in range(4344) if old[8*i:8*i+8]!=current[8*i:8*i+8]]}
        counts["historical_test_logit_word_comparisons"]=counts.get("historical_test_logit_word_comparisons",0)+4344
    e.json("HISTORICAL_VS_CURRENT_TEST_BYTES.json",historical)
    for arm in ("A","B","C","D","E"):
        expected=raw[arm+"_parameters"] if arm!="E" else e.path("E_PARAMETERS.f64le").read_bytes()
        need(binding.model_words(models[arm])==expected,"all fixed model words unchanged after complete tests")
        counts["post_test_model_parameter_word_checks"]=counts.get("post_test_model_parameter_word_checks",0)+368
    need(counts["forward_intents"]==counts["forward_returns"]==8 and counts["logical_forward_rows"]==10956,
         "exact complete upper branch forward count")
    summary.update(status="ONE_ROWSPACE_CANDIDATE_STRONG_TRAIN_PASSED_FIVE_TESTS_REPORTED",
                   test_performed=True,test_metrics=report,test_relations=relations,
                   historical_bytes=historical,quality_is_observed_not_assumed=True)
    return summary
