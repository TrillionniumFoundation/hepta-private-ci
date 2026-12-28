"""One exact ridge solve versus one Adam200 on the same fixed8 objective.

Classification is reported independently of the soft objective.  All finite,
identity-qualified endpoints are frozen before the exposed development split
is decoded.  No quality-based endpoint selection or second optimization exists.
"""
import hashlib
import json
import struct
import sys
import time


class NonfiniteForward(ArithmeticError):
    pass


def need(ok, why):
    if not ok:
        raise ValueError(why)


def pin(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}


def metrics(y,pred):
    confusion=[[0,0],[0,0]]
    for truth,guess in zip(y,pred):confusion[int(truth)][int(guess)]+=1
    need(all(sum(row)>0 for row in confusion),"both fixed classes present")
    correct=confusion[0][0]+confusion[1][1]
    return {"rows":len(y),"correct":correct,"confusion":confusion,"accuracy":correct/len(y),
            "balanced_accuracy":sum(confusion[k][k]/sum(confusion[k]) for k in (0,1))/2}


def fixed_forward(np,author,model,X,arm,split,e,counts,budget,observe,capture=False):
    budget();observe();n=32 if split=="TRAIN" else 2172
    need(X.shape==(n,10),"one complete fixed split")
    name=arm+"_"+split
    counts[name+"_forward_intents"]=counts.get(name+"_forward_intents",0)+1
    counts["full_forward_intents"]=counts.get("full_forward_intents",0)+1
    need(counts[name+"_forward_intents"]==1 and counts["full_forward_intents"]<=6,"six fixed complete forwards maximum")
    captured=[];code=author.MLP.hidden.__code__
    def observer(frame,event,arg):
        if frame.f_code is code and event=="return":
            need(type(arg) is list and len(arg)==2 and arg[0].shape==(32,18)
                 and arg[1].shape==(32,8),"same-call complete H1/H2 capture")
            captured.append(tuple(x.astype("<f8",copy=False).tobytes() for x in arg))
    e.event(name+"_FORWARD_ENTER",rows=n)
    if capture:
        need(sys.getprofile() is None,"no concurrent profile observer")
        sys.setprofile(observer)
    try:
        with np.errstate(over="ignore",invalid="ignore",divide="ignore",under="ignore"):
            logits=model.forward(X)
    finally:
        if capture:sys.setprofile(None)
    counts[name+"_forward_returns"]=1
    counts["full_forward_returns"]=counts.get("full_forward_returns",0)+1
    counts["full_forward_rows_returned"]=counts.get("full_forward_rows_returned",0)+n
    counts["completed_model_matrix_products"]=counts.get("completed_model_matrix_products",0)+3
    counts["model_reference_dot_products"]=counts.get("model_reference_dot_products",0)+340*n
    need(counts["full_forward_rows_returned"]<=6612,"fixed complete-forward row budget")
    need(logits.shape==(n,2) and logits.dtype.str=="<f8","actual F64 logit shape")
    raw=logits.astype("<f8",copy=False).tobytes()
    e.put(name+"_LOGITS.f64le",raw)
    if capture:
        need(len(captured)==1,"exactly one same-call hidden return")
        e.put(name+"_H1.f64le",captured[0][0]);e.put(name+"_H2.f64le",captured[0][1])
    if not np.isfinite(logits).all():
        e.event(name+"_NONFINITE_RETURN",rows=n)
        raise NonfiniteForward("nonfinite complete logits: "+name)
    pred=logits.argmax(axis=1)
    counts["actual_argmax_rows"]=counts.get("actual_argmax_rows",0)+n
    e.put(name+"_PREDICTIONS.i64le",pred.astype("<i8").tobytes())
    e.event(name+"_FORWARD_RETURN",rows=n)
    budget();observe()
    return {"logits":logits,"raw":raw,"prediction":pred,"hidden":captured[0] if capture else None}


