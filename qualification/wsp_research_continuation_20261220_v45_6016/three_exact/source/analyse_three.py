"""Saved three-state exact readout/Gram/PAIR projection. Never runs on import."""
import json,struct,sys,time,traceback
from pathlib import Path
from fractions import Fraction as F
from value_io import Inputs,Evidence,need,sha
from exact_three import Arithmetic,solve_small_gram,small_matvec,weighted_sum3,exact_json

KEY="wsp601614-three-state-exact-readout-20261220-v1"
CAPTURE_KEY="wsp601614-fixed177-three-state-h-20261220-v1"
ROWS=(("old33_08_train_07",23),("old33_10_train_09",4),("exposed128_iid_46",62))
SIGNS=(1,-1,-1)
ARMS=("reference_r3","native_final")
DOT_COUNTS={"readout":6,"gram":6,"reference_feasibility":3,"selected_primal":3,"selected_norm":1}

def bind_upstream(inp):
    raw=inp.raw("CAPTURE_RESULT.json");cap=json.loads(raw)
    process=inp.obj("CAPTURE_PROCESS_RECEIPT.json")
    cp=inp.obj("CAPTURE_PROTOCOL_FROZEN.json")
    mapping=inp.obj("THREE_STATE_SOURCE_MAPPING.private.json")
    need(cap["scientific_key"]==cp["scientific_key"]==process["scientific_key"]==CAPTURE_KEY,
         "same completed upstream capture")
    need(cap["status"]=="BRIDGE_WORDS_MATCHED" and cap["scientific_completed"]
         and cap["bridge_admitted"] and not cap["errors"] and not cap["mismatches"]
         and not cap["denied_events"],"completed upstream all-word bridge")
    need(cap["cost"]["output_F64_word_comparisons"]==300
         and cap["cost"]["R3_predict_completed"]==3
         and cap["cost"]["native_head_only_completed"]==3
         and cap["cost"]["complete_model_nonQ_bindings"]==1,"original full finite capture counts")
    need(process["success"] and process["scientific_completed"] and process["collection_complete"]
         and process["child_exit_code"]==0 and not process["errors"],"actual independent parent terminal")
    need(process["scientific_result"]["bytes"]==len(raw)
         and process["scientific_result"]["sha256"]==sha(raw),"parent bound exact RESULT")
    need([(x["row"]["case_id"],x["row"]["state_index"]) for x in cap["rows"]]==list(ROWS),
         "three actual capture identities and fixed order")
    need([(x["case_id"],x["state_index"]) for x in mapping["rows"]]==list(ROWS),
         "frozen prior source mapping")
    need([(x["old_action"],x["new_action"]) for x in mapping["rows"]]==[(1,2),(2,1),(2,1)],
         "original WAIT/READ pair directions")
    original_input={p["name"]:p for p in cp["inputs"]["inventory"]}
    for arm in ARMS:
        name="models/"+arm+".json.gz";b=inp.raw(name);pin=original_input[name]
        need(len(b)==pin["bytes"] and sha(b)==pin["sha256"],"same whole model as actual capture")
    for i,row in enumerate(cap["rows"]):
        expected=(("H49_"+str(i)+".f64le","H49.f64le"),
                  ("R3_SAVED50_"+str(i)+".f64le","R3_ORIGINAL50.f64le"),
                  ("NATIVE_SAVED50_"+str(i)+".f64le","NATIVE_ORIGINAL50.f64le"))
        for name,role in expected:
            b=inp.raw("data/"+name);p=row["pins"][role]
            need(len(b)==p["bytes"] and sha(b)==p["sha256"],"complete actual capture output role "+role)
    return cap

