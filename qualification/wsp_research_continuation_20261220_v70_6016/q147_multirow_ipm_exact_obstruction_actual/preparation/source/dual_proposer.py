"""SOURCE_ONLY. One normalized D-layer dual; never a model or parameter proposal."""
import struct
import warnings
import single_lp as retention
import baseline_ds_identity
ROWS=18545
EQ=148
DIM=147
BASE=18251
SIGN=1<<63
ABS=SIGN-1
ONE=0x3ff0000000000000
METHOD="highs-ipm"
OPTIONS={"presolve":True,"time_limit":20.0,"maxiter":1000,
         "primal_feasibility_tolerance":1e-9,"dual_feasibility_tolerance":1e-9,
         "threads":1,"random_seed":0,
         "ipm_optimality_tolerance":1e-8,"run_crossover":"on"}
def need(v,message):
    if not v:raise ValueError(message)
def add(c,k,n=1):c[k]=c.get(k,0)+n

def solve_once(np,linprog,saved,expected_DS,write_bytes,write_json,budget,phase,count):
    """Retain the sole returned object and all lambda words before support selection."""
    need(count.get("dual_solver_calls_started",0)==0,"one newly frozen dual call")
    phase("dual_input_assembly")
    # Stored primal matrix is -a. Its zero equalities are equivalent to a^T lambda=0.
    matrix=np.zeros((EQ,ROWS),dtype="<f8")
    objective=np.empty(ROWS,dtype="<f8")
    equality_rhs=np.zeros(EQ,dtype="<f8");equality_rhs[-1]=1.0
    for i in range(ROWS):
        if i%64==0:budget("dual_original_row_copy",i)
        row=saved.raw_row(i)
        need(row["ordinal"]==i,"original complete row order")
        if i<BASE:
            raw=row["matrix_148_F64_LE"];rhs=row["negative_numeric_RHS_F64_LE"]
            need(row["kind"]=="saved" and len(raw)==1184 and len(rhs)==8,"full original row")
            words=struct.unpack("<148Q",raw)
            need(words[-1]==(ONE if row["original_strict"] else 0),"tau excluded from147 normal")
            matrix[:DIM,i]=np.frombuffer(raw,dtype="<f8",count=DIM)
            objective[i]=np.frombuffer(rhs,dtype="<f8",count=1)[0]
            add(count,"dual_saved_coefficient_words_copied",DIM)
            add(count,"dual_saved_numeric_RHS_words_copied")
            add(count,"dual_tau_roles_checked")
        else:
            j=row["coordinate"];lower=row["lower"]
            need(i==BASE+j+(0 if lower else DIM),"lower147 then upper147")
            matrix[j,i]=-1.0 if lower else 1.0
            word=int.from_bytes(row["bound_F64_LE"],"little")
            # Objective is -c: lower c=lo, upper c=-hi.
            outword=word^SIGN if lower else word
            objective[i]=struct.unpack("<d",struct.pack("<Q",outword))[0]
            add(count,"dual_box_unit_coefficients_assigned")
            add(count,"dual_box_numeric_RHS_sign_word_copies")
    matrix[-1,:]=1.0
    add(count,"dual_normalization_coefficients_assigned",ROWS)
    need(matrix.shape==(148,18545) and matrix.dtype.str=="<f8"
         and objective.shape==(18545,) and equality_rhs.shape==(148,),
         "fixed normalized dual dimensions")
    count["dual_equality_array_words"]=EQ*ROWS
    count["dual_objective_array_words"]=ROWS
    count["dual_equality_rhs_array_words"]=EQ
    count.setdefault("retained_numeric_array_bytes",0)
    pages=[]
    for k in range(EQ):
        budget("retain_exact_dual_problem",k)
        pages.append(retention.record_array(np,"DUAL_EQ_"+str(k).zfill(3),
                       matrix[k],write_bytes,count))
    objective_pin=retention.record_array(np,"DUAL_OBJECTIVE",objective,write_bytes,count)
    rhs_pin=retention.record_array(np,"DUAL_EQ_RHS",equality_rhs,write_bytes,count)
    actual_problem={
      "rows_in_original_problem":ROWS,"nonnegative_dual_variables":ROWS,"equalities":EQ,
      "coefficient_matrix_shape":[EQ,ROWS],
      "original_matrix_sign":"stored -a; zero equalities unchanged",
      "objective":"minimize -c_D dot lambda","bounds":[0,None],
      "normalization":"sum(lambda)=1","D_layer_only_for_numerical_proposal":True,
      "old_original_and_E_RHS_not_float_approximated_for_solver":True,
      "original_tau_excluded":True,"box_rows_retained":294,
      "equality_rows":pages,"objective_array":objective_pin,"rhs_array":rhs_pin,
      "method":METHOD,"options":dict(OPTIONS),"maximum_calls":1,
      "original_unit_infinity_gate_reused_from_completed_exact_opposed":True,
      "numeric_solver_return_is_not_an_exact_proof":True}
    write_json("DUAL_ACTUAL_PROBLEM.json",actual_problem)
    baseline_ds_identity.compare_problem_before_call(actual_problem,expected_DS,write_json,count)
    phase("sole_dual_solver");budget("before_unique_normalized_dual",0)
    count["dual_solver_calls_started"]=1;caught=[]
    try:
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            result=linprog(objective,A_eq=matrix,b_eq=equality_rhs,bounds=(0,None),
                           method=METHOD,options=dict(OPTIONS))
        count["dual_solver_calls_returned"]=1
    except BaseException as exc:
        write_json("DUAL_SOLVER_EXCEPTION.json",{
          "type":type(exc).__name__,"message":str(exc),"calls_started":1,
          "warnings":[{"category":type(w.message).__name__,"message":str(w.message),
                       "filename":w.filename,"lineno":w.lineno} for w in caught],
          "automatic_retry":False})
        raise
    # Before status, finiteness, sign, or support selection.
    phase("sole_return_retention")
    tree=retention.retain_result(np,result,write_bytes,count)
    write_json("DUAL_SOLVER_RETURN_ORIGINAL.json",{
      "fields":tree,"warnings":[{"category":type(w.message).__name__,"message":str(w.message),
                                "filename":w.filename,"lineno":w.lineno} for w in caught],
      "all_returned_fields_retained_before_support_filter":True,
      "status_used_as_exact_proof":False})
    write_json("SOLVER_ITERATION_ACCOUNTING.json",{
      "method":METHOD,"public_nit_field_present":"nit" in tree,
      "public_nit":tree.get("nit"),"public_crossover_field_present":"crossover_nit" in tree,
      "public_crossover_nit":tree.get("crossover_nit"),
      "public_nit_installed_source_rule":"simplex_nit or ipm_nit",
      "separate_internal_simplex_and_ipm_counts_available_in_public_result":False,
      "crossover_documentation_unit":"primal/dual pushes",
      "maxiter_excludes_crossover":True,"uniform_total_iteration_work_claimed":False,
      "time_limit_covers_whole_solver_call_seconds":20.0,
      "all_public_return_fields_retained_before_interpretation":True})
    x=result.get("x")
    complete=(isinstance(x,np.ndarray) and x.shape==(ROWS,) and x.dtype.kind=="f"
              and x.dtype.itemsize==8)
    selected=[];negative=[];nonfinite=[];zeros=0
    if complete:
        raw=np.asarray(x,dtype="<f8").tobytes(order="C")
        need(len(raw)==8*ROWS,"all sole lambda words")
        write_bytes("SOLE_RETURNED_LAMBDA_18545.f64le",raw)
        for i,(w,) in enumerate(struct.iter_unpack("<Q",raw)):
            if i%128==0:budget("classify_saved_sole_return_words",i)
            if ((w>>52)&2047)==2047:nonfinite.append(i)
            elif not(w&ABS):zeros+=1
            elif w&SIGN:negative.append(i)
            else:selected.append(i)
        count["sole_return_words_classified"]=ROWS
        if negative:
            write_bytes("SOLE_NEGATIVE_LAMBDA_INDICES.u32le",
                        struct.pack("<"+"I"*len(negative),*negative))
        if nonfinite:
            write_bytes("SOLE_NONFINITE_LAMBDA_INDICES.u32le",
                        struct.pack("<"+"I"*len(nonfinite),*nonfinite))
    eligible=complete and not nonfinite and 1<=len(selected)<=148
    status={
      "solver_status":int(result.get("status",-1)),
      "solver_success":bool(result.get("success",False)),
      "solver_iterations":int(result.get("nit",0) or 0),
      "complete_F64_vector":complete,"nonfinite_count":len(nonfinite),
      "negative_floating_entries":len(negative),"signed_or_positive_zeros":zeros,
      "strictly_positive_floating_entries":len(selected),
      "selected_original_row_indices":selected,
      "selection":"all strictly positive sole F64 words, in original row order",
      "negative_floats_retained_but_not_in_proposed_support":True,
      "no_clipped_float_vector_claimed_exact":True,
      "eligible_for_one_exact_refinement":eligible,"maximum_support":148,
      "epsilon_topk_second_support_or_retry":False,
      "failure_or_empty_support_proves_feasibility":False}
    write_json("SOLE_DUAL_SUPPORT_SELECTION.json",status)
    budget("after_sole_return_saved",len(selected))
    return (selected if eligible else None),status

