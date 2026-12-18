"""One bundled HiGHS convex QP, full model readback, no control optimization."""
import math,time
import numpy as np
from scipy.sparse import csr_matrix,csc_matrix
from scipy.optimize._highspy import _core as core

def need(ok,why):
    if not ok:raise ValueError(why)
def finite(value):
    value=float(value);return value if math.isfinite(value) else None
def enum(value):return {'name':str(value),'integer':int(value)}
def same(a,b):return np.asarray(a).shape==np.asarray(b).shape and np.array_equal(np.asarray(a),np.asarray(b))

def run_one(problem,options,save,save_arrays,counts):
    # Mathematical model: min .5 Q'Q - p'Q, A Q >= b_inner_up.
    # The omitted constant .5 p'p is added only by exact proof code.
    sparse=csr_matrix(problem.A);sparse.sort_indices();m,n=sparse.shape
    need((m,n)==(5714,147),'frozen sparse shape')
    model=core.HighsModel();lp=model.lp_;hessian=model.hessian_
    lp.num_col_=147;lp.num_row_=5714;lp.sense_=core.ObjSense.kMinimize;lp.offset_=0.0
    lp.col_cost_=-problem.base
    lp.col_lower_=np.full(147,-core.kHighsInf);lp.col_upper_=np.full(147,core.kHighsInf)
    lp.row_lower_=problem.rhs_float;lp.row_upper_=np.full(5714,core.kHighsInf)
    matrix=lp.a_matrix_;matrix.format_=core.MatrixFormat.kRowwise
    matrix.num_col_=147;matrix.num_row_=5714
    matrix.start_=np.asarray(sparse.indptr,np.int32)
    matrix.index_=np.asarray(sparse.indices,np.int32);matrix.value_=sparse.data
    hessian.dim_=147;hessian.format_=core.HessianFormat.kTriangular
    hessian.start_=np.arange(148,dtype=np.int32)
    hessian.index_=np.arange(147,dtype=np.int32);hessian.value_=np.ones(147,np.float64)
    lp.a_matrix_=matrix;model.lp_=lp;model.hessian_=hessian
    model_pin=save_arrays('QP_NUMERICAL_MODEL.npz',indptr=np.asarray(sparse.indptr,np.int32),
        indices=np.asarray(sparse.indices,np.int32),values=sparse.data,shape=np.asarray(sparse.shape,np.int32),
        cost=-problem.base,row_lower=problem.rhs_float,hessian_diagonal=np.ones(147,np.float64),
        center_BP4=problem.base,center_R=problem.reference,inward_radius=np.asarray(float(problem.t)))
    counts['Highs_solver_instances']+=1;solver=core._Highs()
    option_reads={}
    for key,value in options.items():
        result=solver.setOptionValue(key,value);need(result==core.HighsStatus.kOk,'accepted exact HiGHS option '+key)
        status,observed=solver.getOptionValue(key);need(status==core.HighsStatus.kOk and observed==value,'exact option readback '+key)
        option_reads[key]=observed
    counts['Highs_passModel_calls']+=1
    status=solver.passModel(model);need(status==core.HighsStatus.kOk,'full QP accepted without warning')
    returned=solver.getModel();rlp=returned.lp_;rh=returned.hessian_;mat=rlp.a_matrix_
    need((rlp.num_col_,rlp.num_row_)==(147,5714) and rlp.sense_==core.ObjSense.kMinimize and rlp.offset_==0,'QP dimensions/sense/constant')
    need(same(rlp.col_cost_,-problem.base) and same(rlp.col_lower_,np.full(147,-core.kHighsInf)) and same(rlp.col_upper_,np.full(147,core.kHighsInf)),'exact objective and unbounded variables')
    need(same(rlp.row_lower_,problem.rhs_float) and same(rlp.row_upper_,np.full(5714,core.kHighsInf)),'all exact row bounds')
    args=(np.asarray(mat.value_,np.float64),np.asarray(mat.index_,np.int32),np.asarray(mat.start_,np.int32))
    if mat.format_==core.MatrixFormat.kRowwise:restored=csr_matrix(args,shape=(5714,147))
    elif mat.format_==core.MatrixFormat.kColwise:restored=csc_matrix(args,shape=(5714,147))
    else:raise ValueError('unrecognized HiGHS readback matrix layout')
    need(restored.nnz==sparse.nnz and np.array_equal(restored.toarray(),problem.A),'every mathematical nonzero preserved, no coefficient pruning')
    need(rh.dim_==147 and rh.format_ in (core.HessianFormat.kTriangular,core.HessianFormat.kSquare),'full Hessian returned')
    H=csc_matrix((np.asarray(rh.value_,np.float64),np.asarray(rh.index_,np.int32),np.asarray(rh.start_,np.int32)),shape=(147,147))
    need(H.nnz==147 and np.array_equal(H.toarray(),np.eye(147)) and solver.getHessianNumNz()==147,'exact positive-definite identity Hessian')
    need(solver.getNumCol()==147 and solver.getNumRow()==5714,'native solver dimensions')
    qualification=save('QP_MODEL_READBACK.json',{'model':model_pin,'options':option_reads,
        'matrix_nnz':int(sparse.nnz),'every_nonzero_and_bound_exact':True,'identity_Hessian_exact':True,
        'solver_instance_count':counts['Highs_solver_instances'],'native_run_calls_before_qualification':counts['explicit_QP_run_calls'],
        'R_ball_not_passed_to_solver':True,'ball_retained_in_independent_exact_gates':True,
        'control_solve_count':0,'HiGHS_version':solver.version(),'HiGHS_githash':solver.githash(),
        'internal_library_algorithm_subproblem_counts_not_observed':True})
    counts['explicit_QP_run_calls']+=1
    save('QP_ENTERED.json',{'counts':counts.copy(),'model_readback':qualification,'only_run_call':True})
    begin=time.monotonic();status=solver.run();elapsed=time.monotonic()-begin
    counts['completed_QP_returns']+=1
    solution=solver.getSolution();info=solver.getInfo();model_status=solver.getModelStatus()
    x=np.asarray(solution.col_value,np.float64).copy();duals=np.asarray(solution.row_dual,np.float64).copy()
    cols=np.asarray(solution.col_dual,np.float64).copy();rows=np.asarray(solution.row_value,np.float64).copy()
    endpoint=save_arrays('NUMERICAL_ENDPOINT.npz',q147=x,row_dual=duals,col_dual=cols,row_value=rows)
    finite_endpoint=bool(x.shape==(147,) and np.isfinite(x).all() and solution.value_valid)
    info_values={}
    for key in ('valid','objective_function_value','qp_iteration_count','simplex_iteration_count','ipm_iteration_count',
                'primal_solution_status','dual_solution_status','max_primal_infeasibility','max_dual_infeasibility',
                'num_primal_infeasibilities','num_dual_infeasibilities'):
        if hasattr(info,key):
            value=getattr(info,key)
            info_values[key]=bool(value) if isinstance(value,bool) else int(value) if isinstance(value,int) else finite(value)
    termination={'return_status':enum(status),'model_status':enum(model_status),
        'model_status_text':solver.modelStatusToString(model_status),'solution_value_valid':bool(solution.value_valid),
        'solution_dual_valid':bool(solution.dual_valid),'finite_numerical_endpoint':finite_endpoint,
        'numerical_endpoint':endpoint,'wall_seconds':elapsed,'native_run_time':finite(solver.getRunTime()),
        'information':info_values,'model_roundtrip_qualification':qualification,
        'numerical_optimal_status_is_not_a_certificate':True,'R_ball_omitted_only_in_proposal_solver':True,
        'extra_internal_HiGHS_subproblem_counts_unknown':True,
        'candidate_selection':'sole returned finite value-valid endpoint; no iterate or second call'}
    save('QP_TERMINATION.json',termination)
    need(status!=core.HighsStatus.kError,'technical QP run failure; no automatic LP branch')
    return (x if finite_endpoint else None),duals,termination