def decode(inp,a):
    phi=[];saved={arm:[] for arm in ARMS};saved_words={arm:[] for arm in ARMS}
    for i in range(3):
        b=inp.raw("data/H49_"+str(i)+".f64le");need(len(b)==392,"one complete H49")
        h=[a.f64_word(b[j*8:(j+1)*8],"H "+str(i)+":"+str(j)) for j in range(49)]
        need(all(a.cmp(v,F(-1),"ge") and a.cmp(v,F(1),"le") for v in h[:48])
             and a.cmp(h[48],F(1),"eq"),"finite captured H range and exact bias1")
        phi.append(h)
        for arm,stem in (("reference_r3","R3"),("native_final","NATIVE")):
            raw=inp.raw("data/"+stem+"_SAVED50_"+str(i)+".f64le")
            need(len(raw)==400,"original complete saved50 row")
            two=[raw[8:16],raw[16:24]]
            q=[a.f64_word(w,arm+" saved q"+str(j+1)+" state"+str(i)) for j,w in enumerate(two)]
            saved[arm].append(a.sub(q[0],q[1],"exact difference of saved F64 words"))
            saved_words[arm].append([w.hex() for w in two])
    params={};parameter_words={};differences={}
    for arm in ARMS:
        model=inp.obj("models/"+arm+".json.gz")
        need(model["schema"]=="joint-policy-v1" and model["family"]=="renewal"
             and model["head_dimensions"]==[85,48,4] and model["public_dimensions"]==43,
             "original complete model family")
        n=model["network"];need(len(n["w2"])==4 and all(len(row)==48 for row in n["w2"])
                              and len(n["b2"])==4,"original four output rows")
        params[arm]=[];parameter_words[arm]=[]
        for output_index in (0,1):
            values=list(n["w2"][output_index])+[n["b2"][output_index]]
            words=[a.json_word(v,arm+" row"+str(output_index)+" coord"+str(j)) for j,v in enumerate(values)]
            params[arm].append([v for v,word in words])
            parameter_words[arm].append([word for v,word in words])
        differences[arm]=[a.sub(params[arm][0][j],params[arm][1][j],arm+" WAIT minus READ parameter")
                          for j in range(49)]
    need(a.counts["decoded_f64_words"]==355 and a.counts["model_json_f64_words"]==196,
         "147 H + 12 saved score + 196 model PAIR words")
    return phi,saved,saved_words,differences,parameter_words