def rebuild_hidden_gate(np,author,model,raw,X,e,counts,budget,observe):
    """Only this declared partial tail precedes the one actual A train forward."""
    saved_h=np.frombuffer(raw["old_H"],dtype="<f8").reshape(32,18)
    counts["saved_H1_values_decoded"]=576
    need(np.isfinite(saved_h).all(),"saved H1 finite")
    budget();observe()
    counts["saved_H1_tail_intents"]=counts.get("saved_H1_tail_intents",0)+1
    need(counts["saved_H1_tail_intents"]==1,"one H1-to-H2-to-logits reconstruction")
    h2=author.ACTS[model.act](saved_h@model.W[1].T+model.b[1])
    counts["partial_H2_matmul_returns"]=1
    hraw=h2.astype("<f8",copy=False).tobytes()
    e.put("RECONSTRUCTED_H2_TRAIN.f64le",hraw)
    need(h2.shape==(32,8) and h2.dtype.str=="<f8" and np.isfinite(h2).all(),"finite fixed reconstructed H2")
    logits=h2@model.W[2].T+model.b[2]
    counts["partial_readout_matmul_returns"]=1
    lraw=logits.astype("<f8",copy=False).tobytes()
    e.put("RECONSTRUCTED_A_TRAIN_LOGITS.f64le",lraw)
    first={"saved_logits":pin(raw["old_A_train_logits"]),"reconstructed_logits":pin(lraw),
           "passed":lraw==raw["old_A_train_logits"],"compared_logit_words":64,
           "different_words":[i for i in range(64) if lraw[8*i:8*i+8]!=raw["old_A_train_logits"][8*i:8*i+8]]}
    e.json("FIRST_SAVED_LOGIT_WORD_GATE.json",first)
    counts["saved_tail_logit_word_checks"]=64
    need(first["passed"],"initial saved H1-to-H2-to-A-logits exact word gate")
    current=fixed_forward(np,author,model,X,"A","TRAIN",e,counts,budget,observe,True)
    gate={"H1_equal":current["hidden"][0]==raw["old_H"],"H2_equal":current["hidden"][1]==hraw,
          "logits_equal":current["raw"]==raw["old_A_train_logits"],
          "H1_words":576,"H2_words":256,"logit_words":64,
          "current_H1":pin(current["hidden"][0]),"current_H2":pin(current["hidden"][1])}
    gate["passed"]=gate["H1_equal"] and gate["H2_equal"] and gate["logits_equal"]
    e.json("COMPLETE_A_TRAIN_WORD_GATE.json",gate)
    counts["complete_A_train_identity_word_checks"]=896
    need(gate["passed"],"full original A train and saved-tail identities, no tolerance")
    return h2,hraw,current


def serialize_endpoint(np,author,binding,base,flat,arm,e,counts):
    model=binding.model_from_flat(np,author,base,flat,counts,arm)
    path=e.path(arm+"_CANDIDATE.npz")
    need(not path.exists(),"one create-only endpoint file")
    model.save(path)
    counts["endpoint_serializations"]=counts.get("endpoint_serializations",0)+1
    candidate_raw=e.adopt(arm+"_CANDIDATE.npz")
    loaded=binding.model_from_bytes(np,author,candidate_raw,flat,counts,arm)
    counts["endpoint_whole_readbacks"]=counts.get("endpoint_whole_readbacks",0)+1
    actual=binding.model_words(loaded)
    e.put(arm+"_PARAMETERS.f64le",actual)
    gate=binding.support_gate(binding.model_words(base),actual,flat,counts,arm)
    e.json(arm+"_COMPLETE_PARAMETER_GATE.json",gate)
    need(gate["passed"],"all368 literal words and unchanged352 support gate")
    e.event(arm+"_ENDPOINT_FROZEN",candidate=pin(candidate_raw),parameters=pin(actual))
    return loaded,{"candidate":pin(candidate_raw),"parameters":pin(actual),"support_gate":gate}


