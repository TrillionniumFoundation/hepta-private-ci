"""SOURCE_ONLY. One finite HiGHS dual-simplex proposal; no calls at import."""
from collections.abc import Mapping
from fractions import Fraction as F
import struct
import warnings

METHOD="highs-ds"
OPTIONS={"presolve":True,"time_limit":20.0,"maxiter":1000,
         "primal_feasibility_tolerance":1e-9,"dual_feasibility_tolerance":1e-9,
         "threads":1,"random_seed":0}
MAX_ROWS=7845
DIM=148
PAGE_ROWS=256


def need(ok,message):
    if not ok:raise ValueError(message)


def record_array(np,name,value,write_bytes,count):
    a=np.asarray(value)
    need(a.dtype.kind in "fiu" and not a.dtype.hasobject,"plain numeric result array")
    need(a.size<=8*MAX_ROWS+10000 and a.nbytes<=4*1024*1024,"bounded actual array")
    raw=a.tobytes(order="C")
    refs=[]
    for offset in range(0,len(raw),262144):
        part=raw[offset:offset+262144]
        refs.append(write_bytes(name+"_"+str(offset//262144).zfill(3)+".bin",part))
    count["retained_numeric_array_bytes"]+=len(raw)
    return {"dtype":a.dtype.str,"shape":list(a.shape),"bytes":len(raw),"parts":refs}


def retain_result(np,result,write_bytes,count):
    """Save every actual OptimizeResult field without re-evaluating an objective."""
    seen_nodes=0
    def visit(value,path):
        nonlocal seen_nodes
        seen_nodes+=1
        need(seen_nodes<=10000,"bounded solver result tree")
        if isinstance(value,np.ndarray):
            return {"array":record_array(np,"SOLVER_"+path,value,write_bytes,count)}
        if isinstance(value,np.generic):
            return visit(value.item(),path)
        if value is None or type(value) in (bool,int,str):
            need(type(value) is not str or len(value.encode())<=65536,"bounded solver text")
            return value
        if type(value) is float:
            return {"F64_little_endian":struct.pack("<d",value).hex()}
        if isinstance(value,Mapping):
            need(all(type(k) is str and k.replace("_","").isalnum() for k in value),
                 "bounded known solver result keys")
            return {k:visit(v,path+"_"+k) for k,v in value.items()}
        if isinstance(value,(tuple,list)):
            need(len(value)<=10000,"bounded solver result sequence")
            return [visit(v,path+"_"+str(i)) for i,v in enumerate(value)]
        raise TypeError("unsupported retained solver field: "+type(value).__name__)
    tree=visit(result,"result")
    count["retained_solver_tree_nodes"]=seen_nodes
    return tree


def solve_once(np,linprog,rows,domain,write_bytes,write_json,check_budget,count):
    """No retry, clipping, rescaling, repair, initial-point search or point selection."""
    need(count.get("solver_calls_started",0)==0,"sole solver call")
    m=len(rows);need(0<m<=MAX_ROWS,"all fixed comparison rows")
    need(len(domain["bounds"])==147,"all147 original inward coordinate bounds")
    A=np.zeros((m,DIM),dtype="<f8")
    b=np.empty(m,dtype="<f8")
    c=np.zeros(DIM,dtype="<f8");c[-1]=-1.0
    count.setdefault("LP_coefficient_conversions",0)
    count.setdefault("LP_rhs_conversions",0)
    count.setdefault("retained_numeric_array_bytes",0)
    for i,row in enumerate(rows):
        check_budget("LP_exact_to_numeric_rows",i)
        occupied=set()
        for j,coefficient in row.terms:
            need(type(j) is int and 0<=j<147 and j not in occupied,"unique Q column")
            occupied.add(j)
            value=float(coefficient)
            need(F.from_float(value)==coefficient,"lossless exact coefficient to F64")
            A[i,j]=-value
            count["LP_coefficient_conversions"]+=1
        value=float(row.rhs)
        need(F.from_float(value)==row.rhs,"lossless exact RHS to F64")
        b[i]=-value
        A[i,147]=1.0 if row.strict else 0.0
        count["LP_rhs_conversions"]+=1
    bounds=tuple(domain["bounds"])+((0.0,1.0),)
    need(np.isfinite(A).all() and np.isfinite(b).all(),"finite complete numeric problem")
    pages=[]
    for first in range(0,m,PAGE_ROWS):
        last=min(first+PAGE_ROWS,m)
        pages.append({"first":first,"last":last,
          "A":record_array(np,"LP_A_"+str(first).zfill(5),A[first:last],write_bytes,count),
          "b":record_array(np,"LP_b_"+str(first).zfill(5),b[first:last],write_bytes,count)})
    problem={"method":METHOD,"options":dict(OPTIONS),"rows":m,"columns":DIM,
             "sense":"minimize -tau; -Aq+strict*tau<=-b",
             "original46686_in_LP":False,"RN32_reserve_added":False,
             "matrix_pages":pages,
             "objective":record_array(np,"LP_OBJECTIVE",c,write_bytes,count),
             "bounds":record_array(np,"LP_BOUNDS",np.asarray(bounds,dtype="<f8"),write_bytes,count),
             "maximum_solver_calls":1}
    write_json("LP_ACTUAL_PROBLEM.json",problem)
    check_budget("before_unique_solver",0)
    count["solver_calls_started"]=1
    recorded_warnings=[]
    caught=[]
    try:
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            result=linprog(c,A_ub=A,b_ub=b,bounds=bounds,method=METHOD,options=dict(OPTIONS))
        recorded_warnings=[{"category":type(w.message).__name__,"message":str(w.message),
                            "filename":w.filename,"lineno":w.lineno} for w in caught]
        count["solver_calls_returned"]=1
    except BaseException as exc:
        recorded_warnings=[{"category":type(w.message).__name__,"message":str(w.message),
                            "filename":w.filename,"lineno":w.lineno} for w in caught]
        write_json("SOLVER_EXCEPTION.json",{"type":type(exc).__name__,"message":str(exc),
                                           "warnings":recorded_warnings,
                                           "solver_calls_started":1,"automatic_retry":False})
        raise
    # Retain the sole returned object before interpreting its success or endpoint.
    tree=retain_result(np,result,write_bytes,count)
    write_json("SOLVER_RETURN_ORIGINAL.json",{"fields":tree,"warnings":recorded_warnings,
                                            "never_claim_exact_optimality":True})
    x=result.get("x")
    valid=(isinstance(x,np.ndarray) and x.shape==(148,) and x.dtype.kind=="f"
           and x.dtype.itemsize==8)
    endpoint=None
    if valid:
        count["solver_endpoint_finiteness_checks"]=148
        valid=bool(np.isfinite(x).all())
        if valid:
            endpoint=np.asarray(x,dtype="<f8").copy()
            write_bytes("SOLE_RETURNED_ENDPOINT_148.f64le",endpoint.tobytes())
    write_json("SOLE_ENDPOINT_STATUS.json",{
        "solver_status":int(result.get("status",-1)),
        "solver_success":bool(result.get("success",False)),
        "finite_complete_endpoint_available":bool(valid),
        "endpoint_selection":"sole returned finite vector, independent of old posterior or value",
        "candidate_points_max":1,"numerical_failure_is_domain_infeasibility_proof":False})
    check_budget("after_unique_solver_and_retention",int(result.get("nit",0) or 0))
    return endpoint