def exact_analysis(phi,saved,d,a,save,event):
    scores={arm:[a.dot49(h,d[arm],"readout") for h in phi] for arm in ARMS}
    errors={arm:[a.sub(saved[arm][i],scores[arm][i],"observed readout error")
                 for i in range(3)] for arm in ARMS}
    C=[[v if SIGNS[i]==1 else a.neg(v,"signed constraint coefficient")
        for v in phi[i]] for i in range(3)]
    b=[a.sub(scores["reference_r3"][i],scores["native_final"][i],"reference margin increment")
       for i in range(3)]
    b=[v if SIGNS[i]==1 else a.neg(v,"signed reference margin increment") for i,v in enumerate(b)]
    zref=[a.sub(d["reference_r3"][j],d["native_final"][j],"known feasible reference direction")
          for j in range(49)]
    reference_dots=[a.dot49(C[i],zref,"reference_feasibility") for i in range(3)]
    need(all(a.cmp(v,b[i],"eq") for i,v in enumerate(reference_dots)),
         "R3 difference is an exact equality-feasible reference; failure is binding/implementation")
    G=[[F(0) for j in range(3)] for i in range(3)]
    for i in range(3):
        for j in range(i,3):
            v=a.dot49(phi[i],phi[j],"gram");G[i][j]=v;G[j][i]=v
    K=[[G[i][j] if SIGNS[i]==SIGNS[j] else a.neg(G[i][j],"signed Gram")
        for j in range(3)] for i in range(3)]
    D01=a.sub(a.add(G[0][0],G[1][1],"two diagonal Gram terms"),
              a.mul(F(2),G[0][1],"twice cross Gram"),"H0-H1 norm squared")
    need(a.cmp(D01,F(0),"ge"),"exact squared representation distance nonnegative")
    states=[{"case_id":case,"state_index":state,"sign":SIGNS[i],
             "R3_exact_WAIT_minus_READ":scores["reference_r3"][i],
             "native_exact_WAIT_minus_READ":scores["native_final"][i],
             "R3_saved_WORD_difference":saved["reference_r3"][i],
             "native_saved_WORD_difference":saved["native_final"][i],
             "R3_observed_pair_readout_error":errors["reference_r3"][i],
             "native_observed_pair_readout_error":errors["native_final"][i],
             "constraint_rhs":b[i],
             "original_exact_PAIR_margin_strict":a.cmp(
                 scores["reference_r3"][i] if SIGNS[i]==1 else a.neg(scores["reference_r3"][i]),
                 F(0),"gt")}
            for i,(case,state) in enumerate(ROWS)]
    save("EXACT_READOUT_AND_GEOMETRY.json",{"states":states,"phi_Gram":G,"signed_Gram":K,
         "H0_minus_H1_norm_squared":D01,"known_reference_direction":zref,
         "known_reference_direct_constraint_values":reference_dots,
         "known_reference_feasible":True,"floating_point_global_bound_claimed":False})
    records=[];valid=[]
    for mask in range(8):
        event("SUBSET_INTENT",mask=mask)
        subset=[i for i in range(3) if mask&(1<<i)]
        entry={"mask":mask,"subset":subset,"qualified":False}
        lambdas=[F(0),F(0),F(0)]
        if subset:
            small=[[K[i][j] for j in subset] for i in subset]
            elimination=solve_small_gram(small,[b[i] for i in subset],a,"mask"+str(mask))
            entry["elimination"]=elimination
            need(not elimination["augmented_inconsistent"],
                 "known reference forbids inconsistent active equality equations")
            if elimination["solution"] is None:
                entry.update(status="SINGULAR_SUBSET_NOT_INVERTED",global_infeasibility_claimed=False)
                records.append(entry);save("subsets/"+str(mask)+".json",entry)
                event("SUBSET_RETURNED",mask=mask,status=entry["status"]);continue
            for i,v in zip(subset,elimination["solution"]):lambdas[i]=v
        else:
            entry["elimination"]={"dimension":0,"rank":0,"solution":[]}
        values=small_matvec(K,lambdas,a,"mask"+str(mask)+" Gram product")
        slacks=[a.sub(values[i],b[i],"mask"+str(mask)+" slack") for i in range(3)]
        complement=[a.mul(lambdas[i],slacks[i],"mask"+str(mask)+" complement") for i in range(3)]
        lambda_ok=all(a.cmp(v,F(0),"ge") for v in lambdas)
        primal_ok=all(a.cmp(v,F(0),"ge") for v in slacks)
        comp_ok=all(a.cmp(v,F(0),"eq") for v in complement)
        lb=weighted_sum3(lambdas,b,a,"mask"+str(mask)+" lambda_rhs")
        objective=a.div(lb,F(2),"mask"+str(mask)+" objective from active equalities")
        qualified=lambda_ok and primal_ok and comp_ok
        entry.update(status="EXACT_KKT_SUBSET" if qualified else "SUBSET_REJECTED",
                     lambdas=lambdas,constraint_values_via_Gram=values,slacks=slacks,
                     nonnegative_multipliers=lambda_ok,all_three_primal_rows=primal_ok,
                     complementarity_zero=comp_ok,objective=objective,qualified=qualified)
        records.append(entry)
        if qualified:valid.append(entry)
        save("subsets/"+str(mask)+".json",entry)
        event("SUBSET_RETURNED",mask=mask,status=entry["status"])
    need(len(records)==8 and [v["mask"] for v in records]==list(range(8)),
         "all eight predeclared subsets retained")
    need(valid,"known feasible exact problem must have a qualified independent KKT support")
    chosen=valid[0];lam=chosen["lambdas"]
    uniqueness=[]
    for entry in valid[1:]:
        delta=[a.sub(entry["lambdas"][i],lam[i],"valid-support lambda difference") for i in range(3)]
        image=small_matvec(K,delta,a,"valid-support Gram difference")
        distance=weighted_sum3(delta,image,a,"valid-support parameter distance")
        need(a.cmp(distance,F(0),"eq") and a.cmp(entry["objective"],chosen["objective"],"eq"),
             "all exact KKT supports determine the same unique minimum")
        uniqueness.append({"other_mask":entry["mask"],"parameter_difference_norm_squared":distance,
                           "same_objective":True})
    z=[]
    for j in range(49):
        v=F(0)
        for i in range(3):v=a.add(v,a.mul(C[i][j],lam[i],"selected stationarity term"),
                                 "selected stationarity sum")
        z.append(v)
    direct=[a.dot49(C[i],z,"selected_primal") for i in range(3)]
    slacks=[a.sub(direct[i],b[i],"direct full49 posterior slack") for i in range(3)]
    need(all(a.cmp(v,F(0),"ge") for v in lam) and all(a.cmp(v,F(0),"ge") for v in slacks),
         "selected exact multiplier/primal posterior")
    complement=[a.mul(lam[i],slacks[i],"direct posterior complement") for i in range(3)]
    need(all(a.cmp(v,F(0),"eq") for v in complement),"direct posterior complementarity")
    need(all(a.cmp(direct[i],chosen["constraint_values_via_Gram"][i],"eq") for i in range(3)),
         "direct49 posterior agrees with compiled Gram constraints")
    norm2=a.dot49(z,z,"selected_norm")
    lb=weighted_sum3(lam,b,a,"selected exact lambda_rhs")
    need(a.cmp(norm2,lb,"eq"),"direct norm equals lambda_rhs")
    primal=a.div(norm2,F(2),"direct objective")
    dual=a.sub(lb,a.div(norm2,F(2),"stationarity dual norm"),"exact dual objective")
    need(a.cmp(primal,dual,"eq") and a.cmp(primal,chosen["objective"],"eq"),
         "exact KKT primal-dual zero gap")
    lower_rhs=a.add(b[0],b[1],"two-row bias-eliminated bound")
    if a.cmp(lower_rhs,F(0),"gt"):
        need(a.cmp(D01,F(0),"gt"),"positive opposing target cannot share identical H under known reference")
        lower=a.div(a.mul(lower_rhs,lower_rhs,"two-row bound numerator"),
                    a.mul(F(2),D01,"two-row bound denominator"),"two-row objective lower bound")
    else:lower=F(0)
    need(a.cmp(primal,lower,"ge"),"exact minimum obeys two-row Cauchy lower bound")
    new_pair=[a.add(scores["native_final"][i],direct[i] if SIGNS[i]==1 else a.neg(direct[i]),
                    "new ideal pair score") for i in range(3)]
    margin_restored=[]
    for i in range(3):
        v=a.sub(new_pair[i],scores["reference_r3"][i],"ideal PAIR margin change")
        if SIGNS[i]==-1:v=a.neg(v,"signed ideal PAIR margin change")
        margin_restored.append(a.cmp(v,F(0),"ge"))
    need(all(margin_restored),"only original exact PAIR margin restored")
    delta_wait=[a.div(v,F(2),"symmetric WAIT delta") for v in z]
    delta_read=[a.neg(v,"symmetric READ delta") for v in delta_wait]
    need(a.dots==DOT_COUNTS and a.counts["gauss_calls"]==7,"finite19 dots and7 small elimination calls")
    gram_rank=records[7]["elimination"]["rank"]
    solution={"chosen_mask":chosen["mask"],"valid_masks":[x["mask"] for x in valid],
              "lambdas":lam,"z_difference_increment":z,"delta_WAIT":delta_wait,"delta_READ":delta_read,
              "direct_constraint_values":direct,"direct_slacks":slacks,"direct_complementarity":complement,
              "squared_difference_direction_norm":norm2,"total_98_parameter_movement_squared":primal,
              "primal_objective":primal,"dual_objective":dual,"exact_gap":a.sub(primal,dual),
              "two_row_lower_rhs":lower_rhs,"H0_minus_H1_norm_squared":D01,
              "two_row_objective_lower_bound":lower,"support_uniqueness":uniqueness,
              "ideal_new_PAIR_scores":new_pair,"all_three_exact_PAIR_margins_restored":True,
              "stationarity_exact_by_full49_construction":True,
              "checkpoint_written":False,"F32_rounding_performed":False,
              "actual_FP_argmax_or_global_value_qualified":False}
    save("EXACT_MINIMUM_DIRECTION.private.json",solution)
    save("ALL_EIGHT_SUBSETS.json",records)
    return {"states":states,"Gram_rank":gram_rank,"phi_Gram":G,"H0_minus_H1_norm_squared":D01,
            "feasible_reference_verified":True,"all_eight_subsets_completed":True,
            "valid_supports":[x["mask"] for x in valid],"chosen_support":chosen["mask"],
            "exact_three_PAIR_minimum_verified":True,"minimum_98_parameter_movement_squared":primal,
            "two_row_lower_bound":lower,"exact_primal_dual_gap":F(0),
            "unique_mathematical_direction_count":1,"candidate_checkpoint_count":0,
            "all_original_exact_PAIR_margins_restored":True,
            "arbitrary_three_target_linear_realizability":gram_rank==3,
            "whole177_or_state447_or_six_action_gate":False,"original_R4_and_box_checked":False}