def experiment(np,author,binding,exact,quantizer,storage,adam,evidence_module,
               protocol,raw,e,counts,budget,observe):
    saved=binding.bind_originals(raw,protocol,counts)
    e.json("INPUT_BINDING.json",{"roles":{k:pin(v) for k,v in raw.items()},
        "author_commit":protocol["author_commit"],"same_fixed_real_objective":True,
        "old_three_arm_qualification":"FAILED_EXIT2_UNCHANGED","old_D_negative_LP_reserve_rows":[5],
        "old_QP_CE_draft_executed":False,"test_used_for_selection":False})
    base=binding.model_from_bytes(np,author,raw["A_npz"],raw["A_parameters"],counts,"A")
    X=np.frombuffer(raw["train_X"],dtype="<f8").reshape(32,10)
    y=np.frombuffer(raw["train_y"],dtype="<i8")
    need(np.isfinite(X).all() and np.isin(y,[0,1]).all(),"fixed finite training split")
    counts["train_X_values_decoded"],counts["train_labels_decoded"]=320,32
    h2,hraw,a_train=rebuild_hidden_gate(np,author,base,raw,X,e,counts,budget,observe)
    a_errors=[i for i in range(32) if a_train["prediction"][i]!=y[i]]
    need(a_errors==[21,24],"original A training error identities unchanged")
    phi=np.column_stack((h2[:,:7],np.ones(32,dtype="<f8")))
    q0=np.concatenate((base.W[2][1,:7]-base.W[2][0,:7],
                       np.asarray([base.b[2][1]-base.b[2][0]],dtype="<f8")))
    signed_y=2.0*y.astype("<f8")-1.0
    need(phi.dtype.str==q0.dtype.str==signed_y.dtype.str=="<f8"
         and np.isfinite(phi).all() and np.isfinite(q0).all(),"fixed numerical ridge design")
    phi.setflags(write=False);q0.setflags(write=False);signed_y.setflags(write=False)
    phi_raw,q_raw,sign_raw=(x.tobytes(order="C") for x in (phi,q0,signed_y))
    e.put("FIXED_PHI32x8.f64le",phi_raw);e.put("ORIGINAL_Q0_8.f64le",q_raw)
    e.put("SIGNED_TRAIN_LABELS.f64le",sign_raw)
    counts["numerical_q0_difference_coordinates"]=8
    counts["signed_label_multiplies"]=counts["signed_label_subtracts"]=32
    op=exact.Arithmetic(counts,budget);snapshot_id=0
    def sink(phase,value):
        nonlocal snapshot_id
        need(snapshot_id<48 and phase.replace('_','').isalnum(),"bounded exact/storage snapshots")
        name="EXACT_%02d_%s.json"%(snapshot_id,phase)
        e.json(name,value);snapshot_id+=1;e.event(phase,snapshot=name)
    evaluations={};objective_artifacts={};gap_artifacts={}
    def evaluate(name,point,p):
        result=exact.objective(p,point,op,name)
        file=name+"_EXACT_OBJECTIVE.json"
        e.json(file,result["record"])
        evaluations[name]=result;objective_artifacts[name]={"name":file,**e.files[file]}
        return result
    try:
        e.event("ONE_EXACT_RIDGE_SYSTEM_ENTER")
        p,direct_point=exact.solve_once(hraw,raw["A_parameters"],raw["train_y"],op,sink)
        exact.check_numeric_q0(q_raw,p,op)
        e.event("ONE_EXACT_RIDGE_SYSTEM_RETURN")
        evaluate("A",(tuple(0 for _ in range(8)),1),p)
        evaluate("DIRECT_IDEAL",direct_point,p)
        budget();observe()
        journal=evidence_module.AdamJournal(e)
        adam_raw,adam_report=adam.run_once(np,phi,q0,signed_y,journal,counts,budget)
        e.json("ADAM200_FINAL_STATUS.json",adam_report)
        observe();budget()
        ideal_points={"DIRECT":direct_point}
        if adam_raw is not None:
            e.put("ADAM_ITERATE200_DELTA.f64le",adam_raw)
            ideal_points["ADAM"]=exact.point_from_f64(adam_raw,op,"ADAM_ITERATE200")
            evaluate("ADAM_IDEAL",ideal_points["ADAM"],p)
        models={"A":base};expected={"A":raw["A_parameters"]}
        endpoints={"DIRECT":{"ideal_available":True},
                   "ADAM":{"ideal_available":adam_raw is not None,"optimizer_status":adam_report["status"]}}
        for arm in ("DIRECT","ADAM"):
            if arm not in ideal_points:
                endpoints[arm].update(stored=False,numerically_qualified=False)
                continue
            flat,rounding=storage.freeze_once(exact,quantizer,p,ideal_points[arm],op,arm,sink)
            endpoints[arm]["storage_status"]=rounding["status"]
            if flat is None:
                endpoints[arm].update(stored=False,numerically_qualified=False)
                continue
            need(rounding["common_exactly_preserved"],"stored common9 must satisfy the original exact common constraint")
            model,identity=serialize_endpoint(np,author,binding,base,flat,arm,e,counts)
            models[arm],expected[arm]=model,flat
            endpoints[arm].update(stored=True,numerically_qualified=True,
                                  stored_words_equal_A=rounding["original_and_stored_word_identity"],**identity)
            actual_point=exact.point_from_stored(binding.model_words(model),p,op,arm)
            evaluate(arm+"_STORED",actual_point,p)
        for name in ("A","DIRECT_STORED","ADAM_IDEAL","ADAM_STORED"):
            if name not in evaluations:continue
            report=exact.verify_minimum(p,evaluations["DIRECT_IDEAL"],evaluations[name],op,name)
            filename="GAP_TO_"+name+".json";e.json(filename,report)
            gap_artifacts[name]={"name":filename,**e.files[filename]}
        storage_effect_artifact=None
        if "ADAM_IDEAL" in evaluations and "ADAM_STORED" in evaluations:
            effect=exact.adam_storage_effect(p,evaluations["ADAM_IDEAL"],evaluations["ADAM_STORED"],op)
            e.json("ADAM_SIGNED_STORAGE_EFFECT.json",effect)
            storage_effect_artifact={"name":"ADAM_SIGNED_STORAGE_EFFECT.json",**e.files["ADAM_SIGNED_STORAGE_EFFECT.json"]}
        e.json("FIVE_POINT_OBJECTIVE_ARTIFACTS.json",{"objectives":objective_artifacts,
            "gap_from_unique_real_minimum":gap_artifacts,
            "optimization_residual":"ADAM_IDEAL gap",
            "direct_storage_loss":"DIRECT_STORED gap",
            "Adam_storage_effect":"F(ADAM_STORED)-F(ADAM_IDEAL), signed, not assumed nonnegative",
            "Adam_signed_storage_effect_artifact":storage_effect_artifact,
            "classification_is_separately_observed":True,"F_evaluations":len(evaluations)})
        train={"A":a_train};train_report={"A":{"metrics":metrics(y,a_train["prediction"]),"error_indices":a_errors}}
        for arm in ("DIRECT","ADAM"):
            if arm not in models:continue
            try:
                value=fixed_forward(np,author,models[arm],X,arm,"TRAIN",e,counts,budget,observe,True)
            except NonfiniteForward as error:
                endpoints[arm].update(numerically_qualified=False,train_numeric_error=str(error))
                continue
            body_gate={"H1_equal":value["hidden"][0]==raw["old_H"],"H2_equal":value["hidden"][1]==hraw}
            body_gate["passed"]=body_gate["H1_equal"] and body_gate["H2_equal"]
            e.json(arm+"_UNCHANGED_REPRESENTATION_GATE.json",body_gate)
            counts["endpoint_hidden_identity_word_checks"]=counts.get("endpoint_hidden_identity_word_checks",0)+832
            need(body_gate["passed"],"literal frozen body gives same actual training representation")
            train[arm]=value
            pred=value["prediction"]
            train_report[arm]={"metrics":metrics(y,pred),"all32_correct":bool((pred==y).all()),
                "corrected_original_errors":[i for i in a_errors if pred[i]==y[i]],
                "regressions_from_A":[i for i in range(32) if a_train["prediction"][i]==y[i] and pred[i]!=y[i]],
                "all_error_indices":[i for i in range(32) if pred[i]!=y[i]],
                "prediction_change_indices":[i for i in range(32) if pred[i]!=a_train["prediction"][i]],
                "predictions":pred.tolist(),"quality_does_not_filter_development":True}
        e.json("ACTUAL_TRAIN32_QUALITY.json",train_report)
        need(phi.tobytes(order="C")==phi_raw and q0.tobytes()==q_raw and signed_y.tobytes()==sign_raw,
             "same complete numerical objective inputs after both endpoints")
        counts["frozen_numerical_problem_word_checks"]=296
        eligible=["A"]+[arm for arm in ("DIRECT","ADAM") if endpoints[arm].get("numerically_qualified") is True]
        seal={"endpoints":endpoints,"eligible_development_order":eligible,
              "fixed_original_order":["A","DIRECT","ADAM"],"quality_filter":False,
              "identity_and_finite_numeric_filter_only":True,
              "ideal_objective_artifacts":objective_artifacts,"gap_artifacts":gap_artifacts,
              "all_optimizers_terminated_before_development_decode":True,
              "Direct_Adam_stored_words_equal":expected["DIRECT"]==expected["ADAM"]
                  if "DIRECT" in expected and "ADAM" in expected else None}
        e.json("ALL_ENDPOINTS_FROZEN_BEFORE_DEVELOPMENT.json",seal)
        e.event("ALL_ENDPOINTS_FROZEN",eligible=eligible)
        development=evaluate_development(np,author,binding,models,expected,eligible,raw,saved,e,counts,budget,observe)
        full=len(evaluations)==5 and eligible==["A","DIRECT","ADAM"]
        if full:
            need(counts["exact_objective_returns"]==5 and counts["independent_quadratic_gap_identities"]==4
                 and counts["adam_updates_durably_committed"]==200
                 and counts["full_forward_returns"]==6 and counts["full_forward_rows_returned"]==6612,
                 "complete branch fixed operation counts")
        return {"status":"SAME_OBJECTIVE_RIDGE_ADAM200_COMPARISON_COMPLETE" if full else
                         "SAME_OBJECTIVE_COMPARISON_WITH_NUMERIC_ABSTENTION",
                "same_real_objective":True,"lambda":"1/1024","active_coordinates":[0,1,2,3,4,5,6,8],
                "endpoints":endpoints,"train_quality":train_report,"development":development,
                "exact_objective_artifacts":objective_artifacts,"exact_gap_artifacts":gap_artifacts,
                "training_quality_was_not_an_evaluation_filter":True,
                "original_three_arm_qualification":"FAILED_EXIT2_UNCHANGED","old_D_negative_reserve_rows":[5],
                "new_LP_or_QP":0,"new_body_training":0,"new_analytic_gradient_updates":counts.get("adam_updates_durably_committed",0),
                "development_used_for_selection":False,"production_adoption":False}
    finally:
        op.end()
        if not e.poison and not e.closed:
            e.json("INTEGER_AND_SCALAR_OPERATION_ACCOUNT.json",op.report())


