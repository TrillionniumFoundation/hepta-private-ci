"""Fixed 2-row and 4-row heads; exact witnesses/separators, no decoder execution."""
from fractions import Fraction as Q
from exact_arithmetic import Interval,Engine
from geometry_kernel import geometry,solve,interval_target,gauge_necessary,check_witness
from geometry_inputs import load_inputs

EPS=Q(1,256)
MARGIN=Q(8)
BOX=(Q(1),)*8+(Q(2),)
GAUGES=(("midrange",Q(-4)),("ten_token_mean",Q(-4,5)))


def target_column(g,target,work,store,name,interval=False):
    work.tick("target_columns")
    store.save(name+"_INPUT.json",{"target":target,"interval":interval})
    result=interval_target(g,target,work) if interval else solve(g,target,work)
    store.save(name+"_RETURN.json",result)
    return result


def features_summary(g,work):
    a=g["a"]
    l1=tuple(work.total(abs(x) for x in row[:8]) for row in a)
    distances=tuple({"i":i,"j":j,"feature_l1":work.total(abs(work.sub(x,y))
                     for x,y in zip(a[i][:8],a[j][:8]))}
                    for i in range(len(a)) for j in range(i+1,len(a)))
    return {"row_rank":g["rank"],"rows":len(a),"columns":9,"feature_l1":l1,
            "pairwise":distances,"gram_rank_equals_row_rank":True,
            "nine_by_nine_gram_singular_does_not_imply_output_unreachable":True}


def assembled_head(g,token_rows,image_rows,store,name,work):
    if (any(row["status"]!="exact_real_witness" for row in token_rows)
            or any(row["status"]!="midpoint_witness" for row in image_rows)):
        return {"status":"no_complete_head_witness_for_this_fixed_gauge",
                "this_is_not_global_infeasibility":True}
    columns=[row["theta"] for row in token_rows]+[row["result"]["theta"] for row in image_rows]
    theta=tuple(tuple(columns[j][i] for j in range(42)) for i in range(9))
    words=tuple(tuple(float(x).hex() for x in row) for row in theta)
    rounded=tuple(tuple(Q.from_float(float.fromhex(x)) for x in row) for row in words)
    if any(abs(x)>BOX[i] for i,row in enumerate(rounded) for x in row):
        raise ArithmeticError("Correctly rounded bounded words left an exactly representable box")
    raw_errors=[]
    for j in range(42):
        exact=tuple(work.dot(row,columns[j]) for row in g["a"])
        real_rounded=tuple(work.dot(row,tuple(rounded[i][j] for i in range(9))) for row in g["a"])
        raw_errors.append(tuple(work.sub(v,u) for u,v in zip(exact,real_rounded)))
    answer={"status":"complete_exact_real_head_witness","theta_9_by_42":theta,
        "rounded_f64_words_9_by_42":words,"exact_real_affine_rounding_errors":tuple(raw_errors),
        "rounded_head_not_forward_evaluated":True,"target_scoring_not_evaluated":True,
        "retained_binary64_features_treated_as_exact_reals":True,
        "no_claim_about_numpy_dot_rounding":True}
    store.save(name+"_COMPLETE_HEAD.json",answer)
    return answer


def diagnose(assembly_root,oracle_path,source_root,work,store):
    data=load_inputs(assembly_root,oracle_path,source_root,work,store)
    engine=Engine(work);answers={}
    for mode in ("static","query"):
        req=data["requests"][mode];g=geometry(req["x"],BOX,work)
        history=[]
        for event,context in req["row_map"]:
            name=mode+"_context"+str(context)+"_event"+str(event)
            history.append(data["histories"][name])
        store.save(mode+"_GEOMETRY.json",g)
        inverses=[];center_records=[]
        for row,hist in enumerate(history):
            center=hist["chosen"]["center"]
            clipped=tuple(min(Q(1)-EPS,max(EPS,x)) for x in center)
            raw=[]
            for coordinate,z in enumerate(clipped):
                a=engine.log(Interval(z,z))
                one_minus=work.sub(Q(1),z)
                b=engine.log(Interval(one_minus,one_minus))
                enclosure=Interval(work.sub(a.lower,b.upper),work.sub(a.upper,b.lower))
                store.save(mode+"_inverse_"+str(row)+"_"+str(coordinate)+".json",
                    {"saved_center":center[coordinate],"clipped":z,"epsilon":EPS,
                     "log_z":a,"log_one_minus_z":b,"logit":enclosure})
                raw.append(enclosure)
            inverses.append(tuple(raw))
            center_records.append({"history":hist,"clipped_center":clipped,"logit_intervals":tuple(raw)})
        image_rows=[]
        for j in range(32):
            image_rows.append(target_column(g,tuple(row[j] for row in inverses),work,store,
                                            mode+"_image_"+str(j),interval=True))
        tokens=tuple(h["chosen"]["token"] for h in history)
        base=tuple(tuple(MARGIN if j==token else Q() for token in tokens) for j in range(10))
        necessary=gauge_necessary(g,base,work)
        store.save(mode+"_TOKEN_GAUGE_NECESSARY.json",necessary)
        gauge_results={}
        for name,c in GAUGES:
            columns=[]
            for j in range(10):
                target=tuple(work.add(x,c) for x in base[j])
                columns.append(target_column(g,target,work,store,mode+"_token_"+name+"_"+str(j)))
            witness=assembled_head(g,columns,image_rows,store,mode+"_"+name,work)
            gauge_results[name]={"offset":c,"columns":columns,"head_witness":witness}
        answers[mode]={"features":features_summary(g,work),"tokens":tokens,"margin":MARGIN,
            "centers":center_records,"image_columns":image_rows,
            "all_gauges_necessary_test":necessary,"fixed_gauges":gauge_results,
            "any_complete_head_witness":any(v["head_witness"]["status"]=="complete_exact_real_head_witness"
                                           for v in gauge_results.values()),
            "strict_image_interval_exclusions":sum(x["status"]=="whole_interval_excluded" for x in image_rows),
            "exact_words_define_real_affine_map_not_whole_machine_graph":True}
        store.save(mode+"_RETURN.json",answers[mode])
    result={"passed":True,"arms":answers,"fixed_baseline":data["baseline"],
        "retained_terminal_results_reused":18,"saved_history_count":6,
        "target_columns":work.counts["target_columns"],"log_requests":work.counts["log_requests"],
        "selected_input_members":data["assembly_members"],
        "new_model_calls":0,"new_oracle_solves":0,"new_parameter_updates":0,
        "new_data":0,"confirmation517_reads":0,
        "historical_old_training_not_replayed":True,"new_CE_or_NDU_values_computed":False,
        "geometry_may_report_witness_separation_or_undetermined":True}
    store.save("DIAGNOSTIC_RETURN_BEFORE_ASSERT.json",result)
    if result["target_columns"]!=104 or result["log_requests"]!=384:
        raise AssertionError("Fixed 64 image and 40 token columns, 384 logarithm calls")
    return result