def run(protocol):
    wall0=time.monotonic();cpu0=time.process_time();stage="INPUT_BINDING"
    need(protocol["scientific_key"]==KEY and protocol["signs"]==list(SIGNS)
         and protocol["rows"]==[{"case_id":c,"state_index":i} for c,i in ROWS],
         "fixed exact readout protocol")
    evidence=Evidence(protocol["scientific_output_root"],8388608,4194304)
    a=Arithmetic(protocol["limits"]["absolute_process_cpu_stop_seconds"],
                 protocol["limits"]["worker_wall_stop_seconds"],16384,100000)
    inp=None;denied=[];completed=False
    result={"schema":"wsp.three-state-exact-readout.result.v1","scientific_key":KEY,
            "status":"STARTED","scientific_completed":False,"errors":[],
            "Actor_calls":0,"DP_calls":0,"argmax_calls":0,"new_H_calls":0,
            "F32_roundings":0,"training_steps":0,"external_solver_calls":0,
            "candidate_checkpoints":0,"old177_or46686_results_changed":False,
            "Fresh6_read":False,"actual_FP_or_NDU_qualified":False}
    def save(name,value):return evidence.json(name,exact_json(value))
    def event(kind,**extra):evidence.event({"kind":kind,"stage":stage,"cost":a.summary(),**extra})
    try:
        event("INTENT",exact_enumeration_not_yet_called=True)
        from exact_guard import limits,install
        result["process_limits"]=limits()
        guard,denied=install();save("GUARD.json",guard)
        need(not any(n in sys.modules for n in ("numpy","scipy","torch")),"no numerical/model library")
        need(sys.implementation.name=="cpython" and sys.byteorder=="little"
             and struct.calcsize("d")==8 and sys.float_info.radix==2
             and sys.float_info.mant_dig==53,"declared original F64 JSON conversion ABI")
        inp=Inputs(protocol["inputs"]);bind_upstream(inp)
        result["all_input_identities_bound"]=True
        stage="EXACT_DECODE"
        phi,saved,saved_words,d,parameter_words=decode(inp,a)
        save("DECODED_PAIR_WORDS.private.json",{"original_model_F64_words":parameter_words,
                                              "original_saved_q1_q2_words":saved_words,
                                              "selected_F64_word_decodes":355})
        stage="EXACT_READOUT_GEOMETRY_AND_SUBSETS"
        mathematical=exact_analysis(phi,saved,d,a,save,event)
        result.update(mathematical);result["status"]="EXACT_THREE_PAIR_MINIMUM_VERIFIED"
        result["scientific_completed"]=True;completed=True
        need(not denied,"no process/network/SDK/numerical library denied attempt")
    except BaseException as error:
        result["status"]="FAILED_"+stage;result["scientific_completed"]=False
        result["failure_is_global_or_representation_infeasibility"]=False
        result["errors"].append({"stage":stage,"type":type(error).__name__,
                                 "message":str(error),"traceback":traceback.format_exc()})
    finally:
        if inp is not None:
            try:inp.close()
            except BaseException as error:result["errors"].append({"stage":"input_close","message":str(error)})
        result["arithmetic_cost"]=a.summary();result["denied_events"]=list(denied)
        result["cost"]={"worker_process_cpu_total_seconds":time.process_time(),
                        "worker_cpu_increment_seconds":time.process_time()-cpu0,
                        "worker_wall_seconds":time.monotonic()-wall0,
                        "parent_wait4_needed_for_whole_child":True}
        result["subset_or_direction_endpoints_are_not_new_FP_checkpoints"]=True
        terminal_complete=False
        try:
            event("TERMINAL",status=result["status"],provisional_scientific_completed=result["scientific_completed"],
                  final_result_not_yet_confirmed=True)
            if "EVENTS.jsonl" in evidence.streams:evidence.finish("EVENTS.jsonl")
            terminal_complete=True
        except BaseException as error:result["errors"].append({"stage":"terminal_event","message":str(error)})
        result["partial_streams"]=evidence.close_open()
        result["finalization_complete"]=bool(terminal_complete and not result["partial_streams"]
                                               and not result["errors"] and not denied)
        result["scientific_completed"]=bool(result["scientific_completed"] and result["finalization_complete"])
        if not result["scientific_completed"] and completed:result["status"]="FAILED_FINALIZATION"
        result["outputs_before_result"]=list(evidence.records.values())
        result["provider_attestation"]=False;result["ENTRY_RESULT_is_independent_watchdog"]=False
        save("RESULT.json",result)
    return result