def evaluate_development(np,author,binding,models,expected,eligible,raw,saved,e,counts,budget,observe):
    Xt=np.frombuffer(raw["test_X"],dtype="<f8").reshape(2172,10)
    yt=np.frombuffer(raw["test_y"],dtype="<i8")
    need(np.isfinite(Xt).all() and np.isin(yt,[0,1]).all(),"fixed exposed development split")
    counts["development_X_values_decoded"],counts["development_labels_decoded"]=21720,2172
    values,report,nonfinite={},{},{}
    for arm in eligible:
        need(binding.model_words(models[arm])==expected[arm],"fixed endpoint before development "+arm)
        counts["pre_development_model_word_checks"]=counts.get("pre_development_model_word_checks",0)+368
        try:
            values[arm]=fixed_forward(np,author,models[arm],Xt,arm,"DEV",e,counts,budget,observe)
        except NonfiniteForward as error:
            nonfinite[arm]=str(error)
            continue
        report[arm]=metrics(yt,values[arm]["prediction"])
    relations={}
    for left,right in (("A","DIRECT"),("A","ADAM"),("DIRECT","ADAM")):
        if left not in values or right not in values:continue
        lp,rp=values[left]["prediction"],values[right]["prediction"]
        relations[left+"_to_"+right]={
            "gain_indices":[i for i in range(2172) if lp[i]!=yt[i] and rp[i]==yt[i]],
            "regression_indices":[i for i in range(2172) if lp[i]==yt[i] and rp[i]!=yt[i]],
            "prediction_change_indices":[i for i in range(2172) if lp[i]!=rp[i]]}
        counts["development_pair_relation_rows"]=counts.get("development_pair_relation_rows",0)+2172
    rows=[]
    for i in range(2172):
        rows.append({"index":i,"original_row_id":saved["row_ids"]["test_row_ids"][i],"label":int(yt[i]),
                     "predictions":{arm:int(values[arm]["prediction"][i]) if arm in values else None
                                    for arm in ("A","DIRECT","ADAM")}})
    e.put("ALL2172_DEVELOPMENT_ROWS.jsonl",b"".join((json.dumps(row,sort_keys=True,separators=(',',':'))+'\n').encode()
                                                for row in rows))
    counts["development_rows_preserved"]=2172
    result={"arms":report,"relations":relations,"numeric_failures":nonfinite,
            "eligible_before_development":eligible,"development_not_fresh_holdout":True,
            "test_used_for_parameter_or_endpoint_selection":False,
            "no_parameter_change_after_test":True,"null_is_unavailable_not_a_prediction":True}
    e.json("DEVELOPMENT_METRICS_AND_ALL_REGRESSIONS.json",result)
    for arm in eligible:
        need(binding.model_words(models[arm])==expected[arm],"fixed endpoint unchanged after development "+arm)
        counts["post_development_model_word_checks"]=counts.get("post_development_model_word_checks",0)+368
    return result
