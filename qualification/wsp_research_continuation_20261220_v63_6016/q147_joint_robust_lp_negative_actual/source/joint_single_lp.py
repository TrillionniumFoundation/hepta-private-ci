"""SOURCE_ONLY. One joint old/new LP, sole-return semantics unchanged.
Uses the original frozen single_lp solely for byte retention helpers.
No solver, model or fixture evaluation occurs at import.
"""
from fractions import Fraction as F
import warnings
import single_lp as retention

METHOD="highs-ds"
OPTIONS={"presolve":True,"time_limit":20.0,"maxiter":1000,
         "primal_feasibility_tolerance":1e-9,"dual_feasibility_tolerance":1e-9,
         "threads":1,"random_seed":0}
ROWS=18251
DIM=148
PAGE_ROWS=256

def need(ok,message):
    if not ok:raise ValueError(message)

def solve_once(np,linprog,rows,domain,write_bytes,write_json,budget,count):
    need(count.get("solver_calls_started",0)==0,"one newly admitted solver")
    need(len(rows)==ROWS and len(domain["bounds"])==147,"complete fixed joint LP")
    A=np.zeros((ROWS,DIM),dtype="<f8");b=np.empty(ROWS,dtype="<f8")
    c=np.zeros(DIM,dtype="<f8");c[-1]=-1.0
    for k in ("LP_coefficient_conversions","LP_rhs_conversions",
              "retained_numeric_array_bytes"):count.setdefault(k,0)
    old=new=strict=0
    for i,row in enumerate(rows):
        budget("joint_LP_exact_to_numeric",i);seen=set()
        for j,a in row.terms:
            need(type(j) is int and 0<=j<147 and j not in seen,"unique Q term")
            seen.add(j);value=float(a)
            need(F.from_float(value)==a,"lossless exact coefficient")
            A[i,j]=-value;count["LP_coefficient_conversions"]+=1
        need(type(row.upper_rhs_F64) is float
             and F.from_float(row.upper_rhs_F64)>=row.guarded_rhs
             and row.guarded_rhs==row.original_rhs+row.reserve and row.reserve>=0,
             "conservative original RHS plus exact RN32 reserve")
        b[i]=-row.upper_rhs_F64
        need(row.family in ("old_original","new_root"),"fixed row family")
        need(row.family=="new_root" or row.tau_on_new_strict is False,
             "old margin never replaced by tau")
        A[i,147]=1.0 if row.tau_on_new_strict else 0.0
        strict+=int(row.tau_on_new_strict);old+=int(row.family=="old_original")
        new+=int(row.family=="new_root");count["LP_rhs_conversions"]+=1
    need((old,new,strict)==(13165,5086,2506),"all fixed row roles")
    need(np.isfinite(A).all() and np.isfinite(b).all(),"finite complete problem")
    bounds=tuple(domain["bounds"])+((0.0,1.0),)
    pages=[]
    for first in range(0,ROWS,PAGE_ROWS):
        last=min(first+PAGE_ROWS,ROWS)
        pages.append({"first":first,"last":last,
          "A":retention.record_array(np,"LP_A_"+str(first).zfill(5),
                                    A[first:last],write_bytes,count),
          "b":retention.record_array(np,"LP_b_"+str(first).zfill(5),
                                    b[first:last],write_bytes,count)})
    write_json("JOINT_LP_ACTUAL_PROBLEM.json",{
      "method":METHOD,"options":dict(OPTIONS),"rows":ROWS,"columns":DIM,
      "old_original_active_rows":old,"new_comparison_rows":new,
      "new_strict_tau_rows":strict,"RN32_reserve_on_every_old_and_new_row":True,
      "old_original_RHS_and_margin_unchanged":True,
      "tau_is_not_RN_reserve_or_value_gain":True,
      "sense":"min -tau; -Aq+new_strict*tau<=-ceil_F64(original_rhs+E)",
      "matrix_pages":pages,
      "objective":retention.record_array(np,"LP_OBJECTIVE",c,write_bytes,count),
      "bounds":retention.record_array(np,"LP_BOUNDS",np.asarray(bounds,dtype="<f8"),
                                      write_bytes,count),
      "old_constant_trust_and_R4_not_replaced_by_solver":True,
      "tolerance_or_status_proves_exact_continuous_feasibility":False,
      "maximum_solver_calls":1})
    budget("before_unique_joint_solver",0);count["solver_calls_started"]=1;caught=[]
    try:
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            result=linprog(c,A_ub=A,b_ub=b,bounds=bounds,method=METHOD,options=dict(OPTIONS))
        count["solver_calls_returned"]=1
    except BaseException as exc:
        write_json("SOLVER_EXCEPTION.json",{
          "type":type(exc).__name__,"message":str(exc),"solver_calls_started":1,
          "warnings":[{"category":type(w.message).__name__,"message":str(w.message),
                       "filename":w.filename,"lineno":w.lineno} for w in caught],
          "automatic_retry":False})
        raise
    tree=retention.retain_result(np,result,write_bytes,count)
    write_json("SOLVER_RETURN_ORIGINAL.json",{
      "fields":tree,
      "warnings":[{"category":type(w.message).__name__,"message":str(w.message),
                   "filename":w.filename,"lineno":w.lineno} for w in caught],
      "never_claim_exact_optimality":True,
      "exact_reserve_premise_not_inferred_from_status":True})
    x=result.get("x")
    valid=(isinstance(x,np.ndarray) and x.shape==(148,) and x.dtype.kind=="f"
           and x.dtype.itemsize==8)
    endpoint=None
    if valid:
        count["solver_endpoint_finiteness_checks"]=148;valid=bool(np.isfinite(x).all())
        if valid:
            endpoint=np.asarray(x,dtype="<f8").copy()
            write_bytes("SOLE_RETURNED_ENDPOINT_148.f64le",endpoint.tobytes())
    write_json("SOLE_ENDPOINT_STATUS.json",{
      "solver_status":int(result.get("status",-1)),
      "solver_success":bool(result.get("success",False)),
      "finite_complete_endpoint_available":bool(valid),
      "endpoint_selection":"sole returned finite vector; never posterior-dependent",
      "candidate_points_max":1,"numerical_or_RN_failure_is_full_F32_infeasibility":False})
    budget("after_unique_joint_solver_and_retention",int(result.get("nit",0) or 0))
    return endpoint
